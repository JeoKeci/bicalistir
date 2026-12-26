/* I2C hattı ve saat: sensör sürücülerinin kullandığı ince katman (Video 17, 25 Aralık 2026, Claude).
 * Arabada hat.c (ESP-IDF 5.5 i2c_master), bilgisayarda ../pc_deneme/sahte_hat.c. Hat yalnız kontrol görevinden kullanılır. */
#pragma once
#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>

typedef void *hat_cihaz_t;

bool hat_kur(int sda, int scl);
bool hat_yokla(uint8_t adres);                                       /* bu adreste biri var mı */
hat_cihaz_t hat_ekle(uint8_t adres);
void hat_cikar(hat_cihaz_t c);
bool hat_yaz(hat_cihaz_t c, const uint8_t *b, size_t n);
bool hat_oku(hat_cihaz_t c, uint8_t yazmac, uint8_t *b, size_t n);   /* yazmaç adresi yaz, n bayt oku */
bool hat_al(hat_cihaz_t c, uint8_t *b, size_t n);                    /* yalnız oku (PCF8574) */
void hat_kurtar(void);                                               /* takılı kalan hattı serbest bırakır */
int64_t hat_us(void);
void hat_bekle(int ms);

static inline bool hat_yaz1(hat_cihaz_t c, uint8_t yazmac, uint8_t v) { uint8_t b[2] = {yazmac, v}; return hat_yaz(c, b, 2); }
