/* Komut kalıbı: metin <-> adımlar. Ayrıntı kalip.h'de. */
#include "kalip.h"
#include <stdio.h>
#include <string.h>

static const char *IS_AD[IS_SAYISI] = {"ileri", "geri", "sag", "sol", "hiz", "dur", "gez", "isik", "yapamam"};
static const char *HIZ_AD[HIZ_SAYISI] = {"yavas", "normal", "hizli"};
static const char *ISIK_AD[ISIK_SAYISI] = {"sondur", "yak", "kirmizi", "yesil", "mavi", "sari", "beyaz"};

static int bul(const char *s, const char *const *liste, int n)
{
    for (int i = 0; i < n; i++)
        if (!strcmp(s, liste[i])) return i;
    return -1;
}

static int rakam(char c) { return c >= '0' && c <= '9'; }

/* Yalnız rakam; en çok 4 hane. Değilse -1. */
static int sayi(const char *s)
{
    int v = 0, i = 0;
    for (; s[i]; i++) {
        if (!rakam(s[i]) || i >= 4) return -1;
        v = v * 10 + (s[i] - '0');
    }
    return i ? v : -1;
}

/* "5", "1.5", "0.75" (en çok 2 ondalık) x carpan, yuvarlanmış. Değilse -1. */
static int ondalik(const char *s, int carpan)
{
    int v = 0, i = 0, bol = 1, on = 0;
    for (; rakam(s[i]); i++) { if (i >= 3) return -1; v = v * 10 + (s[i] - '0'); }
    if (!i) return -1;
    if (s[i] == '.') for (i++; rakam(s[i]); i++) { if (++on > 2) return -1; v = v * 10 + (s[i] - '0'); bol *= 10; }
    if (s[i] || (bol == 1 && on == 0 && strchr(s, '.'))) return -1;
    return (v * carpan + bol / 2) / bol;
}

static int adim_coz(char *k[], int n, adim_t *a)
{
    int is = bul(k[0], IS_AD, IS_SAYISI);
    if (is < 0) return KALIP_BILINMEYEN;
    a->is = is;
    a->birim = BR_YOK;
    a->deger = 0;
    switch (is) {
        case IS_DUR: case IS_YAPAMAM:
            return n == 1 ? KALIP_TAMAM : KALIP_DEGER;
        case IS_HIZ: case IS_ISIK: {
            if (n != 2) return KALIP_DEGER;
            int v = is == IS_HIZ ? bul(k[1], HIZ_AD, HIZ_SAYISI) : bul(k[1], ISIK_AD, ISIK_SAYISI);
            if (v < 0) return KALIP_DEGER;
            a->birim = BR_SECIM;
            a->deger = v;
            return KALIP_TAMAM;
        }
        case IS_SAG: case IS_SOL: {
            if (n == 1) return KALIP_TAMAM;
            int v = n == 2 ? sayi(k[1]) : -1;
            if (v < 0) return KALIP_DEGER;
            if (v < DERECE_EN_AZ || v > DERECE_EN_COK) return KALIP_SINIR;
            a->birim = BR_DERECE;
            a->deger = v;
            return KALIP_TAMAM;
        }
        default: {  /* ileri, geri, gez */
            if (n == 1) return KALIP_TAMAM;
            if (n != 3) return KALIP_DEGER;
            int sure = !strcmp(k[2], "sn") || !strcmp(k[2], "dk"), yol = is != IS_GEZ && (!strcmp(k[2], "cm") || !strcmp(k[2], "m"));
            if (!sure && !yol) return KALIP_DEGER;
            int v = !strcmp(k[2], "dk") ? ondalik(k[1], 60) : !strcmp(k[2], "m") ? ondalik(k[1], 100) : sayi(k[1]);
            if (v < 0) return KALIP_DEGER;
            if (sure && (v < 1 || v > (is == IS_GEZ ? GEZ_SN_EN_COK : SN_EN_COK))) return KALIP_SINIR;
            if (yol && (v < CM_EN_AZ || v > CM_EN_COK)) return KALIP_SINIR;
            a->birim = sure ? BR_SN : BR_CM;
            a->deger = v;
            return KALIP_TAMAM;
        }
    }
}

int kalip_coz(const char *metin, program_t *p)
{
    char b[128];
    memset(p, 0, sizeof(*p));
    if (!metin || strlen(metin) >= sizeof(b)) return metin ? KALIP_DEGER : KALIP_BOS;
    strcpy(b, metin);
    char *s = b;
    while (s) {
        char *son = strchr(s, ';');
        if (son) *son = '\0';
        char *k[4];
        int n = 0;
        for (char *q = s; *q;) {                      /* boşluklarla ayrılmış en çok 3 söz */
            while (*q == ' ') q++;
            if (!*q) break;
            if (n == 4) return KALIP_DEGER;
            k[n++] = q;
            while (*q && *q != ' ') q++;
            if (*q) *q++ = '\0';
        }
        if (n > 3) return KALIP_DEGER;
        if (n) {
            if (p->n >= ADIM_EN_COK) return KALIP_COK;
            int r = adim_coz(k, n, &p->a[p->n]);
            if (r != KALIP_TAMAM) return r;
            p->n++;
        }
        s = son ? son + 1 : NULL;
    }
    return p->n ? KALIP_TAMAM : KALIP_BOS;
}

/* 150 cm -> "1.5 m", 90 sn -> "1.5 dk"; sondaki sıfırlar atılır */
static void olculu(char *s, size_t n, const char *ad, int v, int bol, const char *birim)
{
    int tam = v / bol, kes = (v % bol) * 100 / bol;
    if (!kes) snprintf(s, n, "%s %d %s", ad, tam, birim);
    else if (kes % 10 == 0) snprintf(s, n, "%s %d.%d %s", ad, tam, kes / 10, birim);
    else snprintf(s, n, "%s %d.%02d %s", ad, tam, kes, birim);
}

int kalip_yaz(const program_t *p, char *buf, size_t n)
{
    size_t u = 0;
    if (n) buf[0] = '\0';
    for (int i = 0; i < p->n; i++) {
        const adim_t *a = &p->a[i];
        char s[24];
        const char *ad = a->is >= 0 && a->is < IS_SAYISI ? IS_AD[a->is] : "?";
        if (a->birim == BR_CM && a->deger >= 100) olculu(s, sizeof(s), ad, a->deger, 100, "m");
        else if (a->birim == BR_CM) snprintf(s, sizeof(s), "%s %d cm", ad, (int)a->deger);
        else if (a->birim == BR_SN && a->deger >= 60 && a->deger % 30 == 0) olculu(s, sizeof(s), ad, a->deger, 60, "dk");
        else if (a->birim == BR_SN) snprintf(s, sizeof(s), "%s %d sn", ad, (int)a->deger);
        else if (a->birim == BR_DERECE) snprintf(s, sizeof(s), "%s %d", ad, (int)a->deger);
        else if (a->birim == BR_SECIM) snprintf(s, sizeof(s), "%s %s", ad, a->is == IS_HIZ ? HIZ_AD[a->deger % HIZ_SAYISI] : ISIK_AD[a->deger % ISIK_SAYISI]);
        else snprintf(s, sizeof(s), "%s", ad);
        int r = snprintf(buf + u, n > u ? n - u : 0, "%s%s", i ? "; " : "", s);
        if (r < 0 || u + (size_t)r >= n) break;
        u += (size_t)r;
    }
    return (int)u;
}

const char *kalip_hata(int kod)
{
    switch (kod) {
        case KALIP_TAMAM: return "tamam";
        case KALIP_BOS: return "boş komut";
        case KALIP_BILINMEYEN: return "bilinmeyen iş";
        case KALIP_DEGER: return "ölçü anlaşılmadı";
        case KALIP_COK: return "en çok 4 iş";
        case KALIP_SINIR: return "ölçü sınırın dışında";
        default: return "?";
    }
}

/* ---------------------------------------------------------------- önek denetimi (dil modeli için)
 * # : 1-3 haneli tam sayı, sıfırla başlamaz.  % : en çok 2 hane ve 2 ondalık ("5", "1.5", "0.75"). */
static const char *const SABLON[] = {
    "ileri", "ileri # cm", "ileri % m", "ileri # sn", "geri", "geri # cm", "geri % m", "geri # sn", "sag", "sag #", "sol", "sol #",
    "hiz yavas", "hiz normal", "hiz hizli", "dur", "gez", "gez # sn", "gez % dk", "isik yak", "isik sondur", "isik kirmizi", "isik yesil",
    "isik mavi", "isik sari", "isik beyaz", "yapamam",
};
#define SABLON_N ((int)(sizeof(SABLON) / sizeof(SABLON[0])))

/* s[0..u) şablona uyuyor mu: 0 hayır, 1 başı uyuyor, 2 tam */
static int es(const char *t, const char *s, const char *son)
{
    for (; *t; t++) {
        if (s == son) return 1;
        if (*t == '#' || *t == '%') {
            int n = 0, cok = *t == '#' ? 3 : 2;
            if (!rakam(*s)) return 0;
            if (*s == '0') { if (*t == '#') return 0; if (++s == son) return 1; if (*s != '.') return 0; }
            else while (s < son && rakam(*s) && n < cok) { s++; n++; }
            if (*t == '%' && s < son && *s == '.') {
                int m = 0;
                for (s++; s < son && rakam(*s) && m < 2; s++) m++;
                if (s == son) return 1;
                if (!m || s[-1] == '0') return 0;
            }
            continue;
        }
        if (*s++ != *t) return 0;
    }
    return s == son ? 2 : 0;
}

static int adim_es(const char *s, const char *son, int kacinci)
{
    int en = 0;
    for (int i = 0; i < SABLON_N && en < 2; i++) {
        if (kacinci > 0 && i == SABLON_N - 1) break;            /* "yapamam" yalnız başına */
        int r = es(SABLON[i], s, son);
        if (r > en) en = r;
    }
    return en;
}

int kalip_onek(const char *s)
{
    for (int k = 0; k < ADIM_EN_COK; k++) {
        const char *ayrac = strchr(s, ';'), *son = s + strlen(s);
        if (!ayrac) return adim_es(s, son, k);
        if (k == ADIM_EN_COK - 1 || adim_es(s, ayrac, k) != 2 || (k == 0 && !strncmp(s, "yapamam", 7))) return 0;
        if (ayrac + 1 == son) return 1;
        if (ayrac[1] != ' ') return 0;
        s = ayrac + 2;
        if (s == son) return 1;
    }
    return 0;
}

/* ---------------------------------------------------------------- cümle sadeleştirme */
void cumle_sade(const char *u, char *b, size_t n)
{
    static const struct { uint16_t k; char h; } TR[] = {{0xE7, 'c'}, {0xC7, 'c'}, {0x11F, 'g'}, {0x11E, 'g'}, {0x131, 'i'}, {0x130, 'i'}, {0xF6, 'o'}, {0xD6, 'o'},
        {0x15F, 's'}, {0x15E, 's'}, {0xFC, 'u'}, {0xDC, 'u'}, {0xE2, 'a'}, {0xC2, 'a'}, {0xEE, 'i'}, {0xCE, 'i'}, {0xFB, 'u'}, {0xDB, 'u'}};
    size_t j = 0;
    const unsigned char *s = (const unsigned char *)u;
    if (!n) return;
#define EKLE(h) do { if (j + 1 < n) b[j++] = (h); } while (0)
    while (*s && j + 1 < n) {
        uint32_t k = *s++;
        if (k >= 0xC0 && (*s & 0xC0) == 0x80) {                  /* UTF-8 çözümü */
            int kalan = k >= 0xF0 ? 3 : k >= 0xE0 ? 2 : 1;
            k &= 0x3F >> kalan;
            while (kalan-- && (*s & 0xC0) == 0x80) k = (k << 6) | (*s++ & 0x3F);
        }
        char h = 0;
        if (k >= 'A' && k <= 'Z') h = (char)(k + 32);
        else if ((k >= 'a' && k <= 'z') || (k >= '0' && k <= '9')) h = (char)k;
        else if ((k == ',' || k == '.') && j && rakam(b[j - 1]) && rakam((char)*s)) h = '.';
        else if (k == '\'' || k == 0x2019 || k == 0x307) continue;   /* kesme işareti; İ'nin ayrı noktası */
        else if (k == 0xB0) { const char *d = " derece "; if (j && b[j - 1] == ' ') d++; while (*d) EKLE(*d++); continue; }
        else for (size_t i = 0; i < sizeof(TR) / sizeof(TR[0]); i++) if (TR[i].k == k) h = TR[i].h;
        if (!h) { if (j && b[j - 1] != ' ') EKLE(' '); continue; }
        if (j && h != '.' && b[j - 1] != ' ' && b[j - 1] != '.' && rakam(h) != rakam(b[j - 1])) EKLE(' ');
        EKLE(h);
    }
#undef EKLE
    while (j && b[j - 1] == ' ') j--;
    b[j] = '\0';
}
