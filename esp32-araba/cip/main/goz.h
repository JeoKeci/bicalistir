/* VL53L0X lazer mesafe sensörü ("göz"). Aynı hatta iki tane olabilir; ayrıntı goz.c'de. */
#pragma once
#include "hat.h"

#define GOZ_UZAK 9999   /* hareket.h'deki UZAK_MM ile aynı */

typedef struct {
    hat_cihaz_t cihaz;
    uint8_t adres, stop_variable;
    bool hazir, hata;
    uint32_t butce_us, sayi;
    int mm, ham, onceki, durum;   /* mm: son iki ölçümün büyüğü; -1 = daha ölçüm yok. durum 11 = geçerli */
    int64_t son_us;
} goz_t;

bool goz_kur(goz_t *goz, uint8_t adres);                 /* kurar, sürekli ölçüme başlatır (~100 ms sürer) */
bool goz_adres_degistir(uint8_t eski, uint8_t yeni);     /* elektrik kesilene kadar kalır */
int goz_yokla(goz_t *goz);                               /* beklemez. 1: yeni ölçüm, 0: daha yok, -1: cevap yok */
