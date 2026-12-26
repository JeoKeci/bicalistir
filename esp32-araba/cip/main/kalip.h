/* Arabanın komut kalıbı (Video 17, 25 Aralık 2026, Claude).
 * Beyin (dil modeli) Türkçe cümleyi bu kalıba çevirir; araba yalnız bunu anlar. ESP-IDF'e bağlı değil,
 * bilgisayarda da derlenir (../pc_deneme).
 *
 * Yazılış, adımlar "; " ile ayrılır, en çok 4 adım:
 *   ileri            önü kapanana ya da "dur" denene kadar
 *   ileri 50 cm   ileri 1.5 m   ileri 3 sn
 *   geri [aynı ölçüler]         ölçüsüz: 30 cm
 *   sag [N]   sol [N]           derece; ölçüsüz: 90
 *   hiz yavas|normal|hizli      sonraki adımlar için
 *   dur
 *   gez [N sn|1.5 dk]           kendi kendine; ölçüsüz: "dur" denene kadar
 *   isik yak|sondur|kirmizi|yesil|mavi|sari|beyaz
 *   yapamam                     istenen iş arabanın işi değil */
#pragma once
#include <stddef.h>
#include <stdint.h>

#ifdef __cplusplus
extern "C" {
#endif

#define ADIM_EN_COK 4
#define CM_EN_AZ 5
#define CM_EN_COK 1000
#define SN_EN_COK 60      /* ileri, geri */
#define GEZ_SN_EN_COK 600
#define DERECE_EN_AZ 5
#define DERECE_EN_COK 720

enum { IS_ILERI, IS_GERI, IS_SAG, IS_SOL, IS_HIZ, IS_DUR, IS_GEZ, IS_ISIK, IS_YAPAMAM, IS_SAYISI };
enum { BR_YOK, BR_CM, BR_SN, BR_DERECE, BR_SECIM };
enum { HIZ_YAVAS, HIZ_NORMAL, HIZ_HIZLI, HIZ_SAYISI };
enum { ISIK_SONDUR, ISIK_YAK, ISIK_KIRMIZI, ISIK_YESIL, ISIK_MAVI, ISIK_SARI, ISIK_BEYAZ, ISIK_SAYISI };

typedef struct { int32_t is, birim, deger; } adim_t;
typedef struct { int32_t n; adim_t a[ADIM_EN_COK]; } program_t;

enum { KALIP_TAMAM = 0, KALIP_BOS = -1, KALIP_BILINMEYEN = -2, KALIP_DEGER = -3, KALIP_COK = -4, KALIP_SINIR = -5 };

int kalip_coz(const char *metin, program_t *p);               /* KALIP_TAMAM ya da neden */
int kalip_yaz(const program_t *p, char *buf, size_t n);       /* yazılan uzunluk */
const char *kalip_hata(int kod);

/* Dil modeli harf harf yazarken: 0 = böyle başlayan geçerli komut yok, 1 = yarım ama doğru gidiyor, 2 = bu hâliyle tam komut.
 * Çözücü, 0 veren parçaları eler; motorlara geçersiz komut hiç ulaşmaz. */
int kalip_onek(const char *s);

/* Kullanıcının cümlesini modelin gördüğü sade hâle getirir: küçük harf, Türkçe karakter yok (ç c, ğ g, ı i, ö o, ş s, ü u),
 * noktalama yok, ondalık virgül nokta, rakamla harf ayrı ("5m" -> "5 m", "90°" -> "90 derece"). */
void cumle_sade(const char *utf8, char *b, size_t n);

#ifdef __cplusplus
}
#endif
