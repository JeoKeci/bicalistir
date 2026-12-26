/* Sensör sürücülerinin bilgisayar denemesi (25 Aralık 2026, Claude): goz.c ve duyular.c, sahte bir I2C hattına bağlanır.
 * Sahte hat gerçek hattın süresini de sayar (100 kHz, bayt başına 9 bit). Aynı adreste iki sensör cevap verirse "çakışma" yazılır.
 * Derle ve koş: suruculer.bat */
#include <math.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "../main/duyular.h"

/* ---------------------------------------------------------------- sahte dünya */
typedef struct { bool takili, acik, gecerli; uint8_t adres; uint8_t y[256]; int olcer; int64_t hazir_us; int mm, durum; } lazer_t;
static lazer_t L[2];                  /* 0: sol (XSHUT'ı PCF8574 P3'te), 1: sağ */
static bool pcf_var, mpu_var, ina_var;
static uint8_t pcf_mandal, mpu_y[256];
static int basili[3];                 /* sol ön, sağ ön, arka */
static float gyro_dunya, ivme_v[3], akim_ma;
static float M[3][3];                 /* MPU'nun arabadaki duruşu: araba ekseni -> sensör ekseni */
static float gyro_kayma[3] = {1.7f, -2.4f, 0.9f};
static int64_t saat;
static int cakisma, bozuk_adres;
static uint8_t mpu_kimlik = 0x68;     /* arabadaki parça 0x70 diyor: MPU-6500 */
static bool hat_bozuk;

static void lazer_ac(lazer_t *l) { l->acik = true; l->adres = 0x29; memset(l->y, 0, 256); l->olcer = 0; l->y[0xC0] = 0xEE; l->y[0x50] = 6; l->y[0x70] = 4; l->y[0x92] = 0x85; l->y[0x91] = 0x3C; }
static void pcf_uygula(void) { bool x = pcf_var ? (pcf_mandal & 8) != 0 : true; if (L[0].takili) { if (!x) L[0].acik = false; else if (!L[0].acik) lazer_ac(&L[0]); } }

static int bul(uint8_t a, void **kim)
{
    int n = 0;
    for (int i = 0; i < 2; i++) if (L[i].takili && L[i].acik && L[i].adres == a) { *kim = &L[i]; n++; }
    if (n > 1) cakisma++;
    if (n) return 1;
    if (pcf_var && a == 0x20) return 2;
    if (mpu_var && a == 0x68) return 3;
    if (ina_var && a == 0x40) return 4;
    return 0;
}

static void sure(size_t bayt) { saat += 60 + (int64_t)bayt * 90; }

bool hat_yokla(uint8_t a) { void *k; sure(1); return !hat_bozuk && bul(a, &k) != 0; }
hat_cihaz_t hat_ekle(uint8_t a) { return (hat_cihaz_t)(size_t)(a + 1000); }
void hat_cikar(hat_cihaz_t c) { (void)c; }
void hat_kurtar(void) {}
int64_t hat_us(void) { return saat; }
void hat_bekle(int ms) { saat += (int64_t)ms * 1000; }

bool hat_yaz(hat_cihaz_t c, const uint8_t *b, size_t n)
{
    void *k = NULL;
    uint8_t a = (uint8_t)((size_t)c - 1000);
    sure(n + 1);
    int t = hat_bozuk ? 0 : bul(a, &k);
    if (!t) { bozuk_adres++; return false; }
    if (t == 1)
        for (int i = 0; i < 2; i++) {
            lazer_t *l = &L[i];
            if (!l->takili || !l->acik || l->adres != a) continue;
            for (size_t j = 1; j < n; j++) l->y[(uint8_t)(b[0] + j - 1)] = b[j];
            if (b[0] == 0x8A) { l->adres = b[1]; return true; }
            if (b[0] == 0xBF) { if (b[1]) lazer_ac(l); else l->y[0xC0] = 0; return true; }      /* yumuşak sıfırlama: adres 0x29'a döner */
            if (b[0] == 0x00 && b[1] == 0x02 && l->y[0x80] == 0) l->gecerli = l->y[0x91] == 0x3C;   /* 25 Aralık'ta kartta görüldü: stop_variable yanlışsa ölçümlerin hepsi geçersiz */
            if (b[0] == 0x00 && l->y[0xFF] == 0 && l->y[0x80] == 0) {          /* SYSRANGE_START */
                l->olcer = b[1] == 0x02 ? 2 : (b[1] & 1) ? 1 : l->olcer == 2 ? 2 : 0;
                l->hazir_us = saat + (b[1] == 0x02 ? 33000 : 5000);
            }
            if (b[0] == 0x0B && l->olcer == 2 && saat >= l->hazir_us) l->hazir_us = saat + 32000;
        }
    if (t == 2) { pcf_mandal = b[0]; pcf_uygula(); }
    if (t == 3) for (size_t j = 1; j < n; j++) mpu_y[b[0] + j - 1] = b[0] == 0x6B && (b[1] & 0x80) ? 0x40 : b[j];
    return true;
}

static void s16(uint8_t *b, float v) { int x = (int)lroundf(v); if (x > 32767) x = 32767; if (x < -32768) x = -32768; b[0] = (uint8_t)((x >> 8) & 0xFF); b[1] = (uint8_t)(x & 0xFF); }

static void dondur(const float *v, float *o) { for (int i = 0; i < 3; i++) o[i] = M[i][0] * v[0] + M[i][1] * v[1] + M[i][2] * v[2]; }

bool hat_oku(hat_cihaz_t c, uint8_t y, uint8_t *b, size_t n)
{
    void *k = NULL;
    sure(n + 3);
    int t = hat_bozuk ? 0 : bul((uint8_t)((size_t)c - 1000), &k);
    if (!t || t == 2) return false;
    memset(b, 0, n);
    if (t == 1) {
        lazer_t *l = k;
        if (y == 0x13) { b[0] = l->olcer && saat >= l->hazir_us ? 0x07 : 0; return true; }
        if (y == 0x83) { b[0] = 0x10; return true; }
        if (y == 0x14) { b[0] = (uint8_t)((l->gecerli ? l->durum : 0) << 3); b[10] = (uint8_t)(l->mm >> 8); b[11] = (uint8_t)l->mm; return true; }
        for (size_t j = 0; j < n; j++) b[j] = l->y[(uint8_t)(y + j)];
    } else if (t == 3) {
        if (y == 0x75) { b[0] = mpu_kimlik; return true; }
        if (mpu_y[0x6B] & 0x40) return true;                  /* uyuyor: sıfır okunur */
        float g0[3] = {0, 0, gyro_dunya}, g[3], a[3];
        dondur(g0, g); dondur(ivme_v, a);
        if (y == 0x3B) for (int i = 0; i < 3; i++) s16(b + i * 2, a[i] * 8192);
        if (y == 0x3B && n >= 14) for (int i = 0; i < 3; i++) s16(b + 8 + i * 2, (g[i] + gyro_kayma[i] + (rand() % 100 - 50) / 250.0f) * 32.8f);
    } else if (y == 0x01) s16(b, akim_ma * 10);
    else if (y == 0x02) { int v = (int)(6.0f / 0.004f) << 3; b[0] = (uint8_t)(v >> 8); b[1] = (uint8_t)v; }
    return true;
}

bool hat_al(hat_cihaz_t c, uint8_t *b, size_t n)
{
    void *k = NULL;
    sure(n + 1);
    if (hat_bozuk || bul((uint8_t)((size_t)c - 1000), &k) != 2) return false;
    uint8_t v = pcf_mandal;
    for (int i = 0; i < 3; i++) if (!basili[i]) v &= (uint8_t)~(1 << i);      /* COM + NC: serbestken toprağa bağlı */
    b[0] = v;
    return true;
}

/* ---------------------------------------------------------------- deneme */
static int hata_n;
static duyu_t d;
static bool duruyor = true;
#define BAK(kosul, ...) do { bool t_ = (kosul); printf("  %s ", t_ ? "ok  " : "HATA"); printf(__VA_ARGS__); printf("\n"); if (!t_) hata_n++; } while (0)

static void tur(int n) { for (int i = 0; i < n; i++) { int64_t s = saat; duyular_oku(&d, duruyor); if (saat < s + 10000) saat = s + 10000; } }

static void durus(float x, float y, float z)   /* sensörün arabadaki eğikliği, derece */
{
    float a = x / 57.29578f, b = y / 57.29578f, c = z / 57.29578f;
    float R[3][3] = {{cosf(b) * cosf(c), -cosf(b) * sinf(c), sinf(b)},
                     {sinf(a) * sinf(b) * cosf(c) + cosf(a) * sinf(c), -sinf(a) * sinf(b) * sinf(c) + cosf(a) * cosf(c), -sinf(a) * cosf(b)},
                     {-cosf(a) * sinf(b) * cosf(c) + sinf(a) * sinf(c), cosf(a) * sinf(b) * sinf(c) + sinf(a) * cosf(c), cosf(a) * cosf(b)}};
    memcpy(M, R, sizeof(M));
}

int main(int argc, char **argv)
{
    const char *s = argc > 1 ? argv[1] : "soguk";
    printf("== %s\n", s);
    saat = 1000000;
    L[0].takili = L[1].takili = pcf_var = mpu_var = ina_var = true;
    L[0].mm = 500; L[1].mm = 300; L[0].durum = L[1].durum = 11;
    ivme_v[2] = 1; akim_ma = 350; pcf_mandal = 0xFF; mpu_y[0x6B] = 0x40;
    durus(0, 0, 0);
    lazer_ac(&L[0]); lazer_ac(&L[1]);
    if (!strcmp(s, "sicak")) { L[1].adres = 0x2A; L[0].olcer = L[1].olcer = 2; }          /* yalnız kart yeniden başladı */
    if (!strcmp(s, "sicak_tek")) { pcf_var = mpu_var = ina_var = L[0].takili = false; L[1].olcer = 2; }   /* bugünkü araba, yalnız kart yeniden başladı */
    if (!strcmp(s, "bozuk91")) { pcf_var = mpu_var = ina_var = L[0].takili = false; L[1].olcer = 2; L[1].y[0x91] = 0; }   /* eski sürücünün bıraktığı hâl */
    if (!strcmp(s, "eski")) { pcf_var = mpu_var = ina_var = L[0].takili = false; }        /* arabanın 24 Aralık hâli */
    if (!strcmp(s, "solsuz")) L[0].takili = false;
    if (!strcmp(s, "ters")) durus(180, 0, 37);                                             /* MPU baş aşağı ve dönük takılmış */
    if (!strcmp(s, "egik")) durus(12, -8, 120);
    if (!strcmp(s, "6500")) { mpu_kimlik = 0x70; durus(3, 2, -90); }                       /* arabadaki gerçek parça */
    duyular_kur();
    duyu_bilgi_t *b = &duyu_bilgi;
    bool eski = !strcmp(s, "eski") || !strcmp(s, "sicak_tek") || !strcmp(s, "bozuk91"), solsuz = !strcmp(s, "solsuz");
    BAK(cakisma == 0, "aynı adreste iki sensör konuşmadı");
    BAK(b->sag.hazir && b->sag.adres == (eski ? 0x29 : 0x2A) && L[1].adres == b->sag.adres, "sağ göz 0x%02X", b->sag.adres);
    BAK(b->sol.hazir == !(eski || solsuz), "sol göz %s", b->sol.hazir ? "0x29" : "yok");
    tur(150);
    BAK(d.sag_mm == 300 && d.sol_mm == (eski || solsuz ? -1 : 500), "mesafeler sol %d sağ %d", (int)d.sol_mm, (int)d.sag_mm);
    if (eski) { BAK(!d.anahtar_var && !d.aci_var && !d.akim_var, "takılı olmayanlar yok sayıldı"); printf(hata_n ? "SONUC: %d hata\n" : "SONUC: tamam\n", hata_n); return hata_n; }

    BAK(d.aci_var && fabsf(d.aci) < 0.3f, "açı sıfırlandı (%.2f derece)", d.aci);
    duruyor = false;
    gyro_dunya = 200; tur(45); gyro_dunya = 0; tur(30);
    BAK(fabsf(d.aci - 90) < 1.5f, "sola 90 derece dönüş %.1f okundu", d.aci);
    gyro_dunya = -200; tur(90); gyro_dunya = 0; tur(30);
    BAK(fabsf(d.aci + 90) < 2.0f, "sağa 180 derece sonra %.1f okundu", d.aci);
    duruyor = true; float a0 = d.aci; tur(3000);
    BAK(fabsf(d.aci - a0) < 0.7f, "30 saniye dururken kayma %.2f derece", d.aci - a0);
    BAK(d.akim_var && fabsf(d.akim_ma - 350) < 1 && fabsf(b->gerilim_v - 6) < 0.01f, "akım %.0f mA, gerilim %.2f V", d.akim_ma, b->gerilim_v);

    BAK(mpu_y[0x1D] == (mpu_kimlik >= 0x70 ? 3 : 0), "ivme süzgeci %s", mpu_kimlik >= 0x70 ? "ayrı yazmaçtan ayarlandı" : "dönüşle ortak");
    int say_ = 0; float en = 0;
    #define SAY(n) do { say_ = 0; en = 0; for (int i_ = 0; i_ < (n); i_++) { tur(1); say_ += d.carpti; if (b->sarsinti > en) en = b->sarsinti; } } while (0)
    duyu_carpma_g = 0.8f; duruyor = false; SAY(100); BAK(!say_ && en < 0.05f, "dururken sarsıntı yok (%.2f g)", en);
    ivme_v[0] = 0.35f; SAY(20); ivme_v[0] = 0; SAY(10); ivme_v[0] = -0.45f; SAY(12); BAK(!say_, "kalkış ve fren çarpma sayılmadı (%.2f g)", en); ivme_v[0] = 0; SAY(60);
    ivme_v[2] = 2.6f; SAY(2); ivme_v[2] = 0.2f; SAY(2); ivme_v[2] = 1; SAY(20); BAK(!say_, "düşey darbe (derz, halı kenarı) çarpma sayılmadı"); SAY(60);
    ivme_v[0] = -1.6f; tur(1); BAK(d.carpti, "önden darbe ilk turda görüldü (%.2f g)", b->sarsinti); ivme_v[0] = 0; SAY(60); BAK(d.carpti == 0, "darbe geçti");
    ivme_v[1] = 1.4f; tur(1); BAK(d.carpti, "yandan darbe görüldü (%.2f g)", b->sarsinti); ivme_v[1] = 0; SAY(60);
    duyu_carpma_g = 0; ivme_v[0] = -2; tur(1); BAK(!d.carpti && b->sarsinti > 1.5f, "ayar 0 iken ölçülür ama çarpma sayılmaz"); ivme_v[0] = 0; tur(60); duruyor = true;

    BAK(!d.on_sol && !d.on_sag && !d.arka, "anahtarlar serbest");
    basili[0] = 1; tur(1); BAK(!d.on_sol, "tek okumada basılı sayılmaz"); tur(1); BAK(d.on_sol && !d.on_sag && !d.arka, "sol ön 20 ms'de görüldü");
    basili[0] = 0; basili[2] = 1; tur(3); BAK(!d.on_sol && d.arka, "arka görüldü"); basili[2] = 0; tur(3);
    pcf_var = false; tur(30); BAK(d.on_sol && d.on_sag && d.arka, "anahtar kartı susunca üçü de basılı sayılır"); pcf_var = true; tur(3); BAK(!d.on_sol, "geri gelince serbest");

    L[1].mm = 40; L[1].durum = 4; tur(12); BAK(d.sag_mm == GOZ_UZAK, "geçersiz ölçüm 'uzak' sayılır"); L[1].durum = 11; L[1].mm = 300; tur(12); BAK(d.sag_mm == 300, "geçerli ölçüm geri geldi");
    L[1].takili = false; duruyor = false; tur(40); BAK(d.sag_mm == -1 && d.sag_takili, "göz kopunca -1");
    lazer_ac(&L[1]); L[1].takili = true; L[1].adres = 0x2A; tur(100); BAK(d.sag_mm == -1, "giderken yeniden kurulmaz");
    duruyor = true; tur(300); BAK(d.sag_mm == 300, "durunca yeniden kuruldu");
    int sol0 = solsuz ? -1 : 500;                          /* 26 Aralık, yerde: çarpınca iki gözün elektriği bir an kesildi, ikisi de 0x29'a döndü */
    duruyor = false; if (!solsuz) lazer_ac(&L[0]); lazer_ac(&L[1]); tur(60); BAK(d.sag_mm == -1 && d.sol_mm == -1, "iki göz birden sıfırlanınca ikisi de susar");
    duruyor = true; tur(300); BAK(d.sol_mm == sol0 && d.sag_mm == 300 && L[1].adres == 0x2A, "durunca ikisi de geri geldi (sol %d, sağ %d)", (int)d.sol_mm, (int)d.sag_mm);
    lazer_ac(&L[1]); tur(400); BAK(d.sol_mm == sol0 && d.sag_mm == 300 && L[1].adres == 0x2A, "yalnız sağ göz sıfırlanınca da geri geldi");
    if (!solsuz) { lazer_ac(&L[0]); tur(400); BAK(d.sol_mm == 500 && d.sag_mm == 300, "yalnız sol göz sıfırlanınca da geri geldi"); }

    ivme_v[0] = 0.98f; ivme_v[2] = 0.17f; tur(60); BAK(d.devrik, "80 derece yatınca devrik (%.0f)", b->egim);
    ivme_v[0] = 0.26f; ivme_v[2] = 0.97f; tur(60); BAK(!d.devrik, "15 derece eğim sorun değil (%.0f)", b->egim); ivme_v[0] = 0; ivme_v[2] = 1;
    duruyor = false; tur(500); BAK(b->en_uzun_us < 8000, "bir okuma turu en çok %d us (10 ms'de bir tekrarlanır)", b->en_uzun_us);
    duyular_aci_sifirla(); duruyor = true; for (int i = 0; i < 20; i++) { gyro_dunya = i % 2 ? 15.0f : -15.0f; tur(20); } BAK(!d.aci_var, "sallanırken sıfırlanmaz"); gyro_dunya = 0; tur(150); BAK(d.aci_var, "durunca sıfırlandı");
    printf(hata_n ? "SONUC: %d hata\n" : "SONUC: tamam\n", hata_n);
    return hata_n;
}
