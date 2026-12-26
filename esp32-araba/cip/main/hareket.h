/* Arabanın hareket kararları (Video 17, 25 Aralık 2026, Claude).
 * Saniyede 100 kez hareket_adim() çağrılır: sensörlerin o anki hâli girer, iki motorun gücü çıkar.
 * ESP-IDF'e bağlı değil; aynı dosya bilgisayarda sahte arabayla denenir (../pc_deneme).
 *
 * Sıra: refleks (göz, çarpma, devrilme) her zaman önce gelir, sonra komutun adımı.
 * Çarpma iki yoldan görülür: çarpma anahtarı (varsa) ya da açı sensörünün yatay sarsıntısı (26 Aralık 2026).
 * Takılı olmayan sensör sorun değildir: açı sensörü yoksa dönüş, teker sayacı yoksa mesafe süreyle tahmin edilir.
 * Yani yazılım arabanın bugünkü hâlinde de (tek göz) çalışır.
 * Açı: sola dönüş artı. Motor gücü: -100..100, artı = ileri. */
#pragma once
#include <stdint.h>
#include "kalip.h"

#ifdef __cplusplus
extern "C" {
#endif

#define UZAK_MM 9999   /* göz çalışıyor, önünde ölçülebilir bir şey yok */

typedef struct {
    int64_t us;
    int32_t sol_takili, sag_takili;    /* açılışta bulunan gözler */
    int32_t sol_mm, sag_mm;            /* süzülmüş mesafe; -1 = göz yok ya da sustu */
    int32_t anahtar_var, on_sol, on_sag, arka;
    int32_t aci_var;
    float aci, aci_hizi;               /* derece, derece/sn */
    int32_t yol_var;
    float yol_cm;                      /* tekerin toplam yolu, yönsüz */
    int32_t akim_var;
    float akim_ma;
    float pil_v;
    int32_t devrik;
    int32_t carpti;                    /* açı sensörü bu tur sert bir sarsıntı gördü (çarpma anahtarı yoksa çarpma buradan anlaşılır) */
} duyu_t;

typedef struct {
    float hiz[HIZ_SAYISI];             /* yavaş, normal, hızlı: motor gücü % */
    float don_hiz, don_yavas;          /* yerinde dönüş ve son düzeltme gücü % */
    float kp, ki;                      /* düz gidişte yön düzeltmesi */
    float esik_taban, esik_hiz;        /* fren eşiği mm = taban + güç% * esik_hiz */
    float ongoru_aci, ongoru_yol;      /* frenden sonra kayma payı, sn */
    float cm_sn;                       /* sayaç yokken: %58 güçte (OLCU_GUC) cm/sn */
    float derece_sn;                   /* açı sensörü yokken: dönüşte derece/sn */
    float sikisma_ma;                  /* bu akımın üstü 0,4 sn sürerse sıkıştı; 0 = bakılmaz */
} ayar_t;

typedef struct { int32_t sol, sag, fren; } motor_cikti_t;   /* fren = 1: motor uçları kısa devre */

enum { OL_YOK, OL_BASLADI, OL_ADIM, OL_SONUC, OL_ENGEL, OL_CARPTI, OL_SIKISTI, OL_ISIK, OL_YAPAMAM, OL_BITTI, OL_DURDU };
typedef struct { int64_t us; int32_t kod, a, b; char metin[96]; } olay_t;
#define OLAY_N 16

enum { PR_YOK, PR_DUZ, PR_DON, PR_FREN };
enum { S_SURUYOR, S_TAMAM, S_ENGEL, S_CARPTI, S_SIKISTI, S_SENSOR };
enum { MOD_BOS, MOD_ELLE, MOD_PROGRAM };
enum { GZ_YOK, GZ_ILERI, GZ_FREN, GZ_GERI, GZ_DON, GZ_TARA, GZ_KACIS, GZ_CIKIS, GZ_GOZ };
#define TARA_N 24      /* etrafına bakarken 15 derecelik dilimler */

typedef struct {
    int tur, yon, evre, deneme, bitti, acik_bitir, basili0;
    float hiz, hedef_cm, hedef, en_az;
    int hedef_ms, en_cok_ms, esik;       /* esik: 0 = hıza göre; öne çekilirken KACIS_MM */
    int64_t bas_us, evre_us, hareket_us, hiz_us;
    float bas_aci, bas_yol, hareket_yol, hiz_yol, v_cm, tahmin_cm, itg, guc, duran;
    int32_t pat_sol, pat_sag;           /* patinaj denetimi: gözlerin ve sayacın başvuru anı */
    float pat_yol, kirik;               /* kirik: direksiyonun sonuna kadar kırık kaldığı süre, sn */
} prim_t;

typedef struct {
    ayar_t ayar;
    int mod;
    program_t prog;
    int adim, adim_acik, sonra_fren, son_sonuc;
    int hiz_sec, hiz_taban;             /* süren işin hızı; tek başına söylenen, sonraki işlerde de kalan hız */
    int kurtarma;                       /* programdaki dönüşte çarpma sonrası geri çekilme sayısı */
    float kalan_don, istenen;
    prim_t p;
    float yon_hedef;
    int64_t son_us, bas_us;
    float son_aci0, son_yol0;
    float x, y;                         /* haritadaki yeri, cm: açılışta 0,0; x o an baktığı yön, y solu */
    /* elle sürüş */
    int elle_sol, elle_sag;
    int64_t elle_bitis_us;
    /* gezinme */
    int gz, gz_don_yon;
    int gz_sikinti;                     /* dar yerde üst üste kaç olay; 1,2 m serbest yolda sıfırlanır */
    int gz_tam;                         /* sıradaki dönüş tam açı (h->istenen) */
    int gz_tara;                        /* geri çekilince etrafına bakacak */
    int32_t tara_mm[TARA_N];
    float tara_bas;
    float serbest_aci;                  /* son serbest gidişin yönü: dar yere buradan girdi */
    float gz_don_en_az;
    int64_t gez_bas_us, gez_bitis_us;
    int64_t iz_us[4];                   /* son dört olayın saati */
    int iz_n;
    uint32_t rnd;
    /* sayaçlar (programın başından beri) */
    int engel, carpma, sikisma;
    float gez_yol0, gez_tahmin;
    char durum[48];
    char neden[96];
    char prog_metin[96];
    olay_t olay[OLAY_N];
    int olay_bas, olay_son;
} hareket_t;

/* Sayfanın ve kaydın gördüğü özet */
typedef struct {
    int32_t mod, adim, n, carpma, engel, sikisma, esik, hiz;
    float gez_kalan_sn;                 /* gezmiyorsa -1 */
    float x, y;
    char durum[48], neden[96], prog[96];
} ozet_t;

void hareket_varsayilan(ayar_t *a);
void hareket_kur(hareket_t *h, const ayar_t *a);

/* Programı başlatır (sürmekte olanın yerine geçer). NULL = başladı, yoksa neden başlamadığı.
 * Yalnız hız, ışık ya da "yapamam" olan komut süren işi kesmez: araba giderken "yavaşla" denebilir. */
const char *hareket_baslat(hareket_t *h, const program_t *p, const duyu_t *d);
void hareket_dur(hareket_t *h, const duyu_t *d, const char *neden);
void hareket_elle(hareket_t *h, const duyu_t *d, int sol, int sag, int ms);
void hareket_adim(hareket_t *h, const duyu_t *d, motor_cikti_t *m);

int hareket_suruyor(const hareket_t *h);
void hareket_ozet(const hareket_t *h, const duyu_t *d, ozet_t *o);
int hareket_olay_al(hareket_t *h, olay_t *o);   /* 1 = bir olay verildi */
int hareket_on_mm(const duyu_t *d);             /* iki gözün yakını; göz yoksa -1 */
int hareket_esik(const hareket_t *h, float guc);
int hareket_boyut(void);                        /* bilgisayardaki deneme için sizeof(hareket_t) */

#ifdef __cplusplus
}
#endif
