/* Kartın kendi donanımı. WS2812 kodu ESP-IDF örneği led_strip_simple_encoder'dan (Unlicense OR CC0-1.0). */
#include "kart.h"
#include <stdio.h>
#include <stdlib.h>
#include "driver/gpio.h"
#include "driver/ledc.h"
#include "driver/rmt_tx.h"
#include "esp_adc/adc_cali.h"
#include "esp_adc/adc_cali_scheme.h"
#include "esp_adc/adc_oneshot.h"
#include "esp_attr.h"
#include "esp_timer.h"

#define M_A1 41                  /* A motoru = sağ teker */
#define M_A2 42
#define M_B1 47                  /* B motoru = sol teker */
#define M_B2 21
#define HALKA_PIN 38
#define PIL_KANAL ADC_CHANNEL_1  /* GPIO 2 */
#define PIL_CARPAN 3.199f        /* 21 Aralık: kart 1907 mV okurken ölçü aleti 6,1 V gösterdi */
#define HALKA_EN_COK 50
#define BEKCI_US 150000

/* ---------------------------------------------------------------- motorlar */
/* Artı = ileri. 26 Aralık'ta yeniden kurulan üst katta iki motor da artı komutta öne döner (ilk arabada A tersti, -1 idi). */
static const int YON[2] = {1, 1};
static volatile int64_t son_vurus;
static volatile bool bekci_kapatti;

static void doluluk(int c, uint32_t d)
{
    ledc_set_duty(LEDC_LOW_SPEED_MODE, (ledc_channel_t)c, d);
    ledc_update_duty(LEDC_LOW_SPEED_MODE, (ledc_channel_t)c);
}

/* Yavaş sönüm (DRV8833 veri sayfası): artı yönde IN1 sürekli yüksek, IN2 (100 - güç) oranında yüksek. */
static void motor1(int m, int guc)
{
    if (guc > 100) guc = 100;
    if (guc < -100) guc = -100;
    int y = guc * YON[m];
    uint32_t d = (uint32_t)(abs(y) * 1023 / 100);
    doluluk(m * 2, y > 0 ? 1023 : y < 0 ? 1023 - d : 0);
    doluluk(m * 2 + 1, y > 0 ? 1023 - d : y < 0 ? 1023 : 0);
}

void motor_yaz(int sol, int sag, bool fren)
{
    static int es = 1000, eg = 1000, ef = -1;   /* aynıysa yazma */
    if (bekci_kapatti) { bekci_kapatti = false; ef = -1; }
    if (sol == es && sag == eg && fren == ef) return;
    es = sol; eg = sag; ef = fren;
    if (fren) for (int c = 0; c < 4; c++) doluluk(c, 1023);
    else { motor1(1, sol); motor1(0, sag); }
}

void motor_bekci_vur(void) { son_vurus = esp_timer_get_time(); }

static void motor_bekcisi(void *arg)
{
    if (esp_timer_get_time() - son_vurus <= BEKCI_US) return;
    for (int c = 0; c < 4; c++) doluluk(c, 0);
    bekci_kapatti = true;
}

static void motor_kur(void)
{
    static const int PIN[4] = {M_A1, M_A2, M_B1, M_B2};
    ledc_timer_config_t tc = {.speed_mode = LEDC_LOW_SPEED_MODE, .duty_resolution = LEDC_TIMER_10_BIT, .timer_num = LEDC_TIMER_0,
                              .freq_hz = 20000, .clk_cfg = LEDC_AUTO_CLK};
    ESP_ERROR_CHECK(ledc_timer_config(&tc));
    for (int c = 0; c < 4; c++) {
        ledc_channel_config_t cc = {.speed_mode = LEDC_LOW_SPEED_MODE, .channel = (ledc_channel_t)c, .timer_sel = LEDC_TIMER_0, .gpio_num = PIN[c], .duty = 0, .hpoint = 0};
        ESP_ERROR_CHECK(ledc_channel_config(&cc));
    }
    const esp_timer_create_args_t a = {.callback = motor_bekcisi, .name = "motor_bekci"};
    esp_timer_handle_t t;
    ESP_ERROR_CHECK(esp_timer_create(&a, &t));
    ESP_ERROR_CHECK(esp_timer_start_periodic(t, 50000));
}

/* ---------------------------------------------------------------- teker sayacı
 * Diskin 20 yarığı, turda 40 kenar. En hızlı hâlde kenarlar ~5 ms arayla gelir; 2 ms'den sık gelen titremedir. */
static volatile uint32_t disler;
volatile uint32_t teker_atilan;
static volatile int64_t son_dis_us;

static void IRAM_ATTR teker_kesme(void *arg)
{
    int64_t s = esp_timer_get_time();
    if (s - son_dis_us < 2000) { teker_atilan = teker_atilan + 1; return; }
    son_dis_us = s;
    disler = disler + 1;
}

uint32_t teker_say(void) { return disler; }

static void teker_kur(void)
{
    gpio_config_t g = {.pin_bit_mask = 1ULL << PIN_TEKER, .mode = GPIO_MODE_INPUT, .pull_down_en = GPIO_PULLDOWN_ENABLE, .intr_type = GPIO_INTR_ANYEDGE};
    gpio_config(&g);
    gpio_install_isr_service(0);
    gpio_isr_handler_add(PIN_TEKER, teker_kesme, NULL);
}

/* ---------------------------------------------------------------- pil */
static adc_oneshot_unit_handle_t adc;
static adc_cali_handle_t kalib;

static void pil_kur(void)
{
    adc_oneshot_unit_init_cfg_t uc = {.unit_id = ADC_UNIT_1};
    if (adc_oneshot_new_unit(&uc, &adc) != ESP_OK) { adc = NULL; return; }
    adc_oneshot_chan_cfg_t cc = {.atten = ADC_ATTEN_DB_12, .bitwidth = ADC_BITWIDTH_DEFAULT};
    adc_oneshot_config_channel(adc, PIL_KANAL, &cc);
    adc_cali_curve_fitting_config_t cf = {.unit_id = ADC_UNIT_1, .chan = PIL_KANAL, .atten = ADC_ATTEN_DB_12, .bitwidth = ADC_BITWIDTH_DEFAULT};
    if (adc_cali_create_scheme_curve_fitting(&cf, &kalib) != ESP_OK) kalib = NULL;
}

float pil_olc(void)
{
    if (!adc) return -1;
    int top = 0, ham, mv = 0;
    for (int i = 0; i < 32; i++) { ham = 0; adc_oneshot_read(adc, PIL_KANAL, &ham); top += ham; }
    ham = top / 32;
    if (kalib) adc_cali_raw_to_voltage(kalib, ham, &mv);
    else mv = ham * 3100 / 4095;
    return mv * PIL_CARPAN / 1000.0f;
}

/* ---------------------------------------------------------------- halka */
static const rmt_symbol_word_t ws_sifir = {.level0 = 1, .duration0 = 3, .level1 = 0, .duration1 = 9};
static const rmt_symbol_word_t ws_bir = {.level0 = 1, .duration0 = 9, .level1 = 0, .duration1 = 3};
static const rmt_symbol_word_t ws_sifirla = {.level0 = 0, .duration0 = 250, .level1 = 0, .duration1 = 250};
static rmt_channel_handle_t rmt_kanal;
static rmt_encoder_handle_t rmt_kod;
static bool halka_hazir;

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

static void halka_kur(void)
{
    rmt_tx_channel_config_t kc = {.clk_src = RMT_CLK_SRC_DEFAULT, .gpio_num = HALKA_PIN, .mem_block_symbols = 64, .resolution_hz = 10000000, .trans_queue_depth = 4};
    rmt_simple_encoder_config_t ec = {.callback = ws_kodla};
    halka_hazir = rmt_new_tx_channel(&kc, &rmt_kanal) == ESP_OK && rmt_new_simple_encoder(&ec, &rmt_kod) == ESP_OK && rmt_enable(rmt_kanal) == ESP_OK;
    if (!halka_hazir) printf("halka sürücüsü kurulamadı\n");
}

static uint8_t kis(uint8_t v) { return v > HALKA_EN_COK ? HALKA_EN_COK : v; }

void halka_goster(const renk_t *p)
{
    static uint8_t b[HALKA_N * 3];
    if (!halka_hazir) return;
    rmt_tx_wait_all_done(rmt_kanal, 20);
    for (int i = 0; i < HALKA_N; i++) { b[i * 3] = kis(p[i].g); b[i * 3 + 1] = kis(p[i].r); b[i * 3 + 2] = kis(p[i].b); }
    rmt_transmit_config_t tc = {.loop_count = 0};
    rmt_transmit(rmt_kanal, rmt_kod, b, sizeof(b), &tc);
}

void kart_kur(void)
{
    motor_kur();
    halka_kur();
    pil_kur();
    teker_kur();
}
