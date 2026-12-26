/* Hareket kararları. Ne yaptığı ve kuralları hareket.h'de. */
#include "hareket.h"
#include <math.h>
#include <stdarg.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#define FREN_SN 0.20f          /* bir hareket bitince frende beklenen süre */
#define KALKIS_GUC 60.0f       /* durgun sürtünmeyi yenmek için ilk itiş */
#define IC_TEKER_EN_AZ 36.0f   /* düz giderken yavaşlatılan teker bunun altına inmez */
#define PIL_KAPALI_V 3.0f      /* altı: AA anahtarı kapalı */
#define PIL_ZAYIF_V 4.4f       /* 4 x AA, pil başına 1,1 V */
#define GERI_CM 30.0f          /* ölçüsüz "geri" */
#define SINIRSIZ_MS 20000      /* ölçüsüz "ileri" en çok bu kadar sürer */
#define KALKIS_SN 0.35f        /* kalkışın kendi sarsıntısı çarpma sayılmaz */
#define KACIS_MM 160           /* sıkışınca yavaşça öne çekilirken engele bırakılan yer */
#define OLCU_GUC 58.0f         /* cm_sn bu güçte ölçülür; öbür güçlerin hızı buna göre tahmin edilir */
#define KIRIK_SN 1.0f          /* direksiyon bu kadar süre sonuna kadar kırık kalıyorsa araba dönemiyordur */
#define GOZ_BEKLE_SN 5.0f      /* gezerken susan gözün geri gelmesi için durup beklenen süre */
#define YANA_DONUS 40.0f       /* çarpınca bundan hızlı (derece/sn) dönüyorsa değen yan bellidir */

enum { AD_YOK, AD_HAREKET, AD_FREN, AD_KURTAR };   /* program adımının evresi */

/* ---------------------------------------------------------------- küçük yardımcılar */
static float kis(float v, float a, float b) { return v < a ? a : v > b ? b : v; }
static float sn(int64_t a, int64_t b) { return (float)(a - b) / 1e6f; }
static int yuvarla(float v) { return (int)(v < 0 ? v - 0.5f : v + 0.5f); }

/* -180..180 arasına alır */
static float sar(float a)
{
    while (a > 180) a -= 360;
    while (a < -180) a += 360;
    return a;
}

static uint32_t rasgele(hareket_t *h)
{
    uint32_t x = h->rnd ? h->rnd : 2463534242u;
    x ^= x << 13; x ^= x >> 17; x ^= x << 5;
    return h->rnd = x;
}

static void olay(hareket_t *h, int64_t us, int kod, int a, int b, const char *bicim, ...)
{
    olay_t *o = &h->olay[h->olay_son];
    h->olay_son = (h->olay_son + 1) % OLAY_N;
    if (h->olay_son == h->olay_bas) h->olay_bas = (h->olay_bas + 1) % OLAY_N;   /* en eskisi düşer */
    o->us = us; o->kod = kod; o->a = a; o->b = b;
    va_list v;
    va_start(v, bicim);
    vsnprintf(o->metin, sizeof(o->metin), bicim, v);
    va_end(v);
}

int hareket_olay_al(hareket_t *h, olay_t *o)
{
    if (h->olay_bas == h->olay_son) return 0;
    *o = h->olay[h->olay_bas];
    h->olay_bas = (h->olay_bas + 1) % OLAY_N;
    return 1;
}

/* ---------------------------------------------------------------- gözler */
int hareket_on_mm(const duyu_t *d)
{
    int m = d->sol_mm;
    if (d->sag_mm >= 0 && (m < 0 || d->sag_mm < m)) m = d->sag_mm;
    return m;
}

int hareket_esik(const hareket_t *h, float guc) { return (int)(h->ayar.esik_taban + h->ayar.esik_hiz * fabsf(guc)); }

/* 0: takılı bütün gözler ölçüyor, -1: hiç göz yok, -2: takılı bir göz sustu */
static int goz_durumu(const duyu_t *d)
{
    if (!d->sol_takili && !d->sag_takili) return -1;
    if ((d->sol_takili && d->sol_mm < 0) || (d->sag_takili && d->sag_mm < 0)) return -2;
    return 0;
}

static const char *goz_neden(const duyu_t *d)
{
    if (goz_durumu(d) == -1) return "mesafe sensörü yok";
    return d->sol_takili && d->sol_mm < 0 ? "sol göz sustu" : "sağ göz sustu";
}

static int on_acik(const hareket_t *h, const duyu_t *d)
{
    int m = hareket_on_mm(d);
    return m >= 0 && m > hareket_esik(h, h->ayar.hiz[h->hiz_sec]) + 200;
}

static const char *anahtar_ad(const duyu_t *d)
{
    if (d->on_sol && d->on_sag) return "iki ön";
    return d->on_sol ? "sol ön" : d->on_sag ? "sağ ön" : "arka";
}

/* Önden çarpınca hangi yan: 1 sol, -1 sağ, 0 bilinmiyor. Anahtar yoksa dönüşten anlaşılır: sol köşesi değen araba sola savrulur. */
static int carpma_yani(const duyu_t *d)
{
    if (d->on_sol || d->on_sag) return d->on_sol - d->on_sag;
    if (!d->aci_var || fabsf(d->aci_hizi) < YANA_DONUS) return 0;
    return d->aci_hizi > 0 ? 1 : -1;
}

static const char *carpma_ad(const hareket_t *h, const duyu_t *d)
{
    if (d->on_sol || d->on_sag || d->arka) return anahtar_ad(d);
    if (h->p.tur == PR_DON) return "yan";
    if (h->p.yon < 0) return "arka";
    int y = carpma_yani(d);
    return y > 0 ? "sol ön" : y < 0 ? "sağ ön" : "ön";
}

/* ---------------------------------------------------------------- temel hareketler */
static void prim_kur(hareket_t *h, const duyu_t *d, int tur)
{
    prim_t *p = &h->p;
    memset(p, 0, sizeof(*p));
    p->tur = tur;
    p->bas_us = p->evre_us = p->hareket_us = p->hiz_us = d->us;
    p->bas_aci = d->aci;
    p->bas_yol = p->hareket_yol = p->hiz_yol = d->yol_cm;
    p->basili0 = d->anahtar_var && (d->on_sol || d->on_sag || d->arka);
}

static void prim_duz(hareket_t *h, const duyu_t *d, int yon, float cm, int ms, int en_cok_ms, float hiz)
{
    prim_kur(h, d, PR_DUZ);
    h->p.yon = yon;
    h->p.hedef_cm = cm;
    h->p.hedef_ms = ms;
    h->p.en_cok_ms = en_cok_ms;
    h->p.hiz = hiz;
}

/* derece: sola artı. acik_bitir: en_az derece döndükten sonra önü açılınca biter. */
static void prim_don(hareket_t *h, const duyu_t *d, float derece, int acik_bitir, float en_az)
{
    prim_kur(h, d, PR_DON);
    h->p.hedef = derece;
    h->p.acik_bitir = acik_bitir;
    h->p.en_az = en_az;
}

/* Haritadaki yeri: düz giderken alınan yol o anki yöne eklenir. */
static void yer_ekle(hareket_t *h, const duyu_t *d, float cm)
{
    float a = d->aci * 0.01745329f;
    h->x += cm * cosf(a);
    h->y += cm * sinf(a);
}

static void prim_fren(hareket_t *h, const duyu_t *d)
{
    if (h->p.tur == PR_DUZ) yer_ekle(h, d, h->p.yon * h->p.v_cm * h->ayar.ongoru_yol);     /* frenden sonraki kayma */
    prim_kur(h, d, PR_FREN);
}

static float alinan_yol(const hareket_t *h, const duyu_t *d)
{
    return d->yol_var ? d->yol_cm - h->p.bas_yol : h->p.tahmin_cm;
}

static int duz_adim(hareket_t *h, const duyu_t *d, motor_cikti_t *m, float dt)
{
    prim_t *p = &h->p;
    const ayar_t *a = &h->ayar;
    float t = sn(d->us, p->bas_us), guc = p->hiz;

    /* 1. refleks */
    if (p->yon > 0) {
        if (d->anahtar_var && (d->on_sol || d->on_sag)) return S_CARPTI;
        if (goz_durumu(d)) return S_SENSOR;
        if (hareket_on_mm(d) < (p->esik ? p->esik : hareket_esik(h, guc))) return S_ENGEL;
    } else if (d->anahtar_var && d->arka) return S_CARPTI;
    if (d->carpti && t > KALKIS_SN) return S_CARPTI;

    /* 2. yol ve hız */
    if (d->yol_var && d->us - p->hiz_us >= 100000) {
        p->v_cm = (d->yol_cm - p->hiz_yol) / sn(d->us, p->hiz_us);
        p->hiz_yol = d->yol_cm;
        p->hiz_us = d->us;
    } else if (!d->yol_var) p->v_cm = t > 0.12f ? a->cm_sn * kis((p->guc - 25) / (OLCU_GUC - 25), 0, 4) : 0;
    p->tahmin_cm += p->v_cm * dt;
    yer_ekle(h, d, p->yon * p->v_cm * dt);
    if (p->hedef_cm > 0) {
        float kalan = p->hedef_cm - alinan_yol(h, d);
        if (kalan <= p->v_cm * a->ongoru_yol) return S_TAMAM;
        if (kalan < 25 && guc > a->hiz[HIZ_YAVAS]) guc = a->hiz[HIZ_YAVAS];
    }
    if (p->hedef_ms > 0 && t * 1000 >= p->hedef_ms) return S_TAMAM;
    if (p->en_cok_ms > 0 && t * 1000 >= p->en_cok_ms) return S_TAMAM;

    /* 3. sıkışma: teker dönmüyor ya da akım yüksek kalıyor */
    if (d->yol_var) {
        if (d->yol_cm - p->hareket_yol > 0.3f) { p->hareket_yol = d->yol_cm; p->hareket_us = d->us; }
        else if (t > 0.5f && d->us - p->hareket_us > 600000) return S_SIKISTI;
    }
    /* Patinaj: teker döndüğü hâlde iki gözün gördüğü şey hiç yaklaşmıyor (altına girilen mobilya, halıya takılma).
       Sayaç yoksa yol süreden tahmin edilir: daha geç karar verir ve boşa dönülen yolu alınmış saymaz. */
    if (p->yon > 0 && d->sol_mm >= 0 && d->sag_mm >= 0) {
        float yol = d->yol_var ? d->yol_cm : p->tahmin_cm;
        int gorur = d->sol_mm < UZAK_MM && d->sag_mm < UZAK_MM;
        if (!gorur || abs(d->sol_mm - p->pat_sol) > 40 || abs(d->sag_mm - p->pat_sag) > 40) {
            p->pat_sol = d->sol_mm; p->pat_sag = d->sag_mm; p->pat_yol = yol;
        } else if (yol - p->pat_yol > (d->yol_var ? 25 : 40)) {
            yer_ekle(h, d, p->pat_yol - yol);
            if (!d->yol_var) p->tahmin_cm = p->pat_yol;
            return S_SIKISTI;
        }
    }
    if (d->akim_var && a->sikisma_ma > 0 && t > 0.4f && d->akim_ma > a->sikisma_ma) p->duran += dt;
    else p->duran = 0;
    if (p->duran > 0.4f) return S_SIKISTI;

    /* 4. kalkış, sonra yönü koruyarak gidiş */
    if (guc < KALKIS_GUC) { if (t < 0.08f) guc = KALKIS_GUC; }
    else if (t < 0.25f) guc = KALKIS_GUC + (guc - KALKIS_GUC) * t / 0.25f;
    float k = 0;
    if (d->aci_var) {
        float e = kis(h->yon_hedef - d->aci, -30, 30);
        p->itg = kis(p->itg + e * dt, -15, 15);
        k = kis(a->kp * e + a->ki * p->itg, -20, 20);
        /* Bir yanı bir şeye dayalı: direksiyon sonuna kadar kırık ama açı düzelmiyor (26 Aralık, yerde 7 saniye itti). */
        p->kirik = fabsf(k) > 19.5f ? p->kirik + dt : 0;
        if (p->kirik > KIRIK_SN) return S_SIKISTI;
    }
    float sol = p->yon * guc - k, sag = p->yon * guc + k;      /* k > 0: sola düzelt */
    float az = p->yon * sol < p->yon * sag ? p->yon * sol : p->yon * sag;
    float kay = az < IC_TEKER_EN_AZ ? IC_TEKER_EN_AZ - az : 0;
    float cok = (p->yon * sol > p->yon * sag ? p->yon * sol : p->yon * sag) + kay;
    if (cok > 100) kay -= cok - 100;
    m->sol = yuvarla(sol + p->yon * kay);
    m->sag = yuvarla(sag + p->yon * kay);
    p->guc = guc;
    return S_SURUYOR;
}

static int don_adim(hareket_t *h, const duyu_t *d, motor_cikti_t *m, float dt)
{
    prim_t *p = &h->p;
    const ayar_t *a = &h->ayar;
    float t = sn(d->us, p->bas_us), s = p->hedef >= 0 ? 1.0f : -1.0f, g;

    int basili = d->anahtar_var && (d->on_sol || d->on_sag || d->arka);
    if (basili && !p->basili0) return S_CARPTI;
    if (!basili) p->basili0 = 0;
    if (d->carpti && p->evre == 0 && t > KALKIS_SN) return S_CARPTI;

    if (!d->aci_var) {                                          /* açı sensörü yok: süreyle */
        float olan = t * a->derece_sn;
        p->tahmin_cm = olan;                                    /* burada derece */
        if (olan >= fabsf(p->hedef)) return S_TAMAM;
        if (p->acik_bitir && olan >= p->en_az && on_acik(h, d)) return S_TAMAM;
        m->sol = yuvarla(-s * a->don_hiz);
        m->sag = yuvarla(s * a->don_hiz);
        return S_SURUYOR;
    }

    float donulen = d->aci - p->bas_aci, kalan = p->hedef - donulen, te = sn(d->us, p->evre_us);
    switch (p->evre) {
        case 0:                                                  /* dönüyor */
            if (p->acik_bitir && fabsf(donulen) >= p->en_az && on_acik(h, d)) p->bitti = 1;
            if (p->bitti || kalan * s <= fabsf(d->aci_hizi) * a->ongoru_aci) {
                p->evre = 1;
                p->evre_us = d->us;
                m->fren = 1;
                return S_SURUYOR;
            }
            g = kalan * s > 45 ? a->don_hiz : a->don_yavas;
            if (t < 0.08f && g < KALKIS_GUC) g = KALKIS_GUC;
            m->sol = yuvarla(-s * g);
            m->sag = yuvarla(s * g);
            p->duran = t > 0.35f && fabsf(d->aci_hizi) < 12 ? p->duran + dt : 0;
            if (p->duran > 0.4f || t > fabsf(p->hedef) / 40 + 2) return S_SIKISTI;
            return S_SURUYOR;
        case 1:                                                  /* frende otursun, sonra kalan hataya bak */
            m->fren = 1;
            if (te > 0.15f && (fabsf(d->aci_hizi) < 6 || te > 0.5f)) {
                if (p->bitti || fabsf(kalan) <= 2.5f || p->deneme >= 3) return S_TAMAM;
                p->deneme++;
                p->yon = kalan >= 0 ? 1 : -1;
                p->evre = 2;
                p->evre_us = d->us;
            }
            return S_SURUYOR;
        default:                                                 /* küçük düzeltme */
            if (kalan * p->yon <= fabsf(d->aci_hizi) * a->ongoru_aci + 0.5f || te > 0.5f) {
                p->evre = 1;
                p->evre_us = d->us;
                m->fren = 1;
                return S_SURUYOR;
            }
            m->sol = yuvarla(-p->yon * a->don_yavas);
            m->sag = yuvarla(p->yon * a->don_yavas);
            return S_SURUYOR;
    }
}

static int prim_adim(hareket_t *h, const duyu_t *d, motor_cikti_t *m, float dt)
{
    switch (h->p.tur) {
        case PR_DUZ: return duz_adim(h, d, m, dt);
        case PR_DON: return don_adim(h, d, m, dt);
        case PR_FREN:
            m->fren = 1;
            return sn(d->us, h->p.bas_us) >= FREN_SN ? S_TAMAM : S_SURUYOR;
        default: return S_TAMAM;
    }
}

/* ---------------------------------------------------------------- başlatma ve durdurma */
void hareket_varsayilan(ayar_t *a)
{
    memset(a, 0, sizeof(*a));
    a->hiz[HIZ_YAVAS] = 45; a->hiz[HIZ_NORMAL] = 58; a->hiz[HIZ_HIZLI] = 80;
    a->don_hiz = 55; a->don_yavas = 45;
    a->kp = 1.2f; a->ki = 0.8f;
    a->esik_taban = 150; a->esik_hiz = 3;       /* 21 Aralık yer testinde %50'de 30 cm: zamanında */
    a->ongoru_aci = 0.05f; a->ongoru_yol = 0.10f;
    a->cm_sn = 30; a->derece_sn = 200;          /* tahmin; yerde ölçülecek */
    a->sikisma_ma = 0;                          /* yerde ölçülene kadar kapalı */
}

int hareket_boyut(void) { return (int)sizeof(hareket_t); }

void hareket_kur(hareket_t *h, const ayar_t *a)
{
    memset(h, 0, sizeof(*h));
    h->ayar = *a;
    h->hiz_sec = h->hiz_taban = HIZ_NORMAL;
    h->gz_don_yon = 1;
    h->rnd = 2463534242u;
}

int hareket_suruyor(const hareket_t *h) { return h->mod != MOD_BOS; }

static void durum_yaz(hareket_t *h, const char *s) { snprintf(h->durum, sizeof(h->durum), "%s", s); }

static void kapat(hareket_t *h, const duyu_t *d)
{
    h->mod = MOD_BOS;
    h->adim_acik = AD_YOK;
    h->gz = GZ_YOK;
    durum_yaz(h, "duruyor");
    prim_fren(h, d);
}

void hareket_dur(hareket_t *h, const duyu_t *d, const char *neden)
{
    if (h->mod == MOD_BOS) return;
    int programdi = h->mod == MOD_PROGRAM;
    kapat(h, d);
    if (programdi) {
        snprintf(h->neden, sizeof(h->neden), "%s", neden);
        olay(h, d->us, OL_DURDU, h->engel, h->carpma, "durdu: %s", neden);
    }
}

void hareket_elle(hareket_t *h, const duyu_t *d, int sol, int sag, int ms)
{
    if (h->mod == MOD_PROGRAM) hareket_dur(h, d, "elle sürüş");
    if (!sol && !sag) { hareket_dur(h, d, ""); return; }
    h->mod = MOD_ELLE;
    h->p.tur = PR_YOK;
    h->elle_sol = sol;
    h->elle_sag = sag;
    h->elle_bitis_us = d->us + (int64_t)ms * 1000;
    durum_yaz(h, "elle");
}

static int anlik_mi(const program_t *p)
{
    for (int i = 0; i < p->n; i++) if (p->a[i].is != IS_HIZ && p->a[i].is != IS_ISIK && p->a[i].is != IS_YAPAMAM) return 0;
    return p->n > 0;
}

/* Süren işi kesmeden: hız hemen değişir, ışık yanar. */
static void anlik_uygula(hareket_t *h, const program_t *p, const duyu_t *d)
{
    for (int i = 0; i < p->n; i++) {
        const adim_t *a = &p->a[i];
        program_t tek = {1, {*a}};
        char s[32];
        kalip_yaz(&tek, s, sizeof(s));
        olay(h, d->us, OL_ADIM, h->adim, a->is, "%s", s);
        if (a->is == IS_HIZ) {
            h->hiz_sec = a->deger;
            if (h->p.tur == PR_DUZ && h->gz != GZ_GERI && h->gz != GZ_KACIS) h->p.hiz = h->ayar.hiz[a->deger];
        } else if (a->is == IS_ISIK) olay(h, d->us, OL_ISIK, a->deger, 0, "%s", s);
        else olay(h, d->us, OL_YAPAMAM, 0, 0, "yapamam");
    }
}

const char *hareket_baslat(hareket_t *h, const program_t *p, const duyu_t *d)
{
    if (anlik_mi(p)) {
        for (int i = 0; i < p->n; i++) if (p->a[i].is == IS_HIZ) h->hiz_taban = p->a[i].deger;
        if (h->mod == MOD_PROGRAM) { anlik_uygula(h, p, d); return NULL; }
    }
    int ileri = 0, motor = 0;
    for (int i = 0; i < p->n; i++) {
        int is = p->a[i].is;
        if (is == IS_ILERI || is == IS_GEZ) ileri = 1;
        if (is <= IS_SOL || is == IS_GEZ) motor = 1;
    }
    if (motor && d->pil_v >= 0 && d->pil_v < PIL_KAPALI_V) return "AA anahtarı kapalı";
    if (motor && d->pil_v >= 0 && d->pil_v < PIL_ZAYIF_V) return "AA piller zayıf";
    if (motor && d->devrik) return "devrik duruyorum";
    if (ileri && goz_durumu(d)) return goz_neden(d);
    if (h->mod != MOD_BOS) kapat(h, d);
    h->prog = *p;
    h->adim = 0;
    h->adim_acik = AD_YOK;
    h->p.tur = PR_YOK;
    h->mod = MOD_PROGRAM;
    h->bas_us = d->us;
    h->yon_hedef = d->aci;
    h->engel = h->carpma = h->sikisma = 0;
    h->hiz_sec = h->hiz_taban;
    h->neden[0] = '\0';
    h->rnd ^= (uint32_t)d->us | 1u;
    kalip_yaz(p, h->prog_metin, sizeof(h->prog_metin));
    olay(h, d->us, OL_BASLADI, p->n, 0, "%s", h->prog_metin);
    return NULL;
}

void hareket_ozet(const hareket_t *h, const duyu_t *d, ozet_t *o)
{
    o->mod = h->mod; o->adim = h->adim; o->n = h->prog.n;
    o->carpma = h->carpma; o->engel = h->engel; o->sikisma = h->sikisma;
    o->esik = hareket_esik(h, h->ayar.hiz[h->hiz_sec]);
    o->hiz = h->mod == MOD_PROGRAM ? h->hiz_sec : h->hiz_taban;
    o->gez_kalan_sn = h->gz != GZ_YOK ? sn(h->gez_bitis_us, d->us) : -1;
    o->x = h->x; o->y = h->y;
    memcpy(o->durum, h->durum, sizeof(o->durum));
    memcpy(o->neden, h->neden, sizeof(o->neden));
    memcpy(o->prog, h->prog_metin, sizeof(o->prog));
}

/* ---------------------------------------------------------------- gezinme
 * Düz gider; engel görünce açık tarafa döner. Çarpınca ya da sıkışınca geri çekilir. Kısa sürede dört olay olursa
 * dar yerdedir: olduğu yerde bir tur dönüp etrafına bakar, en açık yöne gider (açı sensörü gerekir).
 * 3 m boyunca hiçbir şey olmazsa da yön değiştirir: teker patinaj yapıyorsa araba aslında yerinde duruyor olabilir. */
#define DUZ_EN_COK_CM 300.0f
#define DUZ_EN_COK_MS 10000
#define SERBEST_CM 120.0f
#define SIKINTI_EN_COK 12

static float gez_hizi(const hareket_t *h) { return h->ayar.hiz[h->hiz_sec]; }

static void gz_ileri(hareket_t *h, const duyu_t *d)
{
    h->gz = GZ_ILERI;
    h->yon_hedef = d->aci;
    prim_duz(h, d, 1, DUZ_EN_COK_CM, 0, DUZ_EN_COK_MS, gez_hizi(h));
    durum_yaz(h, "geziyor");
}

/* Kısa çekilme: yon -1 geri, +1 ileri (arkası kapalıyken). */
static void gz_cekil(hareket_t *h, const duyu_t *d, int yon, float cm)
{
    float hz = gez_hizi(h);
    h->gz = yon < 0 ? GZ_GERI : GZ_KACIS;
    h->yon_hedef = d->aci;
    if (yon > 0) hz = h->ayar.hiz[HIZ_YAVAS];
    prim_duz(h, d, yon, cm, 0, 2500, hz > h->ayar.hiz[HIZ_NORMAL] ? h->ayar.hiz[HIZ_NORMAL] : hz);
    if (yon > 0) h->p.esik = KACIS_MM;
    durum_yaz(h, yon < 0 ? "geri çekiliyor" : "öne çekiliyor");
}

static void gz_don(hareket_t *h, const duyu_t *d)
{
    if (h->gz_tara && d->aci_var) {                         /* etrafına bakma turu */
        h->gz = GZ_TARA;
        h->tara_bas = d->aci;
        for (int i = 0; i < TARA_N; i++) h->tara_mm[i] = -1;
        prim_don(h, d, h->gz_don_yon * 360.0f, 0, 0);
        durum_yaz(h, "etrafına bakıyor");
        return;
    }
    h->gz = GZ_DON;
    if (h->gz_tara) prim_don(h, d, h->gz_don_yon * 180.0f, 0, 0);
    else if (h->gz_tam) prim_don(h, d, h->istenen, 0, 0);
    else prim_don(h, d, h->gz_don_yon * 150.0f, 1, h->gz_don_en_az);
    h->gz_tara = 0;
    durum_yaz(h, h->p.hedef > 0 ? "sola dönüyor" : "sağa dönüyor");
}

static void gez_basla(hareket_t *h, const duyu_t *d, int sure_sn)
{
    h->gez_bas_us = d->us;
    h->gez_bitis_us = d->us + (int64_t)(sure_sn > 0 ? sure_sn : GEZ_SN_EN_COK) * 1000000;
    h->gez_yol0 = d->yol_cm;
    h->iz_n = h->gz_sikinti = h->gz_tam = h->gz_tara = 0;
    h->serbest_aci = d->aci;
    gz_ileri(h, d);
}

/* Olayın saatini yazar. Son 10 saniyede dördüncü olaysa 1. */
static int sik_oldu(hareket_t *h, const duyu_t *d)
{
    for (int i = 3; i > 0; i--) h->iz_us[i] = h->iz_us[i - 1];
    h->iz_us[0] = d->us;
    if (h->iz_n < 4) h->iz_n++;
    if (h->iz_n < 4 || sn(d->us, h->iz_us[3]) > 10) return 0;
    h->iz_n = 0;
    return 1;
}

/* Bakılan turda en açık yön: komşularıyla birlikte en uzak dilim. Dönen: gidilecek açı (araba açısı), bulamazsa 0 döner. */
static int tara_sec(const hareket_t *h, float *aci, int *mm)
{
    int en = -1, en_i = 0;
    for (int i = 0; i < TARA_N; i++) {
        int dar = 1500, genis = 0;
        for (int k = -3; k <= 3; k++) {
            int v = h->tara_mm[(i + k + TARA_N) % TARA_N];
            v = v < 0 ? 0 : v > 1500 ? 1500 : v;
            if (k >= -1 && k <= 1 && v < dar) dar = v;
            genis += v;
        }
        int puan = dar * 10 + genis;                          /* önce dar pencere, eşitse geniş çevre */
        if (puan > en) { en = puan; en_i = i; *mm = dar; }
    }
    *aci = h->tara_bas + (en_i + 0.5f) * (360.0f / TARA_N);
    return en > 0 && *mm > 0;
}

/* Gezerken bir şey oldu: geri çekilme, dönüş yönü ve en az açı burada seçilir. */
static void gz_karar(hareket_t *h, const duyu_t *d, int sonuc)
{
    int sol = d->sol_mm, sag = d->sag_mm, on = hareket_on_mm(d);
    float geri = 0;
    int yeni = !h->iz_n || sn(d->us, h->iz_us[0]) > 4;     /* az önce de dönmediyse yön değiştir */
    int acik = sol >= 0 && sag >= 0 && (sol > sag + 60 || sag > sol + 60) ? (sol > sag ? 1 : -1) : 0;
    int yon = acik ? acik : yeni ? -h->gz_don_yon : h->gz_don_yon;
    h->gz_don_en_az = 35.0f + (float)(rasgele(h) % 30);
    h->gz_tam = 0;
    if (alinan_yol(h, d) > 40) h->gz_sikinti /= 2;           /* düz gidebildiyse sıkışık değildir: dar odada erken pes etme */
    if (sonuc == S_TAMAM) geri = 8;                          /* uzun süre olaysız: yalnız yön değiştir */
    else if (sonuc == S_ENGEL) {
        h->engel++;
        if (on < 170) geri = 12;
        olay(h, d->us, OL_ENGEL, sol, sag, "engel %d cm: %s", on / 10, yon > 0 ? "sola" : "sağa");
    } else if (sonuc == S_CARPTI) {
        h->carpma++;
        geri = 14;
        int yan = carpma_yani(d);
        if (yan) { yon = -yan; h->gz_don_en_az += 20; }
        else h->gz_don_en_az = 90;
        olay(h, d->us, OL_CARPTI, d->on_sol, d->on_sag, "çarptı: %s, %s", carpma_ad(h, d), yon > 0 ? "sola" : "sağa");
    } else {
        h->sikisma++;
        geri = 16;
        h->gz_don_en_az = 80;
        olay(h, d->us, OL_SIKISTI, 0, 0, "sıkıştı: %s", yon > 0 ? "sola" : "sağa");
    }
    h->gz_don_yon = yon;
    if (sonuc != S_TAMAM && sik_oldu(h, d)) {
        h->gz_sikinti++;
        h->gz_tara = 1;
        geri = h->gz_sikinti > 1 ? 25.0f : 12.0f;
        olay(h, d->us, OL_ENGEL, sol, sag, d->aci_var ? "dar yer: etrafıma bakıyorum" : "dar yer: geri dönüyorum");
    }
    if (geri > 0) gz_cekil(h, d, -1, geri);
    else {
        h->gz = GZ_FREN;
        prim_fren(h, d);
        durum_yaz(h, "fren");
    }
}

/* Gezerken göz susarsa kör gidilmez: durur (duyular.c duran arabada gözleri yeniden kurar), geri gelince yoluna bakar. */
static int goz_bekle(hareket_t *h, const duyu_t *d, motor_cikti_t *m)
{
    if (h->gz != GZ_GOZ) {
        h->gz = GZ_GOZ;
        h->gz_tam = h->gz_tara = 0;
        prim_fren(h, d);
        durum_yaz(h, "gözünü açıyor");
        olay(h, d->us, OL_SONUC, d->sol_mm, d->sag_mm, "%s, bekliyorum", goz_neden(d));
    }
    float t = sn(d->us, h->p.bas_us);
    if (t < FREN_SN) { m->fren = 1; return 0; }
    if (goz_durumu(d) == 0) {
        olay(h, d->us, OL_SONUC, d->sol_mm, d->sag_mm, "gözler geri geldi");
        gz_ileri(h, d);
        return 0;
    }
    if (t < GOZ_BEKLE_SN) return 0;
    snprintf(h->neden, sizeof(h->neden), "%s", goz_neden(d));
    return 2;
}

/* 0: sürüyor, 1: süre doldu, 2: durdu (h->neden dolu) */
static int gez_adim(hareket_t *h, const duyu_t *d, motor_cikti_t *m, float dt)
{
    if (d->us >= h->gez_bitis_us) return 1;
    if (h->gz == GZ_GOZ || goz_durumu(d) == -2) return goz_bekle(h, d, m);
    int s = prim_adim(h, d, m, dt);
    if (h->gz == GZ_ILERI) {
        float y = alinan_yol(h, d);
        if (y > 40) h->serbest_aci = d->aci;
        if (y > SERBEST_CM) h->gz_sikinti = 0;
    }
    if (h->gz == GZ_TARA && hareket_on_mm(d) >= 0) {
        int i = (int)floorf(sar(d->aci - h->tara_bas) / (360.0f / TARA_N)), mm = hareket_on_mm(d);
        i = (i % TARA_N + TARA_N) % TARA_N;
        if (h->tara_mm[i] < 0 || mm < h->tara_mm[i]) h->tara_mm[i] = mm;
    }
    if (s == S_SURUYOR) return 0;
    const char *n = NULL;
    memset(m, 0, sizeof(*m));
    m->fren = 1;
    if (s == S_SENSOR) n = goz_neden(d);
    else switch (h->gz) {
        case GZ_ILERI:
            gz_karar(h, d, s);
            break;
        case GZ_FREN: case GZ_KACIS:
            gz_don(h, d);
            break;
        case GZ_CIKIS:
            h->gz_tara = 1;
            gz_cekil(h, d, -1, 50);
            break;
        case GZ_GERI:
            if (d->anahtar_var && (d->on_sol || d->on_sag) && s == S_TAMAM) {
                static char b[80];
                snprintf(b, sizeof(b), "%s anahtar bırakmıyor, kablosu kopuk olabilir", anahtar_ad(d));
                n = b;
                break;
            }
            gz_don(h, d);
            break;
        case GZ_TARA: {
            float hedef;
            int mm = 0;
            h->gz_tara = 0;
            if (tara_sec(h, &hedef, &mm) && mm > hareket_esik(h, gez_hizi(h))) {
                h->istenen = sar(hedef - d->aci);
                if (s != S_TAMAM && h->istenen * h->p.hedef > 0) h->istenen -= h->istenen > 0 ? 360.0f : -360.0f;   /* değdiği yönden değil, geldiği yönden dön */
                olay(h, d->us, OL_ENGEL, mm, 0, "en açık yön: %d cm", mm / 10);
                h->gz_tam = 1;
                gz_don(h, d);
                break;
            }
            if (++h->gz_sikinti >= SIKINTI_EN_COK) { n = "etrafım kapalı, çıkamadım"; break; }
            gz_cekil(h, d, -1, 15);
            break;
        }
        case GZ_DON:
            h->gz_tam = 0;
            if (s == S_TAMAM && hareket_on_mm(d) >= hareket_esik(h, gez_hizi(h))) { gz_ileri(h, d); break; }
            /* önü hâlâ kapalı, dönerken bir yere değdi ya da dönemedi */
            if (++h->gz_sikinti >= SIKINTI_EN_COK) { n = "etrafım kapalı, çıkamadım"; break; }
            if (s == S_CARPTI) h->carpma++;
            if (s == S_SIKISTI) h->sikisma++;
            h->gz_don_en_az = 30;
            if (s == S_TAMAM) { gz_don(h, d); break; }
            if (h->gz_sikinti % 2 == 0) h->gz_don_yon = -h->gz_don_yon;
            if (h->gz_sikinti % 4 == 0) h->gz_tara = 1;
            if (h->gz_sikinti % 4 == 3 && d->aci_var) {      /* dönecek yer yok: girdiği yöne hizalan, düz geri çık */
                h->gz = GZ_CIKIS;
                prim_don(h, d, sar(h->serbest_aci - d->aci), 0, 0);
                durum_yaz(h, "geri çıkıyor");
                break;
            }
            /* gövdesi değiyor: önü açıksa öne, değilse geriye çekil */
            if (d->anahtar_var && d->arka) gz_cekil(h, d, 1, 10);
            else if (d->anahtar_var && (d->on_sol || d->on_sag)) gz_cekil(h, d, -1, 10);
            else gz_cekil(h, d, h->gz_sikinti % 3 && hareket_on_mm(d) > KACIS_MM + 50 ? 1 : -1, 10);
            break;
        default: n = "?"; break;
    }
    if (n) { snprintf(h->neden, sizeof(h->neden), "%s", n); return 2; }
    return 0;
}

/* ---------------------------------------------------------------- program */
static void adimi_baslat(hareket_t *h, const duyu_t *d)
{
    const adim_t *a = &h->prog.a[h->adim];
    float hz = h->ayar.hiz[h->hiz_sec];
    program_t tek = {1, {*a}};
    char s[32];
    kalip_yaz(&tek, s, sizeof(s));
    olay(h, d->us, OL_ADIM, h->adim, a->is, "%s", s);
    h->adim_acik = AD_HAREKET;
    h->kurtarma = 0;
    h->son_aci0 = d->aci;
    h->son_yol0 = d->yol_cm;
    if (d->aci_var && fabsf(h->yon_hedef - d->aci) > 15) h->yon_hedef = d->aci;
    switch (a->is) {
        case IS_ILERI: case IS_GERI: {
            int yon = a->is == IS_ILERI ? 1 : -1;
            float cm = a->birim == BR_CM ? (float)a->deger : a->birim == BR_YOK && yon < 0 ? GERI_CM : 0;
            prim_duz(h, d, yon, cm, a->birim == BR_SN ? a->deger * 1000 : 0, a->birim == BR_YOK ? SINIRSIZ_MS : 0, hz);
            durum_yaz(h, yon > 0 ? "ileri gidiyor" : "geri gidiyor");
            break;
        }
        case IS_SAG: case IS_SOL: {
            float der = (a->birim == BR_DERECE ? (float)a->deger : 90.0f) * (a->is == IS_SOL ? 1 : -1);
            h->istenen = der;
            h->yon_hedef += der;
            prim_don(h, d, d->aci_var ? h->yon_hedef - d->aci : der, 0, 0);
            durum_yaz(h, der > 0 ? "sola dönüyor" : "sağa dönüyor");
            break;
        }
        case IS_GEZ:
            gez_basla(h, d, a->birim == BR_SN ? a->deger : 0);
            break;
        case IS_DUR:
            prim_fren(h, d);
            durum_yaz(h, "duruyor");
            break;
        case IS_HIZ:
            h->hiz_sec = a->deger;
            h->adim_acik = AD_YOK;
            break;
        case IS_ISIK:
            olay(h, d->us, OL_ISIK, a->deger, 0, "%s", s);
            h->adim_acik = AD_YOK;
            break;
        default:
            olay(h, d->us, OL_YAPAMAM, 0, 0, "yapamam");
            h->adim_acik = AD_YOK;
            break;
    }
}

/* Adım bitti, araba frende durdu: istenen ile olan yazılır. */
static void adim_sonucu(hareket_t *h, const duyu_t *d)
{
    const adim_t *a = &h->prog.a[h->adim];
    if (a->is == IS_ILERI || a->is == IS_GERI) {
        int cm = yuvarla(d->yol_var ? d->yol_cm - h->son_yol0 : h->p.tahmin_cm);
        const char *t = d->yol_var ? "" : "yaklaşık ";
        if (h->son_sonuc == S_ENGEL) olay(h, d->us, OL_ENGEL, cm, hareket_on_mm(d), "%s%d cm gitti, önü kapandı (%d cm)", t, cm, hareket_on_mm(d) / 10);
        else olay(h, d->us, OL_SONUC, a->birim == BR_CM ? a->deger : 0, cm, "%s%d cm gitti", t, cm);
    } else if (a->is == IS_SAG || a->is == IS_SOL) {
        int der = yuvarla(d->aci_var ? fabsf(d->aci - h->son_aci0) : fabsf(h->istenen));
        olay(h, d->us, OL_SONUC, yuvarla(fabsf(h->istenen)), der, "%s%d derece döndü", d->aci_var ? "" : "yaklaşık ", der);
    } else if (a->is == IS_GEZ) {
        int s = yuvarla(sn(d->us, h->gez_bas_us));
        olay(h, d->us, OL_SONUC, s, h->carpma, "%d sn gezdi, %d kez çarptı, %d engelden döndü", s, h->carpma, h->engel);
    }
}

static void birak(hareket_t *h, const duyu_t *d, int kod, const char *neden)
{
    kapat(h, d);
    snprintf(h->neden, sizeof(h->neden), "%s", neden);
    olay(h, d->us, kod, h->engel, h->carpma, "%s", neden);
}

static void program_adim(hareket_t *h, const duyu_t *d, motor_cikti_t *m, float dt)
{
    /* Hız ve ışık gibi anlık adımlar aynı turda geçilir. */
    while (h->adim_acik == AD_YOK) {
        if (h->adim >= h->prog.n) {
            kapat(h, d);
            m->fren = 1;
            olay(h, d->us, OL_BITTI, h->engel, h->carpma, "bitti");
            return;
        }
        adimi_baslat(h, d);
        if (h->adim_acik == AD_YOK) h->adim++;
    }
    int is = h->prog.a[h->adim].is, s;
    if (h->adim_acik == AD_HAREKET && is == IS_GEZ) {
        int g = gez_adim(h, d, m, dt);
        if (g == 0) return;
        m->sol = m->sag = 0;
        m->fren = 1;
        if (g == 2) {
            char b[96];
            snprintf(b, sizeof(b), "%s", h->neden);
            adim_sonucu(h, d);
            birak(h, d, OL_DURDU, b);
            return;
        }
        s = S_TAMAM;
    } else s = prim_adim(h, d, m, dt);
    if (s == S_SURUYOR) return;

    m->sol = m->sag = 0;
    m->fren = 1;
    if (h->adim_acik == AD_FREN) {                         /* durdu: sonucu yaz, sıradakine geç */
        adim_sonucu(h, d);
        h->adim++;
        h->adim_acik = AD_YOK;
        return;
    }
    if (h->adim_acik == AD_KURTAR) {                       /* dönerken değmişti, çekildi: kalan açıyı dön */
        h->adim_acik = AD_HAREKET;
        prim_don(h, d, d->aci_var ? h->yon_hedef - d->aci : h->kalan_don, 0, 0);
        return;
    }
    h->son_sonuc = s;
    if (s == S_SENSOR) { birak(h, d, OL_DURDU, goz_neden(d)); return; }
    if (s == S_CARPTI) {
        h->carpma++;
        if ((is == IS_SAG || is == IS_SOL) && h->kurtarma < 2) {
            int yon = d->arka ? 1 : -1;
            float yon0 = h->yon_hedef;
            h->kurtarma++;
            h->kalan_don = h->p.hedef - (h->p.hedef > 0 ? 1 : -1) * h->p.tahmin_cm;
            olay(h, d->us, OL_CARPTI, d->on_sol, d->on_sag, "dönerken değdi: %s", carpma_ad(h, d));
            prim_duz(h, d, yon, 6, 0, 1200, h->ayar.hiz[HIZ_NORMAL]);
            h->yon_hedef = yon0;
            h->adim_acik = AD_KURTAR;
            return;
        }
        char b[64];
        snprintf(b, sizeof(b), "çarptım (%s), durdum", carpma_ad(h, d));
        birak(h, d, OL_CARPTI, b);
        return;
    }
    if (s == S_SIKISTI) { h->sikisma++; birak(h, d, OL_SIKISTI, "sıkıştım, durdum"); return; }
    /* tamam ya da önü kapandı: frene geç; sonuç durunca ölçülür */
    float tah = h->p.tahmin_cm;
    prim_fren(h, d);
    h->p.tahmin_cm = tah;
    h->adim_acik = AD_FREN;
}

/* ---------------------------------------------------------------- her 10 ms */
static void elle_adim(hareket_t *h, const duyu_t *d, motor_cikti_t *m)
{
    int s = h->elle_sol, g = h->elle_sag, mm = hareket_on_mm(d);
    if (d->us >= h->elle_bitis_us) { kapat(h, d); m->fren = 1; return; }
    if (s > 0 && g > 0 && ((mm >= 0 && mm < hareket_esik(h, (s + g) / 2.0f)) || (d->anahtar_var && (d->on_sol || d->on_sag)))) m->fren = 1;
    else if (s < 0 && g < 0 && d->anahtar_var && d->arka) m->fren = 1;
    else { m->sol = s; m->sag = g; }
}

void hareket_adim(hareket_t *h, const duyu_t *d, motor_cikti_t *m)
{
    float dt = h->son_us ? kis(sn(d->us, h->son_us), 0, 0.1f) : 0.01f;
    h->son_us = d->us;
    memset(m, 0, sizeof(*m));
    if (d->devrik && h->mod != MOD_BOS) hareket_dur(h, d, "devrildim ya da kaldırıldım");
    switch (h->mod) {
        case MOD_PROGRAM: program_adim(h, d, m, dt); break;
        case MOD_ELLE:
            elle_adim(h, d, m);
            if (m->sol * m->sag > 0) yer_ekle(h, d, (m->sol > 0 ? 1 : -1) * dt * h->ayar.cm_sn * kis((abs(m->sol + m->sag) / 2.0f - 25) / (OLCU_GUC - 25), 0, 4));
            break;
        default:                                           /* durdu: önce kısa fren, sonra serbest */
            if (h->p.tur == PR_FREN) {
                if (sn(d->us, h->p.bas_us) < FREN_SN) m->fren = 1;
                else h->p.tur = PR_YOK;
            }
            break;
    }
}
