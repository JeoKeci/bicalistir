/* VL53L0X mesafe sensörü sürücüsü (Video 13, 21 Aralık 2026; iki sensör ve beklemesiz okuma: 25 Aralık 2026, Claude).
 *
 * Kaynak: Pololu vl53l0x-arduino (VL53L0X.cpp, git blob d06be37c), MIT lisansı:
 *   Copyright (c) 2017-2022 Pololu Corporation.
 *   Permission is hereby granted, free of charge, to any person obtaining a copy of this software and associated
 *   documentation files (the "Software"), to deal in the Software without restriction, including without limitation
 *   the rights to use, copy, modify, merge, publish, distribute, sublicense, and/or sell copies of the Software, and
 *   to permit persons to whom the Software is furnished to do so, subject to the following conditions:
 *   The above copyright notice and this permission notice shall be included in all copies or substantial portions
 *   of the Software.
 *   THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR IMPLIED, INCLUDING BUT NOT LIMITED TO
 *   THE WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
 *   AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER LIABILITY, WHETHER IN AN ACTION OF
 *   CONTRACT, TORT OR OTHERWISE, ARISING FROM, OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER
 *   DEALINGS IN THE SOFTWARE.
 * Pololu'nun kodu da ST'nin VL53L0X API'sine (STSW-IMG005) dayanır. Yalnız bu araba için gerekenler alındı:
 * kurulum, ölçüm süresi, sürekli ölçüm ve adres değiştirme. Lazer periyodu ayarı alınmadı. */
#include "goz.h"
#include <stdio.h>

#define ZAMAN_ASIMI_MS 200

/* yazmaçlar (ST API vl53l0x_device.h) */
#define SYSRANGE_START 0x00
#define I2C_SLAVE_DEVICE_ADDRESS 0x8A
#define SYSTEM_SEQUENCE_CONFIG 0x01
#define SYSTEM_INTERRUPT_CONFIG_GPIO 0x0A
#define SYSTEM_INTERRUPT_CLEAR 0x0B
#define RESULT_INTERRUPT_STATUS 0x13
#define RESULT_RANGE_STATUS 0x14
#define MSRC_CONFIG_CONTROL 0x60
#define FINAL_RANGE_CONFIG_MIN_COUNT_RATE_RTN_LIMIT 0x44
#define PRE_RANGE_CONFIG_VCSEL_PERIOD 0x50
#define PRE_RANGE_CONFIG_TIMEOUT_MACROP_HI 0x51
#define FINAL_RANGE_CONFIG_VCSEL_PERIOD 0x70
#define FINAL_RANGE_CONFIG_TIMEOUT_MACROP_HI 0x71
#define MSRC_CONFIG_TIMEOUT_MACROP 0x46
#define IDENTIFICATION_MODEL_ID 0xC0
#define GLOBAL_CONFIG_SPAD_ENABLES_REF_0 0xB0
#define GLOBAL_CONFIG_REF_EN_START_SELECT 0xB6
#define DYNAMIC_SPAD_NUM_REQUESTED_REF_SPAD 0x4E
#define DYNAMIC_SPAD_REF_EN_START_OFFSET 0x4F
#define VHV_CONFIG_PAD_SCL_SDA__EXTSUP_HV 0x89
#define GPIO_HV_MUX_ACTIVE_HIGH 0x84

#define decodeVcselPeriod(r) ((uint8_t)(((r) + 1) << 1))
#define calcMacroPeriod(p) ((((uint32_t)2304 * (p) * 1655) + 500) / 1000)

static goz_t *g;               /* işlem yapılan sensör (sürücü tek görevden çağrılır) */
static int64_t sayac_bas;

static void sayac(void) { sayac_bas = hat_us(); }
static bool sure_doldu(void) { return hat_us() - sayac_bas > (int64_t)ZAMAN_ASIMI_MS * 1000; }

static void yaz(uint8_t y, uint8_t v) { if (!hat_yaz1(g->cihaz, y, v)) g->hata = true; }

static void yaz16(uint8_t y, uint16_t v)
{
    uint8_t b[3] = {y, (uint8_t)(v >> 8), (uint8_t)v};
    if (!hat_yaz(g->cihaz, b, 3)) g->hata = true;
}

static void yaz_cok(uint8_t y, const uint8_t *src, int n)
{
    uint8_t b[8];
    b[0] = y;
    for (int i = 0; i < n; i++) b[i + 1] = src[i];
    if (!hat_yaz(g->cihaz, b, (size_t)n + 1)) g->hata = true;
}

static void oku_cok(uint8_t y, uint8_t *dst, int n) { if (!hat_oku(g->cihaz, y, dst, (size_t)n)) g->hata = true; }

static uint8_t oku(uint8_t y)
{
    uint8_t v = 0;
    oku_cok(y, &v, 1);
    return v;
}

static uint16_t oku16(uint8_t y)
{
    uint8_t b[2] = {0, 0};
    oku_cok(y, b, 2);
    return (uint16_t)((b[0] << 8) | b[1]);
}

typedef struct { bool tcc, msrc, dss, pre_range, final_range; } adimlar_t;
typedef struct {
    uint16_t pre_range_vcsel_period_pclks, final_range_vcsel_period_pclks;
    uint16_t msrc_dss_tcc_mclks, pre_range_mclks, final_range_mclks;
    uint32_t msrc_dss_tcc_us, pre_range_us, final_range_us;
} sureler_t;

static uint16_t sure_coz(uint16_t r) { return (uint16_t)((r & 0x00FF) << (uint16_t)((r & 0xFF00) >> 8)) + 1; }

static uint16_t sure_kodla(uint32_t mclks)
{
    if (mclks == 0) return 0;
    uint32_t ls = mclks - 1;
    uint16_t ms = 0;
    while ((ls & 0xFFFFFF00) > 0) { ls >>= 1; ms++; }
    return (uint16_t)((ms << 8) | (ls & 0xFF));
}

static uint32_t mclks_us(uint32_t mclks, uint32_t pclks)
{
    uint32_t mp = calcMacroPeriod(pclks);
    return ((mclks * mp) + 500) / 1000;
}

static uint32_t us_mclks(uint32_t us, uint32_t pclks)
{
    uint32_t mp = calcMacroPeriod(pclks);
    return (((us * 1000) + (mp / 2)) / mp);
}

static void adimlari_al(adimlar_t *a)
{
    uint8_t s = oku(SYSTEM_SEQUENCE_CONFIG);
    a->tcc = (s >> 4) & 1;
    a->dss = (s >> 3) & 1;
    a->msrc = (s >> 2) & 1;
    a->pre_range = (s >> 6) & 1;
    a->final_range = (s >> 7) & 1;
}

static void sureleri_al(const adimlar_t *a, sureler_t *t)
{
    t->pre_range_vcsel_period_pclks = decodeVcselPeriod(oku(PRE_RANGE_CONFIG_VCSEL_PERIOD));
    t->msrc_dss_tcc_mclks = oku(MSRC_CONFIG_TIMEOUT_MACROP) + 1;
    t->msrc_dss_tcc_us = mclks_us(t->msrc_dss_tcc_mclks, t->pre_range_vcsel_period_pclks);
    t->pre_range_mclks = sure_coz(oku16(PRE_RANGE_CONFIG_TIMEOUT_MACROP_HI));
    t->pre_range_us = mclks_us(t->pre_range_mclks, t->pre_range_vcsel_period_pclks);
    t->final_range_vcsel_period_pclks = decodeVcselPeriod(oku(FINAL_RANGE_CONFIG_VCSEL_PERIOD));
    t->final_range_mclks = sure_coz(oku16(FINAL_RANGE_CONFIG_TIMEOUT_MACROP_HI));
    if (a->pre_range) t->final_range_mclks -= t->pre_range_mclks;
    t->final_range_us = mclks_us(t->final_range_mclks, t->final_range_vcsel_period_pclks);
}

enum { START_OH = 1910, END_OH = 960, MSRC_OH = 660, TCC_OH = 590, DSS_OH = 690, PRE_OH = 660, FINAL_OH = 550 };

static uint32_t butce_al(void)
{
    adimlar_t a;
    sureler_t t;
    uint32_t b = START_OH + END_OH;
    adimlari_al(&a);
    sureleri_al(&a, &t);
    if (a.tcc) b += t.msrc_dss_tcc_us + TCC_OH;
    if (a.dss) b += 2 * (t.msrc_dss_tcc_us + DSS_OH);
    else if (a.msrc) b += t.msrc_dss_tcc_us + MSRC_OH;
    if (a.pre_range) b += t.pre_range_us + PRE_OH;
    if (a.final_range) b += t.final_range_us + FINAL_OH;
    g->butce_us = b;
    return b;
}

static bool butce_ayarla(uint32_t budget_us)
{
    adimlar_t a;
    sureler_t t;
    uint32_t used = START_OH + END_OH;
    adimlari_al(&a);
    sureleri_al(&a, &t);
    if (a.tcc) used += t.msrc_dss_tcc_us + TCC_OH;
    if (a.dss) used += 2 * (t.msrc_dss_tcc_us + DSS_OH);
    else if (a.msrc) used += t.msrc_dss_tcc_us + MSRC_OH;
    if (a.pre_range) used += t.pre_range_us + PRE_OH;
    if (a.final_range) {
        used += FINAL_OH;
        if (used > budget_us) return false;
        uint32_t final_mclks = us_mclks(budget_us - used, t.final_range_vcsel_period_pclks);
        if (a.pre_range) final_mclks += t.pre_range_mclks;
        yaz16(FINAL_RANGE_CONFIG_TIMEOUT_MACROP_HI, sure_kodla(final_mclks));
        g->butce_us = budget_us;
    }
    return true;
}

static bool spad_bilgisi(uint8_t *sayi, bool *aperture)
{
    yaz(0x80, 0x01); yaz(0xFF, 0x01); yaz(0x00, 0x00);
    yaz(0xFF, 0x06); yaz(0x83, oku(0x83) | 0x04);
    yaz(0xFF, 0x07); yaz(0x81, 0x01);
    yaz(0x80, 0x01);
    yaz(0x94, 0x6b); yaz(0x83, 0x00);
    sayac();
    while (oku(0x83) == 0x00) if (sure_doldu() || g->hata) return false;
    yaz(0x83, 0x01);
    uint8_t t = oku(0x92);
    *sayi = t & 0x7f;
    *aperture = (t >> 7) & 0x01;
    yaz(0x81, 0x00); yaz(0xFF, 0x06); yaz(0x83, oku(0x83) & ~0x04);
    yaz(0xFF, 0x01); yaz(0x00, 0x01); yaz(0xFF, 0x00); yaz(0x80, 0x00);
    return true;
}

static bool tek_kalibrasyon(uint8_t vhv)
{
    yaz(SYSRANGE_START, 0x01 | vhv);
    sayac();
    while ((oku(RESULT_INTERRUPT_STATUS) & 0x07) == 0) if (sure_doldu() || g->hata) return false;
    yaz(SYSTEM_INTERRUPT_CLEAR, 0x01);
    yaz(SYSRANGE_START, 0x00);
    return true;
}

/* Pololu'nun DefaultTuningSettings tablosu (ST vl53l0x_tuning.h): {yazmaç, değer} */
static const uint8_t AYAR[][2] = {
    {0xFF, 0x01}, {0x00, 0x00}, {0xFF, 0x00}, {0x09, 0x00}, {0x10, 0x00}, {0x11, 0x00}, {0x24, 0x01}, {0x25, 0xFF},
    {0x75, 0x00}, {0xFF, 0x01}, {0x4E, 0x2C}, {0x48, 0x00}, {0x30, 0x20}, {0xFF, 0x00}, {0x30, 0x09}, {0x54, 0x00},
    {0x31, 0x04}, {0x32, 0x03}, {0x40, 0x83}, {0x46, 0x25}, {0x60, 0x00}, {0x27, 0x00}, {0x50, 0x06}, {0x51, 0x00},
    {0x52, 0x96}, {0x56, 0x08}, {0x57, 0x30}, {0x61, 0x00}, {0x62, 0x00}, {0x64, 0x00}, {0x65, 0x00}, {0x66, 0xA0},
    {0xFF, 0x01}, {0x22, 0x32}, {0x47, 0x14}, {0x49, 0xFF}, {0x4A, 0x00}, {0xFF, 0x00}, {0x7A, 0x0A}, {0x7B, 0x00},
    {0x78, 0x21}, {0xFF, 0x01}, {0x23, 0x34}, {0x42, 0x00}, {0x44, 0xFF}, {0x45, 0x26}, {0x46, 0x05}, {0x40, 0x40},
    {0x0E, 0x06}, {0x20, 0x1A}, {0x43, 0x40}, {0xFF, 0x00}, {0x34, 0x03}, {0x35, 0x44}, {0xFF, 0x01}, {0x31, 0x04},
    {0x4B, 0x09}, {0x4C, 0x05}, {0x4D, 0x04}, {0xFF, 0x00}, {0x44, 0x00}, {0x45, 0x20}, {0x47, 0x08}, {0x48, 0x28},
    {0x67, 0x00}, {0x70, 0x04}, {0x71, 0x01}, {0x72, 0xFE}, {0x76, 0x00}, {0x77, 0x00}, {0xFF, 0x01}, {0x0D, 0x01},
    {0xFF, 0x00}, {0x80, 0x01}, {0x01, 0xF8}, {0xFF, 0x01}, {0x8E, 0x01}, {0x00, 0x01}, {0xFF, 0x00}, {0x80, 0x00},
};

#define GOZ_FABRIKA 0x29
#define SOFT_RESET 0xBF

static uint8_t stop_oku(void)
{
    yaz(0x80, 0x01); yaz(0xFF, 0x01); yaz(0x00, 0x00);
    uint8_t v = oku(0x91);
    yaz(0x00, 0x01); yaz(0xFF, 0x00); yaz(0x80, 0x00);
    return v;
}

/* Sensörü elektriği kesilmiş gibi baştan başlatır; adresi de 0x29'a döner, o yüzden yalnız 0x29'dakine yapılır. */
static bool yumusak_sifirla(void)
{
    yaz(SOFT_RESET, 0x00);
    hat_bekle(5);
    yaz(SOFT_RESET, 0x01);
    for (int i = 0; i < 10; i++) {
        hat_bekle(5);
        g->hata = false;                                                     /* açılırken cevap vermeyebilir */
        if (oku(IDENTIFICATION_MODEL_ID) == 0xEE && !g->hata) return true;
    }
    return false;
}

static bool kur_ic(void)
{
    if (oku(IDENTIFICATION_MODEL_ID) != 0xEE) { printf("göz 0x%02X: kimlik 0xEE değil\n", g->adres); return false; }

    /* Kart yeniden başlamış ama sensörün elektriği kesilmemişse hâlâ ölçüyordur: önce durdur. Pololu'nun stopContinuous'u
     * 0x91'i de sıfırlar; burada yapılmaz, çünkü aşağıda stop_variable oradan okunuyor (25 Aralık: sıfır okununca bütün
     * ölçümler geçersiz çıktı). */
    yaz(SYSRANGE_START, 0x01);
    hat_bekle(40);
    yaz(SYSTEM_INTERRUPT_CLEAR, 0x01);

    /* DataInit: G/Ç 2V8 modu (modülün kendi regülatörü var) */
    yaz(VHV_CONFIG_PAD_SCL_SDA__EXTSUP_HV, oku(VHV_CONFIG_PAD_SCL_SDA__EXTSUP_HV) | 0x01);
    yaz(0x88, 0x00);
    g->stop_variable = stop_oku();
    if (g->stop_variable == 0 && g->adres == GOZ_FABRIKA) {                  /* silinmiş: sensörü baştan başlat, değer geri gelir */
        if (!yumusak_sifirla()) { printf("göz 0x%02X: baştan başlamadı\n", g->adres); return false; }
        yaz(VHV_CONFIG_PAD_SCL_SDA__EXTSUP_HV, oku(VHV_CONFIG_PAD_SCL_SDA__EXTSUP_HV) | 0x01);
        yaz(0x88, 0x00);
        g->stop_variable = stop_oku();
        printf("göz 0x%02X: baştan başlatıldı\n", g->adres);
    }
    yaz(MSRC_CONFIG_CONTROL, oku(MSRC_CONFIG_CONTROL) | 0x12);
    yaz16(FINAL_RANGE_CONFIG_MIN_COUNT_RATE_RTN_LIMIT, (uint16_t)(0.25f * (1 << 7)));  /* 0,25 MCPS */
    yaz(SYSTEM_SEQUENCE_CONFIG, 0xFF);

    /* StaticInit: referans SPAD'ler */
    uint8_t spad_sayisi;
    bool aperture;
    if (!spad_bilgisi(&spad_sayisi, &aperture)) { printf("göz 0x%02X: SPAD bilgisi okunamadı\n", g->adres); return false; }
    uint8_t harita[6];
    oku_cok(GLOBAL_CONFIG_SPAD_ENABLES_REF_0, harita, 6);
    yaz(0xFF, 0x01);
    yaz(DYNAMIC_SPAD_REF_EN_START_OFFSET, 0x00);
    yaz(DYNAMIC_SPAD_NUM_REQUESTED_REF_SPAD, 0x2C);
    yaz(0xFF, 0x00);
    yaz(GLOBAL_CONFIG_REF_EN_START_SELECT, 0xB4);
    uint8_t ilk = aperture ? 12 : 0, acilan = 0;
    for (uint8_t i = 0; i < 48; i++) {
        if (i < ilk || acilan == spad_sayisi) harita[i / 8] &= ~(1 << (i % 8));
        else if ((harita[i / 8] >> (i % 8)) & 0x1) acilan++;
    }
    yaz_cok(GLOBAL_CONFIG_SPAD_ENABLES_REF_0, harita, 6);

    for (size_t i = 0; i < sizeof(AYAR) / sizeof(AYAR[0]); i++) yaz(AYAR[i][0], AYAR[i][1]);

    yaz(SYSTEM_INTERRUPT_CONFIG_GPIO, 0x04);
    yaz(GPIO_HV_MUX_ACTIVE_HIGH, oku(GPIO_HV_MUX_ACTIVE_HIGH) & ~0x10);
    yaz(SYSTEM_INTERRUPT_CLEAR, 0x01);

    uint32_t b = butce_al();
    yaz(SYSTEM_SEQUENCE_CONFIG, 0xE8);  /* MSRC ve TCC kapalı */
    butce_ayarla(b);

    /* PerformRefCalibration: VHV ve faz */
    yaz(SYSTEM_SEQUENCE_CONFIG, 0x01);
    if (!tek_kalibrasyon(0x40)) { printf("göz 0x%02X: VHV kalibrasyonu olmadı\n", g->adres); return false; }
    yaz(SYSTEM_SEQUENCE_CONFIG, 0x02);
    if (!tek_kalibrasyon(0x00)) { printf("göz 0x%02X: faz kalibrasyonu olmadı\n", g->adres); return false; }
    yaz(SYSTEM_SEQUENCE_CONFIG, 0xE8);

    /* sürekli ölçüm, arka arkaya */
    yaz(0x80, 0x01); yaz(0xFF, 0x01); yaz(0x00, 0x00);
    yaz(0x91, g->stop_variable);
    yaz(0x00, 0x01); yaz(0xFF, 0x00); yaz(0x80, 0x00);
    yaz(SYSRANGE_START, 0x02);
    return !g->hata;
}

bool goz_kur(goz_t *goz, uint8_t adres)
{
    g = goz;
    if (g->cihaz && g->adres != adres) { hat_cikar(g->cihaz); g->cihaz = NULL; }
    g->adres = adres;
    if (!g->cihaz) g->cihaz = hat_ekle(adres);
    if (!g->cihaz) return false;
    g->hata = false;
    g->onceki = GOZ_UZAK;
    g->mm = -1;
    g->hazir = kur_ic();
    g->son_us = hat_us();
    if (g->hazir) printf("göz 0x%02X hazır: ölçüm süresi %lu us\n", adres, (unsigned long)g->butce_us);
    else printf("göz 0x%02X kurulamadı%s\n", adres, g->hata ? " (I2C hatası)" : "");
    return g->hazir;
}

bool goz_adres_degistir(uint8_t eski, uint8_t yeni)
{
    hat_cihaz_t c = hat_ekle(eski);
    bool ok = hat_yaz1(c, I2C_SLAVE_DEVICE_ADDRESS, yeni & 0x7F);
    hat_cikar(c);
    return ok && hat_yokla(yeni);
}

/* 21 Aralık masa testi: önünde bir şey yokken arada tek bir "9 mm" geldi. Pololu yalnız mesafe baytlarını okur;
 * ST'nin API'si (VL53L0X_GetRangingMeasurementData) aynı bloğun ilk baytındaki cihaz durumuna da bakar:
 * (bayt0 & 0x78) >> 3 == 11 ise ölçüm geçerli. Burada geçersiz ölçüm "önünde bir şey yok" sayılır.
 * Tek bir sahte yakın ölçüm fren çektirmesin diye verilen değer son iki ölçümün büyüğüdür (~33 ms gecikme). */
int goz_yokla(goz_t *goz)
{
    g = goz;
    if (!g->hazir) return -1;
    g->hata = false;
    if ((oku(RESULT_INTERRUPT_STATUS) & 0x07) == 0) return g->hata ? -1 : 0;
    uint8_t b[12];
    oku_cok(RESULT_RANGE_STATUS, b, sizeof(b));
    yaz(SYSTEM_INTERRUPT_CLEAR, 0x01);
    if (g->hata) return -1;
    int mm = (b[10] << 8) | b[11];
    g->durum = (b[0] & 0x78) >> 3;
    g->ham = g->durum == 11 && mm < 8000 ? mm : GOZ_UZAK;
    g->mm = g->ham > g->onceki ? g->ham : g->onceki;
    g->onceki = g->ham;
    g->son_us = hat_us();
    g->sayi++;
    return 1;
}
