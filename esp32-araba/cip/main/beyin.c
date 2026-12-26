/* Beyin görevi. Ne yaptığı beyin.h'de; llama2.c Video 7'nin taşıması (MIT, Copyright (c) 2023 Andrej Karpathy). */
#include "beyin.h"
#include <stdio.h>
#include <string.h>
#include "anla.h"
#include "araba.h"
#include "freertos/FreeRTOS.h"
#include "freertos/queue.h"
#include "freertos/semphr.h"
#include "freertos/task.h"
#include "llama2.h"

#define ONCELIK_BEYIN 6

extern const uint8_t model_bas[] asm("_binary_arabakomut_bin_start");
extern const uint8_t model_son[] asm("_binary_arabakomut_bin_end");
extern const uint8_t tok_bas[] asm("_binary_arabakomut_tok_bin_start");
extern const uint8_t tok_son[] asm("_binary_arabakomut_tok_bin_end");

typedef struct { char cumle[200]; int kaynak; } soru_t;

static Transformer tr;
static Tokenizer tok;
static QueueHandle_t sorular;
static SemaphoreHandle_t kilit;
static beyin_hal_t hal;

static void beyin(void *arg)
{
    static soru_t s;
    for (;;) {
        xQueueReceive(sorular, &s, portMAX_DELAY);
        xSemaphoreTake(kilit, portMAX_DELAY);
        hal.dusunuyor = true;
        snprintf(hal.cumle, sizeof(hal.cumle), "%s", s.cumle);
        hal.komut[0] = hal.neden[0] = '\0';
        xSemaphoreGive(kilit);

        char c[128], neden[96] = "";
        anla_t u = anla(&tr, &tok, s.cumle, c, sizeof(c));
        bool tam = kalip_onek(c) == 2;
        if (!tam) snprintf(neden, sizeof(neden), "anlayamadım");
        else araba_komut(c, s.kaynak == KAYNAK_WEB ? KAYNAK_BEYIN_WEB : KAYNAK_BEYIN, neden, sizeof(neden));

        xSemaphoreTake(kilit, portMAX_DELAY);
        snprintf(hal.komut, sizeof(hal.komut), "%s", c);
        snprintf(hal.neden, sizeof(hal.neden), "%s", neden);
        hal.ms = (int)(u.us / 1000);
        hal.parca = u.token;
        hal.dusunuyor = false;
        hal.no++;
        xSemaphoreGive(kilit);
        printf("[beyin] \"%s\" -> %s  (%d ms, %d parça)%s%s\n", s.cumle, c, (int)(u.us / 1000), u.token, neden[0] ? " | " : "", neden);
    }
}

bool beyin_kur(void)
{
    kilit = xSemaphoreCreateMutex();
    sorular = xQueueCreate(3, sizeof(soru_t));
    if (!kilit || !sorular) return false;
    int r = transformer_kur(&tr, model_bas, (size_t)(model_son - model_bas));
    if (!r) r = tokenizer_kur(&tok, tok_bas, (size_t)(tok_son - tok_bas), tr.config.vocab_size);
    if (r) { printf("HATA: beyin kurulamadı (%d)\n", r); return false; }
    matmul_iki_cekirdek_baslat(ONCELIK_BEYIN);
    if (xTaskCreatePinnedToCore(beyin, "beyin", 8192, NULL, ONCELIK_BEYIN, NULL, 0) != pdPASS) return false;
    printf("beyin hazır: %d bayt model, sözlük %d\n", (int)(model_son - model_bas), tr.config.vocab_size);
    return true;
}

bool beyin_sor(const char *cumle, int kaynak)
{
    static soru_t s;                                      /* HTTP sunucusu ve konsol ayrı görev: kilitle */
    if (!sorular || !tr.data) return false;
    xSemaphoreTake(kilit, portMAX_DELAY);
    snprintf(s.cumle, sizeof(s.cumle), "%s", cumle);
    s.kaynak = kaynak;
    bool ok = xQueueSend(sorular, &s, 0) == pdTRUE;
    if (ok) hal.dusunuyor = true;
    xSemaphoreGive(kilit);
    return ok;
}

void beyin_hal(beyin_hal_t *h)
{
    if (!kilit) { memset(h, 0, sizeof(*h)); return; }
    xSemaphoreTake(kilit, portMAX_DELAY);
    *h = hal;
    xSemaphoreGive(kilit);
}
