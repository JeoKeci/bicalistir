/* Beyin: Türkçe cümleyi komut kalıbına çeviren 1 MB'lık dil modeli (Video 17, 25 Aralık 2026, Claude).
 * Model ve parçalayıcı programın içindedir (EMBED_FILES), internet ve "modeller" bölümü gerekmez.
 * Eğitim: ../../egitim. Cümleyi anla() (anla.c) komuta çevirir: sadeleştirir, uzunsa böler, modele sorar;
 * çıktı kalip_onek() ile kısıtlı olduğu için motorlara geçersiz komut ulaşamaz. Araba yürürken refleks modelin önündedir (görev önceliği). */
#pragma once
#include <stdbool.h>
#include <stdint.h>

typedef struct {
    uint32_t no;            /* kaçıncı cümle; 0 = daha yok */
    char cumle[200];        /* yazılan */
    char komut[128];        /* modelin yazdığı kalıp */
    char neden[96];         /* araba komutu yapamadıysa nedeni; boş = başladı */
    int ms, parca;          /* modelin süresi, okunan + yazılan parça */
    bool dusunuyor;
} beyin_hal_t;

bool beyin_kur(void);                                   /* modeli PSRAM'e alır, görevi başlatır */
bool beyin_sor(const char *cumle, int kaynak);          /* sıraya koyar; false = model yok ya da sıra dolu */
void beyin_hal(beyin_hal_t *h);
