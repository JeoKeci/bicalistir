/* Cümleden komuta. Ne yaptığı ve nedeni anla.h'de. */
#include "anla.h"
#include <stdbool.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "kalip.h"

#define SOZ_N 72
#define UZUN 300
#define PARCA_EN_COK 48

/* 3.000 geliştirme cümlesinde seçildi: bütününü de sormak %0,2 daha doğru ama süreyi ikiye katlayabiliyor */
anla_ayar_t anla_ayar = {.duzelt = 1, .sayi = 1, .bol = 10, .bol_adim = 0};

/* ---------------------------------------------------------------- söz yardımcıları */
static bool bas(const char *s, const char *on) { return !strncmp(s, on, strlen(on)); }
static bool esit(const char *s, const char *const *l) { for (; *l; l++) if (!strcmp(s, *l)) return true; return false; }

/* Boşluklardan ayırır; s değişir. */
static int sozler(char *s, char *w[])
{
    int n = 0;
    for (char *p = strtok(s, " "); p && n < SOZ_N; p = strtok(NULL, " ")) w[n++] = p;
    return n;
}

static void ekle(char *b, size_t n, const char *s)
{
    size_t u = strlen(b);
    snprintf(b + u, n - u, "%s%s", u ? " " : "", s);
}

/* ---------------------------------------------------------------- sayılar */
static const struct { const char *ad; int v; } SAYI[] = {
    {"bir", 1}, {"iki", 2}, {"uc", 3}, {"dort", 4}, {"bes", 5}, {"alti", 6}, {"yedi", 7}, {"sekiz", 8}, {"dokuz", 9}, {"on", 10}, {"yirmi", 20}, {"otuz", 30},
    {"kirk", 40}, {"elli", 50}, {"altmis", 60}, {"yetmis", 70}, {"seksen", 80}, {"doksan", 90}, {"yuz", 100},
};
#define SAYI_N ((int)(sizeof(SAYI) / sizeof(SAYI[0])))

static int sayi_sozu(const char *w)
{
    for (int i = 0; i < SAYI_N; i++) if (!strcmp(w, SAYI[i].ad)) return SAYI[i].v;
    return !strcmp(w, "bi") ? 1 : 0;
}

static bool rakamla(const char *w) { return w[0] >= '0' && w[0] <= '9'; }
static bool sayi_mi(const char *w) { return rakamla(w) || sayi_sozu(w) || !strcmp(w, "bucuk") || !strcmp(w, "yarim") || !strcmp(w, "ceyrek") || !strcmp(w, "virgul"); }

/* "onbes" -> "on bes", "ikibucuk" -> "iki bucuk"; bütünü sayı sözlerinden oluşmuyorsa false */
static bool bitisik_sayi(const char *w, char *b, size_t n)
{
    int adet = 0;
    b[0] = '\0';
    while (*w) {
        const char *en = NULL;
        for (int i = 0; i < SAYI_N; i++) if (bas(w, SAYI[i].ad) && (!en || strlen(SAYI[i].ad) > strlen(en))) en = SAYI[i].ad;
        if (!en && bas(w, "bucuk")) en = "bucuk";
        if (!en) return false;
        ekle(b, n, en);
        w += strlen(en);
        adet++;
    }
    return adet > 1;
}

/* w[i..j) sayı sözlerinin değeri x100 ("iki yuz elli" 25000, "1.5" 150, "uc bucuk" 350, "uc ceyrek" 75) */
static int deger100(char *const w[], int i, int j)
{
    if (i + 1 < j && sayi_sozu(w[i]) == 1 && strcmp(w[i + 1], "bucuk") && strcmp(w[i + 1], "virgul")) i++;   /* "bir 10 derece", "bi yarım metre" */
    int v = 0, tam = i;
    for (; i < j; i++) {
        int s = sayi_sozu(w[i]);
        if (rakamla(w[i])) v += (int)(atof(w[i]) * 100 + 0.5);
        else if (s == 100) v = (v ? v : 100) * 100;
        else if (s) v += s * 100;
        else if (!strcmp(w[i], "bucuk")) v += 50;
        else if (!strcmp(w[i], "yarim")) v += 50;
        else if (!strcmp(w[i], "ceyrek")) v = v ? v / 4 : 25;
        else if (!strcmp(w[i], "virgul") && i > tam && i + 1 < j) { int k = sayi_sozu(w[i + 1]); v += k < 10 ? k * 10 : k; i++; }
    }
    return v;
}

/* Birimler: hangi sözün ne ölçtüğü */
enum { B_YOK, B_METRE, B_SANTIM, B_SANIYE, B_DAKIKA, B_DERECE, B_TUR };
static int birim(const char *w)
{
    if (bas(w, "metre") || !strcmp(w, "m") || !strcmp(w, "mt")) return B_METRE;
    if (bas(w, "santim") || !strcmp(w, "cm")) return B_SANTIM;
    if (bas(w, "saniye") || !strcmp(w, "sn")) return B_SANIYE;
    if (bas(w, "dakika") || !strcmp(w, "dk")) return B_DAKIKA;
    if (bas(w, "derece")) return B_DERECE;
    return !strcmp(w, "tur") || !strcmp(w, "turu") ? B_TUR : B_YOK;
}

/* w, bir harf yanlış yazılmış sayı sözü olabilir mi ("drt", "ikki", "yz") */
static bool sayiya_benzer(const char *w)
{
    int n = (int)strlen(w);
    if (n < 2) return false;
    for (int k = 0; k < SAYI_N; k++) {
        const char *a = SAYI[k].ad;
        int m = (int)strlen(a), i = 0, x = n - 1, y = m - 1;
        if (m < 2 || n - m > 1 || m - n > 1) continue;
        while (i < n && i < m && w[i] == a[i]) i++;
        while (x >= i && y >= i && w[x] == a[y]) { x--; y--; }
        if (x - i < 1 && y - i < 1) return true;                            /* ortada en çok birer harf fark */
        if (x - i == 1 && y - i == 1 && w[i] == a[i + 1] && w[i + 1] == a[i]) return true;   /* yer değiştirmiş iki harf */
    }
    return false;
}

/* Modelin yazabileceği sayılar */
#define IZIN_N 24
static char izin[IZIN_N][8];
static int izin_n;
static bool izin_acik;

static void izin_ekle(int v100)
{
    char s[40];
    if (v100 <= 0 || v100 >= 100000 || izin_n >= IZIN_N) return;
    if (v100 % 100 == 0) snprintf(s, sizeof(s), "%d", v100 / 100);
    else if (v100 % 10 == 0) snprintf(s, sizeof(s), "%d.%d", v100 / 100, v100 / 10 % 10);
    else snprintf(s, sizeof(s), "%d.%02d", v100 / 100, v100 % 100);
    snprintf(izin[izin_n++], sizeof(izin[0]), "%.7s", s);                   /* en uzunu "999.99" */
}

static void izinleri_kur(char *const w[], int n)
{
    izin_n = 0;
    izin_acik = anla_ayar.sayi != 0;
    izin_ekle(3000); izin_ekle(9000); izin_ekle(18000); izin_ekle(36000);   /* "biraz", "dik açı", "arkanı", "etrafında" */
    int onceki_birim = B_YOK, onceki_v = 0;
    for (int i = 0; i < n; i++) {
        if (sayi_mi(w[i])) {
            int j = i;
            while (j < n && sayi_mi(w[j])) j++;
            int v = deger100(w, i, j), b = j < n ? birim(w[j]) : B_YOK;
            bool belirsiz = b == B_YOK;                                     /* birimi okunamadı ("metee"): her birim olabilir */
            if (!strcmp(w[i], "bucuk") || (i && sayiya_benzer(w[i - 1])) || (belirsiz && j < n && sayiya_benzer(w[j]))) izin_acik = false;
            izin_ekle(v);
            if ((belirsiz || b == B_METRE) && v < 100) izin_ekle(v * 100);  /* yarım metre: 50 cm */
            if ((belirsiz || b == B_DAKIKA) && v < 100) izin_ekle(v * 60);  /* yarım dakika: 30 sn */
            if (belirsiz || b == B_TUR) izin_ekle(v * 360);
            if (b == B_SANTIM && onceki_birim == B_METRE) izin_ekle(onceki_v + v / 100);
            if (b == B_SANIYE && onceki_birim == B_DAKIKA) izin_ekle(onceki_v + v / 60);
            onceki_birim = b;
            onceki_v = v;
            i = b == B_YOK ? j - 1 : j;
        } else {
            int b = birim(w[i]);
            if (b != B_YOK && b != B_TUR) izin_acik = false;                /* sayısı okunamayan ölçü: yazım hatası olabilir, karışma */
            onceki_birim = B_YOK;
        }
    }
}

/* kalip_onek + "yalnız cümledeki sayılar" */
static int onek_sayili(const char *s)
{
    int r = kalip_onek(s);
    if (!r || !izin_acik) return r;
    for (const char *p = s; *p;) {
        if (!rakamla(p)) { p++; continue; }
        const char *q = p;
        while (rakamla(q) || *q == '.') q++;
        size_t u = (size_t)(q - p);
        bool tam = false, basi = false;
        for (int i = 0; i < izin_n; i++)
            if (!strncmp(izin[i], p, u)) { basi = true; if (!izin[i][u]) tam = true; }
        if (*q ? !tam : !basi) return 0;
        if (!*q && !tam && r == 2) r = 1;                                   /* "sag 9" daha bitemez, "sag 90" olacak */
        p = q;
    }
    return r;
}

/* ---------------------------------------------------------------- modelin bilmediği söyleyişler */
static bool baglac(char *const w[], int n, int i)
{
    static const char *const L[] = {"sonra", "ardindan", "ve", "ondan", "oradan", "pesinden", "arkasindan", "sonrasinda", "hemen", "en", "son", NULL};
    return i >= n || esit(w[i], L) || (!strcmp(w[i], "daha") && i + 1 < n && !strcmp(w[i + 1], "sonra"));
}

/* fiil hangi ölçüyü alır: 1 yol ya da süre, 2 açı, 3 süre (gezme), 0 fiil değil */
static int fiil(const char *w)
{
    static const char *const G[] = {"git", "gidin", "gidelim", "ilerle", "ilerleyin", "yuru", "yuruyun", "gel", "cekil", "kac", "sur", NULL};
    static const char *const D[] = {"don", "donun", "donelim", "kir", "cevir", NULL};
    static const char *const Z[] = {"gez", "gezin", "dolas", "dolan", "takil", NULL};
    return esit(w, G) ? 1 : esit(w, D) ? 2 : esit(w, Z) ? 3 : 0;
}

static bool uyar(int f, int br)
{
    return (f == 1 && (br == B_METRE || br == B_SANTIM || br == B_SANIYE)) || (f == 2 && (br == B_DERECE || br == B_TUR)) || (f == 3 && (br == B_SANIYE || br == B_DAKIKA));
}

/* i'den sonraki ilk fiil bu ölçüyü alamıyorsa ölçü öndeki fiilindir: "git bir metre dön sağa" */
static bool sonraki_almaz(char *const w[], int n, int i, int br)
{
    for (int k = i; k < n && k < i + 5; k++) { int f = fiil(w[k]); if (f) return !uyar(f, br); }
    return false;
}

void cumle_duzelt(char *s, size_t n)
{
    static char a[UZUN], b[UZUN];
    char *w[SOZ_N], ay[48];
    snprintf(a, sizeof(a), "%s", s);
    int m = sozler(a, w);
    b[0] = '\0';
    /* 1. söz söz: bitişik sayı, saat yönü, anlam taşımayan "toplam" */
    for (int i = 0; i < m; i++) {
        if (!strcmp(w[i], "toplam") || !strcmp(w[i], "toplamda")) continue;
        if (!sayi_mi(w[i]) && bitisik_sayi(w[i], ay, sizeof(ay))) { ekle(b, sizeof(b), ay); continue; }
        if (bas(w[i], "saat") && i + 1 < m && bas(w[i + 1], "yon")) {
            bool ters = i + 2 < m && (bas(w[i + 2], "ters") || bas(w[i + 2], "aks"));
            const char *y = ters ? "sola" : "saga";
            i += ters ? 2 : 1;
            if (ters && i + 1 < m && (bas(w[i + 1], "yon") || bas(w[i + 1], "istikamet"))) i++;
            if (i + 1 < m && !strcmp(w[i + 1], "dogru")) i++;
            size_t u = strlen(b);
            if (!(u >= 4 && !strcmp(b + u - 4, y)) && !(i + 1 < m && !strcmp(w[i + 1], y))) ekle(b, sizeof(b), y);
            continue;
        }
        ekle(b, sizeof(b), w[i]);
    }
    if (!strcmp(b, "geri") || !strcmp(b, "ileri")) ekle(b, sizeof(b), "git");
    /* 2. ölçü fiilden sonra söylenmişse öne al: "ileri git 2 metre sonra" -> "ileri 2 metre git sonra" */
    snprintf(a, sizeof(a), "%s", b);
    m = sozler(a, w);
    b[0] = '\0';
    bool olculu = false;
    for (int i = 0; i < m; i++) {
        if (baglac(w, m, i)) olculu = false;
        if (birim(w[i])) olculu = true;
        int f = fiil(w[i]), j = i + 1;
        if (f && !olculu) {
            while (j < m && sayi_mi(w[j])) j++;
            int br = j < m && j > i + 1 ? birim(w[j]) : B_YOK;
            if (uyar(f, br)) {
                int k = j + 1;
                if (k < m && (!strcmp(w[k], "boyunca") || !strcmp(w[k], "kadar") || (!strcmp(w[k], "daha") && !baglac(w, m, k)))) k++;
                if (baglac(w, m, k) || sonraki_almaz(w, m, k, br)) {
                    for (int q = i + 1; q < k; q++) ekle(b, sizeof(b), w[q]);
                    ekle(b, sizeof(b), w[i]);
                    i = k - 1;
                    continue;
                }
            }
        }
        if (f) olculu = false;
        ekle(b, sizeof(b), w[i]);
    }
    snprintf(s, n, "%s", b);
}

/* ---------------------------------------------------------------- bölme */
/* "gittikten" -> "git", "ilerleyip" -> "ilerle": cümle ortasındaki fiili emre çevirir. tur: 1 -dikten, 2 -ip; değilse 0 */
static int emre_cevir(const char *w, char *b, size_t n)
{
    int u = (int)strlen(w), k;
    if (u > 7 && (!strcmp(w + u - 4, "kten") || !strcmp(w + u - 4, "ktan")) && (w[u - 6] == 'd' || w[u - 6] == 't')) {
        snprintf(b, n, "%.*s", u - 6, w);
        return 1;
    }
    if (u > 4 && w[u - 1] == 'p' && (w[u - 2] == 'i' || w[u - 2] == 'u')) {
        k = u - 2;
        if (w[k - 1] == 'y' && strchr("aeiou", w[k - 2])) k--;                   /* ilerleyip, yuruyup */
        snprintf(b, n, "%.*s", k, w);
        if (!strcmp(b, "gid")) strcpy(b, "git");
        return 2;
    }
    return 0;
}

/* i'de başlayan ayırıcı kaç söz sürüyor (0: ayırıcı değil). "gittikten sonra", "daha önce" ayırıcı değildir. */
static int ayirici(char *const w[], int n, int i)
{
    static const char *const TEK[] = {"ardindan", "pesinden", "arkasindan", "sonrasinda", "oradan", "sonunda", NULL};
    const char *a = w[i], *b = i + 1 < n ? w[i + 1] : "", *c = i + 2 < n ? w[i + 2] : "";
    size_t u = i ? strlen(w[i - 1]) : 0;
    bool dikten = u > 5 && (!strcmp(w[i - 1] + u - 3, "ten") || !strcmp(w[i - 1] + u - 3, "tan"));
    if (i && !strcmp(w[i - 1], "sonra")) return 0;                         /* "gittikten sonra en sonunda dur": parça sonda yarım kalmasın */
    if (!strcmp(a, "sonra")) return dikten ? 0 : 1;
    if (!strcmp(a, "ve")) return !strcmp(b, "sonra") || esit(b, TEK) ? 2 : !strcmp(b, "en") && bas(c, "son") ? 3 : 1;
    if (!strcmp(a, "hemen") && esit(b, TEK)) return 2;
    if ((!strcmp(a, "ondan") || !strcmp(a, "daha") || !strcmp(a, "bundan")) && !strcmp(b, "sonra") && !dikten) return 2;
    if (!strcmp(a, "en") && (!strcmp(b, "son") || !strcmp(b, "sonunda") || !strcmp(b, "sonda"))) return 2;
    if (!strcmp(a, "son") && !strcmp(b, "olarak")) return 2;
    return esit(a, TEK) ? 1 : 0;
}

/* yalin: parça tek başına sorulurken "önce", "ilk olarak" gibi sıra sözleri atılır; yoksa model arkasından bir adım daha bekliyor. */
static anla_t sor(Transformer *t, Tokenizer *tok, char *const w[], int n, bool yalin, char *c, size_t cn)
{
    static char istem[UZUN + 8];
    istem[0] = '\0';
    for (int i = 0; i < n; i++) {
        if (yalin) {
            size_t u = i ? strlen(w[i - 1]) : 0;
            bool meden = u > 4 && (!strcmp(w[i - 1] + u - 3, "den") || !strcmp(w[i - 1] + u - 3, "dan"));   /* "dönmeden önce" kalır */
            if ((!strcmp(w[i], "once") || !strcmp(w[i], "evvela")) && !meden) { if (i + 1 < n && !strcmp(w[i + 1], "bir") && i + 2 < n && !birim(w[i + 2]) && !sayi_mi(w[i + 2])) i++; continue; }
            if (!strcmp(w[i], "ilk") && i + 1 < n && (!strcmp(w[i + 1], "once") || !strcmp(w[i + 1], "olarak"))) { i++; continue; }
        }
        ekle(istem, sizeof(istem) - 4, w[i]);
    }
    if (!istem[0]) { c[0] = '\0'; return (anla_t){0, 0, 0}; }
    ekle(istem, sizeof(istem), "=>");
    izinleri_kur(w, n);
    UretimSonucu u = uret_kisitli(t, tok, istem, PARCA_EN_COK, onek_sayili, c, cn);
    return (anla_t){1, u.istem_token + u.uretilen, u.sure_us};
}

static int adim_say(const char *c) { int n = *c != '\0'; for (; *c; c++) n += *c == ';'; return n; }

anla_t anla(Transformer *t, Tokenizer *tok, const char *cumle, char *komut, size_t n)
{
    static char s[UZUN], a[UZUN];
    char *w[SOZ_N], c[128], butun[128] = "";
    anla_t top = {0, 0, 0};
    komut[0] = '\0';
    cumle_sade(cumle, s, sizeof(s));
    if (anla_ayar.duzelt) cumle_duzelt(s, sizeof(s));
    memcpy(a, s, sizeof(a));
    static char emir[SOZ_N][24];
    char *w2[SOZ_N];
    int m = sozler(a, w), ilk = 0, kes[SOZ_N][2], k = 0;
    memcpy(w2, w, sizeof(w2));                                              /* parçalarda kullanılan sözler (fiiller emir kipinde) */
    /* parçalar: [ilk, i) */
    bool bol = anla_ayar.bol && m >= anla_ayar.bol;
    for (int i = 0; i < m && bol; i++) {
        int ay = ayirici(w, m, i), f = ay || i + 1 >= m || i == ilk ? 0 : emre_cevir(w[i], emir[i], sizeof(emir[i]));
        if (f == 1 && strcmp(w[i + 1], "sonra")) f = 0;
        if (f) {                                                            /* "... gittikten sonra | ...", "... dönüp | ..." */
            w2[i] = emir[i];
            kes[k][0] = ilk; kes[k++][1] = i + 1;
            ilk = i + (f == 1 ? 2 : 1);
            while (ilk < m && ayirici(w + ilk, m - ilk, 0)) ilk += ayirici(w + ilk, m - ilk, 0);
            i = ilk - 1;
            continue;
        }
        if (!ay) continue;
        bool ince = false;                                                  /* "ilerle ve duvara yaklaşınca dur": "ve"den sonrası öncekine bağlı */
        for (int q = i + ay; q < m && !ayirici(w, m, q); q++) { size_t u = strlen(w[q]); ince |= u > 5 && (!strcmp(w[q] + u - 3, "nce") || !strcmp(w[q] + u - 3, "nca")); }
        if (ince && !strcmp(w[i], "ve")) continue;
        if (i > ilk) { kes[k][0] = ilk; kes[k++][1] = i; }
        ilk = i + ay;
        i = ilk - 1;
    }
    if (ilk < m) { kes[k][0] = ilk; kes[k++][1] = m; }
    if (k <= 1 || anla_ayar.bol_adim) {                                     /* önce bütünü */
        anla_t u = sor(t, tok, w, m, false, butun, sizeof(butun));
        top = u;
        if (k <= 1 || adim_say(butun) < anla_ayar.bol_adim || !strcmp(butun, "yapamam")) { snprintf(komut, n, "%s", butun); return top; }
    }
    for (int q = 0; q < k; q++) {
        anla_t u = sor(t, tok, w2 + kes[q][0], kes[q][1] - kes[q][0], true, c, sizeof(c));
        top.parca++; top.token += u.token; top.us += u.us;
        if (!strcmp(c, "yapamam")) { snprintf(komut, n, "%s", butun[0] ? butun : c); return top; }
        for (char *p = strtok(c, ";"); p; p = strtok(NULL, ";")) {          /* en çok 4 adım */
            while (*p == ' ') p++;
            if (adim_say(komut) >= ADIM_EN_COK) break;
            size_t y = strlen(komut);
            snprintf(komut + y, n - y, "%s%s", y ? "; " : "", p);
        }
    }
    if (adim_say(butun) > adim_say(komut)) snprintf(komut, n, "%s", butun);
    return top;
}
