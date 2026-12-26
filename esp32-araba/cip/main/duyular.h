/* Arabanın I2C hattındaki duyuları tek yerden: iki lazer göz, çarpma anahtarları (PCF8574), açı (MPU6050), akım (INA219).
 * (Video 17, 25 Aralık 2026, Claude). Kontrol görevi 10 ms'de bir duyular_oku() çağırır. Takılı olmayan parça sorun değildir. */
#pragma once
#include "goz.h"
#include "hareket.h"

typedef struct {
    goz_t sol, sag;
    uint8_t anahtar_adres, anahtar_ham;      /* 0 = PCF8574 yok; ham: P0..P7 */
    uint8_t aci_adres, aci_kimlik;           /* 0 = MPU6050 yok */
    bool aci_hazir;                          /* sıfır noktası bulundu (araba sabitken) */
    float gyro_sifir[3], yukari[3], ivme[3]; /* derece/sn, birim vektör, g */
    float egim;                              /* başlangıçtaki duruşa göre eğiklik, derece */
    float sarsinti, sarsinti_en;             /* bu turdaki yatay sarsıntı ve sorulduğundan beri en büyüğü, g */
    uint8_t akim_adres;                      /* 0 = INA219 yok */
    float gerilim_v;                         /* INA219'un gördüğü motor gerilimi */
    uint32_t hat_hatasi, tur;                /* başarısız I2C işlemi, okuma turu */
    int en_uzun_us;                          /* bir okuma turu en çok bu kadar sürdü */
} duyu_bilgi_t;

extern duyu_bilgi_t duyu_bilgi;
extern float duyu_aci_carpan;                /* açı sensörünün ölçek düzeltmesi (bir tam tur elle çevrilip bulunur) */
extern float duyu_carpma_g;                  /* yatay sarsıntı bunu geçerse çarpma; 0 = bakılmaz. Yerde ölçülür */

void duyular_kur(void);
void duyular_oku(duyu_t *d, bool duruyor);   /* d'nin göz, anahtar, açı, çarpma, akım ve devrik alanlarını doldurur */
void duyular_aci_sifirla(void);              /* sıfır noktasını yeniden arar; araba sabit durmalı */
void duyular_tara(void);                     /* hattaki bütün adresleri yazar */
