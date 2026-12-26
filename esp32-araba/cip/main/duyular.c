/* I2C duyuları. Yazmaç bilgileri veri sayfalarından: MPU-6000/6050 Register Map (RM-MPU-6000A), INA219 (SBOS448),
 * PCF8574 (SCPS068); göz için goz.c. */
#include "duyular.h"
#include <math.h>
#include <stdio.h>
#include <string.h>

/* PCF8574: P0 sol ön, P1 sağ ön, P2 arka anahtar (COM + NC: serbest = 0, basılı ya da kablo kopuk = 1); P3 sol gözün XSHUT'ı.
 * Yarı çift yönlü çıkış: 1 yazılan bacak zayıf yukarı çekilir ve okunabilir, 0 yazılan yere çekilir. */
#define P_SOL 0x01
#define P_SAG 0x02
#define P_ARKA 0x04
#define P_XSHUT 0x08

#define GOZ_ILK 0x29
#define GOZ_SAG 0x2A        /* sağ göz açılışta buraya taşınır, sol 0x29'da kalır */
#define GOZ_SUSTU_US 300000

#define MPU_LSB 32.8f       /* ±1000 derece/sn */
#define IVME_LSB 8192.0f    /* ±4 g */
#define SIFIR_N 100         /* sıfır noktası: 1 saniyelik ortalama */
#define DEVRIK_DERECE 50.0f
#define SARSINTI_PAY 0.1f   /* yatay ivmenin yavaş ortalaması (~100 ms): eğim, kalkış ve fren bununla çıkar, geriye darbe kalır */

duyu_bilgi_t duyu_bilgi;
float duyu_aci_carpan = 1.0f;
float duyu_carpma_g;

static hat_cihaz_t c_anahtar, c_aci, c_akim;
static uint8_t onceki_an = 0xFF;
static int an_hata, aci_hata, akim_hata;
static float son_akim;
static bool son_on_sol, son_on_sag, son_arka;
/* açı */
static double aci;
static float onceki_hiz;
static int64_t aci_us;
static int sifir_n;
static float top_g[3], top_a[3], en_az_g[3], en_cok_g[3];
static int devrik_n;
static float yatay[3];
/* susan göz */
static int64_t son_deneme_us;

static bool say(bool ok) { if (!ok) duyu_bilgi.hat_hatasi++; return ok; }

/* ---------------------------------------------------------------- kurulum */
static uint8_t ara(uint8_t bas, uint8_t son)
{
    for (int a = bas; a <= son; a++)
        if (a != 0x3C && a != 0x3D && hat_yokla((uint8_t)a)) return (uint8_t)a;   /* 0x3C/0x3D ekranın adresi */
    return 0;
}

static bool anahtar_yaz(bool xshut)
{
    uint8_t v = (uint8_t)(0xFF & ~(xshut ? 0 : P_XSHUT));
    return say(hat_yaz(c_anahtar, &v, 1));
}

static void gozleri_kur(void)
{
    duyu_bilgi_t *b = &duyu_bilgi;
    if (c_anahtar) { anahtar_yaz(false); hat_bekle(10); }     /* sol göz kapalı: sağla aynı adreste karışmasın */
    if (hat_yokla(GOZ_SAG)) goz_kur(&b->sag, GOZ_SAG);        /* yalnız kart yeniden başlamış, sağ göz zaten taşınmış */
    else if (hat_yokla(GOZ_ILK)) {
        if (!c_anahtar) goz_kur(&b->sag, GOZ_ILK);            /* PCF8574 yok: arabanın tek gözlü hâli */
        else if (goz_adres_degistir(GOZ_ILK, GOZ_SAG)) goz_kur(&b->sag, GOZ_SAG);
        else printf("sağ göz 0x2A'ya taşınamadı\n");
    }
    if (c_anahtar) {
        anahtar_yaz(true);
        hat_bekle(10);
        if (hat_yokla(GOZ_ILK)) goz_kur(&b->sol, GOZ_ILK);
    }
}

static bool aci_kur(void)
{
    duyu_bilgi_t *b = &duyu_bilgi;
    if (!c_aci) c_aci = hat_ekle(b->aci_adres);
    if (!hat_oku(c_aci, 0x75, &b->aci_kimlik, 1)) return false;
    bool ok = hat_yaz1(c_aci, 0x6B, 0x80);                    /* baştan başlat */
    hat_bekle(100);
    ok &= hat_yaz1(c_aci, 0x6B, 0x01);                        /* uyan, saat gyrodan */
    hat_bekle(20);
    ok &= hat_yaz1(c_aci, 0x1A, 0x03);                        /* süzgeç 42-44 Hz */
    ok &= hat_yaz1(c_aci, 0x19, 0x04);                        /* 200 örnek/sn */
    ok &= hat_yaz1(c_aci, 0x1B, 0x10);                        /* gyro ±1000 derece/sn */
    ok &= hat_yaz1(c_aci, 0x1C, 0x08);                        /* ivme ±4 g */
    if (b->aci_kimlik >= 0x70) ok &= hat_yaz1(c_aci, 0x1D, 0x03);   /* MPU-6500 ailesinde ivmenin süzgeci ayrı yazmaçta: 45 Hz, darbe bir tura düşmesin */
    hat_bekle(50);
    duyular_aci_sifirla();
    return ok;
}

static bool akim_kur(void)
{
    if (!c_akim) c_akim = hat_ekle(duyu_bilgi.akim_adres);
    uint8_t b[3] = {0x00, 0x19, 0xDF};                        /* 16 V, ±320 mV, 8 ölçüm ortalaması, sürekli */
    return hat_yaz(c_akim, b, 3);
}

void duyular_kur(void)
{
    duyu_bilgi_t *b = &duyu_bilgi;
    b->anahtar_adres = ara(0x20, 0x27);
    if (!b->anahtar_adres) b->anahtar_adres = ara(0x38, 0x3F);   /* PCF8574A */
    if (b->anahtar_adres) c_anahtar = hat_ekle(b->anahtar_adres);
    gozleri_kur();
    b->aci_adres = ara(0x68, 0x69);
    if (b->aci_adres && !aci_kur()) { printf("MPU6050 0x%02X kurulamadı\n", b->aci_adres); b->aci_adres = 0; }
    b->akim_adres = hat_yokla(0x40) ? 0x40 : 0;
    if (b->akim_adres && !akim_kur()) { printf("INA219 kurulamadı\n"); b->akim_adres = 0; }
    printf("duyular: sol göz %s, sağ göz %s, anahtarlar %s, açı %s, akım %s\n", b->sol.hazir ? "var" : "YOK", b->sag.hazir ? "var" : "YOK",
           b->anahtar_adres ? "var" : "YOK", b->aci_adres ? "var" : "YOK", b->akim_adres ? "var" : "YOK");
}

void duyular_aci_sifirla(void)
{
    duyu_bilgi.aci_hazir = false;
    sifir_n = 0;
}

void duyular_tara(void)
{
    int n = 0;
    for (int a = 0x08; a < 0x78; a++)
        if (hat_yokla((uint8_t)a)) {
            const char *ad = a == GOZ_ILK ? (duyu_bilgi.anahtar_adres ? "sol göz" : "göz") : a == GOZ_SAG ? "sağ göz" : a == 0x3C || a == 0x3D ? "ekran"
                           : a == duyu_bilgi.anahtar_adres || (a >= 0x20 && a <= 0x27) ? "anahtar kartı PCF8574" : a == 0x68 || a == 0x69 ? "açı MPU6050"
                           : a == 0x40 ? "akım INA219" : "?";
            printf("bulundu: 0x%02X (%s)\n", a, ad);
            n++;
        }
    printf("I2C taraması bitti: %d cihaz\n", n);
}

/* ---------------------------------------------------------------- okuma */
static void goz_oku(goz_t *g, int32_t *takili, int32_t *mm)
{
    *takili = g->sayi > 0 || g->hazir;
    if (!*takili) { *mm = -1; return; }
    int r = goz_yokla(g);
    if (r < 0) duyu_bilgi.hat_hatasi++;
    *mm = g->mm >= 0 && hat_us() - g->son_us < GOZ_SUSTU_US ? g->mm : -1;
}

/* Susan göz: araba dururken iki saniyede bir iki göz baştan kurulur (~0,3 sn sürer, giderken yapılmaz). Elektriği bir an kesilen
   göz fabrika adresine (0x29) döner; ikisi aynı adreste kalınca tek tek kurmak yetmez, sol kapalıyken sağ yeniden taşınır.
   26 Aralık'ta yerde oldu: çarpınca iki göz birden sustu ve ancak elektrik kesilince geri geldi. */
static void gozleri_uyandir(const duyu_t *d, bool duruyor)
{
    duyu_bilgi_t *b = &duyu_bilgi;
    int64_t simdi = hat_us();
    bool sol = d->sol_takili && d->sol_mm < 0 && simdi - b->sol.son_us > 500000;
    bool sag = d->sag_takili && d->sag_mm < 0 && simdi - b->sag.son_us > 500000;
    if (!duruyor || !(sol || sag) || simdi - son_deneme_us < 2000000) return;
    son_deneme_us = simdi;
    if (!hat_yokla(GOZ_ILK) && !hat_yokla(GOZ_SAG)) hat_kurtar();
    gozleri_kur();
}

static void anahtar_oku(duyu_t *d)
{
    duyu_bilgi_t *b = &duyu_bilgi;
    d->anahtar_var = b->anahtar_adres != 0;
    if (!d->anahtar_var) return;
    uint8_t v = 0xFF;
    if (say(hat_al(c_anahtar, &v, 1))) {
        an_hata = 0;
        uint8_t ikisi = v & onceki_an;                        /* basılı sayılmak için iki okuma (20 ms) üst üste */
        onceki_an = v;
        b->anahtar_ham = v;
        son_on_sol = ikisi & P_SOL; son_on_sag = ikisi & P_SAG; son_arka = ikisi & P_ARKA;
    } else if (++an_hata > 20) son_on_sol = son_on_sag = son_arka = true;   /* 0,2 sn cevap yok: güvende kal, basılı say */
    d->on_sol = son_on_sol; d->on_sag = son_on_sag; d->arka = son_arka;
}

static void ucl(const uint8_t *b, float bolen, float *v)
{
    for (int i = 0; i < 3; i++) v[i] = (float)(int16_t)((b[i * 2] << 8) | b[i * 2 + 1]) / bolen;
}

/* Sıfır noktası: araba 1 saniye kıpırdamadan durunca gyro ortalaması ve "yukarı" yönü. Kartın nasıl takıldığı fark etmez:
 * dönüş hızı her zaman yukarı yönünün çevresinde hesaplanır. */
static void sifir_ara(const float *g, const float *a)
{
    if (!sifir_n)
        for (int i = 0; i < 3; i++) { top_g[i] = top_a[i] = 0; en_az_g[i] = 1e9f; en_cok_g[i] = -1e9f; }
    for (int i = 0; i < 3; i++) {
        top_g[i] += g[i]; top_a[i] += a[i];
        if (g[i] < en_az_g[i]) en_az_g[i] = g[i];
        if (g[i] > en_cok_g[i]) en_cok_g[i] = g[i];
        if (en_cok_g[i] - en_az_g[i] > 3.0f) { sifir_n = 0; return; }   /* kıpırdadı: baştan */
    }
    if (++sifir_n < SIFIR_N) return;
    float u = 0;
    for (int i = 0; i < 3; i++) { duyu_bilgi.gyro_sifir[i] = top_g[i] / SIFIR_N; duyu_bilgi.yukari[i] = top_a[i] / SIFIR_N; u += duyu_bilgi.yukari[i] * duyu_bilgi.yukari[i]; }
    u = sqrtf(u);
    sifir_n = 0;
    if (u < 0.7f || u > 1.3f) return;                         /* yerçekimi 1 g değil: sensör daha hazır değil */
    for (int i = 0; i < 3; i++) duyu_bilgi.yukari[i] /= u;
    duyu_bilgi.aci_hazir = true;
}

/* Çarpma: yatay ivme birden sıçrar. Düşey sarsıntı (halı kenarı, derz) yukarı yönünde kaldığı için sayılmaz. */
static void sarsinti_bak(duyu_t *d)
{
    duyu_bilgi_t *b = &duyu_bilgi;
    float dik = 0, t = 0;
    for (int i = 0; i < 3; i++) dik += b->ivme[i] * b->yukari[i];
    for (int i = 0; i < 3; i++) {
        float f = b->ivme[i] - dik * b->yukari[i] - yatay[i];
        yatay[i] += SARSINTI_PAY * f;
        t += f * f;
    }
    b->sarsinti = sqrtf(t);
    if (b->sarsinti > b->sarsinti_en) b->sarsinti_en = b->sarsinti;
    d->carpti = duyu_carpma_g > 0 && b->sarsinti > duyu_carpma_g;
}

static void aci_oku(duyu_t *d, bool duruyor)
{
    duyu_bilgi_t *b = &duyu_bilgi;
    d->aci_var = 0;
    d->devrik = 0;
    d->carpti = 0;
    b->sarsinti = 0;
    if (!b->aci_adres) return;
    uint8_t r[14];                                            /* ivme 6, sıcaklık 2, dönüş 6: hepsi aynı andan */
    float g[3];
    int64_t simdi = hat_us();
    if (!say(hat_oku(c_aci, 0x3B, r, 14))) {
        /* Yarım saniye cevap yoksa açı yok sayılır; duruyorken yeniden kurulur. */
        if (++aci_hata < 5) { d->aci_var = b->aci_hazir; d->aci = (float)aci; d->aci_hizi = onceki_hiz; }
        else if (aci_hata % 200 == 0 && duruyor) aci_kur();
        aci_us = simdi;
        return;
    }
    aci_hata = 0;
    ucl(r, IVME_LSB, b->ivme);
    ucl(r + 8, MPU_LSB, g);
    if (!b->aci_hazir) { if (duruyor) sifir_ara(g, b->ivme); else sifir_n = 0; aci_us = simdi; return; }
    float hiz = 0, en = 0;
    for (int i = 0; i < 3; i++) {
        float f = g[i] - b->gyro_sifir[i];
        hiz += f * b->yukari[i];
        if (fabsf(f) > en) en = fabsf(f);
    }
    if (duruyor && en < 1.5f)                                 /* dururken sıfır noktası ısınmayla kayar: yavaşça izle */
        for (int i = 0; i < 3; i++) b->gyro_sifir[i] += 0.002f * (g[i] - b->gyro_sifir[i]);
    hiz *= duyu_aci_carpan;
    float dt = aci_us ? (float)(simdi - aci_us) / 1e6f : 0;
    if (dt > 0.1f) dt = 0.1f;
    aci += (hiz + onceki_hiz) * 0.5f * dt;
    onceki_hiz = hiz;
    aci_us = simdi;
    d->aci_var = 1;
    d->aci = (float)aci;
    d->aci_hizi = hiz;
    sarsinti_bak(d);
    if (b->tur % 10 == 0) {
        float n = 0, k = 0;
        for (int i = 0; i < 3; i++) { n += b->ivme[i] * b->ivme[i]; k += b->ivme[i] * b->yukari[i]; }
        n = sqrtf(n);
        k = n > 0.1f ? k / n : 1;
        b->egim = acosf(k > 1 ? 1 : k < -1 ? -1 : k) * 57.29578f;
        devrik_n = n > 0.5f && b->egim > DEVRIK_DERECE ? devrik_n + 1 : 0;
    }
    d->devrik = devrik_n >= 3;                                /* 0,3 sn */
}

static void akim_oku(duyu_t *d)
{
    duyu_bilgi_t *b = &duyu_bilgi;
    d->akim_var = b->akim_adres != 0 && akim_hata < 10;
    if (!b->akim_adres) return;
    uint8_t r[2];
    if (b->tur % 2 == 0) {
        if (say(hat_oku(c_akim, 0x01, r, 2))) { akim_hata = 0; son_akim = (float)(int16_t)((r[0] << 8) | r[1]) * 0.1f; }   /* 10 uV / 0,1 ohm */
        else akim_hata++;
    } else if (b->tur % 100 == 51 && say(hat_oku(c_akim, 0x02, r, 2))) b->gerilim_v = (float)(((r[0] << 8) | r[1]) >> 3) * 0.004f;
    d->akim_ma = son_akim;
}

void duyular_oku(duyu_t *d, bool duruyor)
{
    int64_t bas = hat_us();
    duyu_bilgi.tur++;
    d->us = bas;
    anahtar_oku(d);
    aci_oku(d, duruyor);
    goz_oku(&duyu_bilgi.sol, &d->sol_takili, &d->sol_mm);
    goz_oku(&duyu_bilgi.sag, &d->sag_takili, &d->sag_mm);
    gozleri_uyandir(d, duruyor);
    akim_oku(d);
    int sure = (int)(hat_us() - bas);
    if (sure > duyu_bilgi.en_uzun_us && !duruyor) duyu_bilgi.en_uzun_us = sure;
}
