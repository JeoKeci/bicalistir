/* Karttaki WS2812 RGB LED (GPIO 48), 8 Aralık 2026. RMT kodu ESP-IDF örneğinden uyarlandı:
 * examples/peripherals/rmt/led_strip_simple_encoder (Unlicense OR CC0-1.0).
 * Parlaklık düşük tutulur: kamerada patlamasın, göz almasın. */
#include <stdio.h>
#include <string.h>
#include <stdbool.h>
#include "driver/rmt_tx.h"
#include "led.h"

static const rmt_symbol_word_t ws_sifir = {.level0 = 1, .duration0 = 3, .level1 = 0, .duration1 = 9};
static const rmt_symbol_word_t ws_bir = {.level0 = 1, .duration0 = 9, .level1 = 0, .duration1 = 3};
static const rmt_symbol_word_t ws_sifirla = {.level0 = 0, .duration0 = 250, .level1 = 0, .duration1 = 250};

static rmt_channel_handle_t kanal;
static rmt_encoder_handle_t kod;
static bool hazir, acik;
static int renk_no = 4;  /* beyaz */
static char durum[32];

static const struct { const char *ad; uint8_t grb[3]; } RENKLER[] = {  /* WS2812 sırası: yeşil, kırmızı, mavi */
    {"kirmizi", {0, 60, 0}}, {"yesil", {60, 0, 0}}, {"mavi", {0, 0, 60}}, {"mor", {0, 35, 60}}, {"beyaz", {45, 45, 45}},
};

static size_t ws_kodla(const void *data, size_t n, size_t yazilan, size_t bos, rmt_symbol_word_t *s, bool *bitti, void *arg)
{
    if (bos < 8) return 0;
    size_t i = yazilan / 8;
    const uint8_t *b = data;
    if (i < n) {
        size_t k = 0;
        for (int m = 0x80; m; m >>= 1) s[k++] = (b[i] & m) ? ws_bir : ws_sifir;
        return k;
    }
    s[0] = ws_sifirla;
    *bitti = true;
    return 1;
}

static void gonder(const uint8_t grb[3])
{
    if (!hazir) return;
    rmt_transmit_config_t tc = {.loop_count = 0};
    rmt_transmit(kanal, kod, grb, 3, &tc);
    rmt_tx_wait_all_done(kanal, 100);
}

void led_kur(int gpio)
{
    rmt_tx_channel_config_t kc = {.clk_src = RMT_CLK_SRC_DEFAULT, .gpio_num = gpio, .mem_block_symbols = 64,
                                  .resolution_hz = 10000000, .trans_queue_depth = 4};
    rmt_simple_encoder_config_t ec = {.callback = ws_kodla};
    hazir = rmt_new_tx_channel(&kc, &kanal) == ESP_OK && rmt_new_simple_encoder(&ec, &kod) == ESP_OK && rmt_enable(kanal) == ESP_OK;
    led_kapat();
}

void led_ac(void) { acik = true; gonder(RENKLER[renk_no].grb); }

void led_kapat(void)
{
    static const uint8_t sonuk[3] = {0, 0, 0};
    acik = false;
    gonder(sonuk);
}

void led_renk(const char *ad)
{
    for (int i = 0; i < (int)(sizeof(RENKLER) / sizeof(RENKLER[0])); i++)
        if (strcmp(ad, RENKLER[i].ad) == 0) { renk_no = i; led_ac(); return; }
}

const char *led_durum(void)
{
    if (acik) snprintf(durum, sizeof(durum), "acik, %s", RENKLER[renk_no].ad);
    else snprintf(durum, sizeof(durum), "kapali");
    return durum;
}
