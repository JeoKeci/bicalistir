/*
 * Yerel 1 MB dil modelleri, ESP32-S3: Video 7, Bölüm 0, Deney 1. 8 Aralık 2026.
 * İnternet yok: bu yazılım Wi-Fi'yi ve Bluetooth'u hiç başlatmaz (radyo kapalı kalır).
 *
 * Modeller flash'taki "modeller" bölümünde bir paket olarak durur (paketle.py yazar). Seçilen model PSRAM'e alınır.
 * Seri porttan (USB-UART, 115200) satır satır komut alınır:
 *   düz satır      → masal modelinde başlangıç metni olur (T1 ayarı: sıcaklık 0,8, top-p 0,9, 200 yeni token);
 *                    "evkomut" modelinde ev komutu olur: açgözlü çözme → JSON → RGB LED (GPIO 48).
 *   /liste         → paketteki modeller
 *   /model <ad>    → model değiştir
 *   /olc [metin]   → aynı başlangıçla 3 üretim, ortalama tok/s (T5 hız ölçüsü)
 *   /tohum <n>     → örnekleme tohumu
 *   /led <renk|kapat>, /yardim
 */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <ctype.h>
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"
#include "esp_partition.h"
#include "esp_heap_caps.h"
#include "esp_timer.h"
#include "driver/uart.h"
#include "driver/uart_vfs.h"
#include "cJSON.h"
#include "llama2.h"
#include "led.h"

#define T1_SICAKLIK 0.8f
#define T1_TOPP 0.9f
#define T1_YENI_TOKEN 200

typedef struct { char sihir[4]; uint32_t surum, adet, bos; } PaketBasligi;
typedef struct { char ad[24]; uint32_t model_ofs, model_uz, tok_ofs, tok_uz, vocab, bos[3]; } PaketKaydi;

static const esp_partition_t *bolum;
static PaketBasligi baslik;
static PaketKaydi kayit[16];
static int etkin = -1;
static Transformer tr;
static Tokenizer tok;
static unsigned long long tohum = 7;
static bool komut_modeli = false;

/* ------------------------------------------------------------ konsol */
static void konsol_kur(void)
{
    setvbuf(stdin, NULL, _IONBF, 0);
    setvbuf(stdout, NULL, _IONBF, 0);
    uart_driver_install((uart_port_t)CONFIG_ESP_CONSOLE_UART_NUM, 2048, 0, 0, NULL, 0);
    uart_vfs_dev_use_driver(CONFIG_ESP_CONSOLE_UART_NUM);
    uart_vfs_dev_port_set_rx_line_endings(CONFIG_ESP_CONSOLE_UART_NUM, ESP_LINE_ENDINGS_CR);
    uart_vfs_dev_port_set_tx_line_endings(CONFIG_ESP_CONSOLE_UART_NUM, ESP_LINE_ENDINGS_CRLF);
}

static void satir_oku(char *buf, size_t n)
{
    size_t i = 0;
    for (;;) {
        int c = fgetc(stdin);
        if (c == EOF) { vTaskDelay(pdMS_TO_TICKS(10)); continue; }
        if (c == '\n' || c == '\r') { if (i == 0) continue; break; }
        if (i + 1 < n) buf[i++] = (char)c;
    }
    buf[i] = '\0';
}

/* ------------------------------------------------------------ model paketi */
static int paket_ac(void)
{
    bolum = esp_partition_find_first(ESP_PARTITION_TYPE_DATA, ESP_PARTITION_SUBTYPE_DATA_UNDEFINED, "modeller");
    if (!bolum) { printf("HATA: 'modeller' bolumu yok\n"); return -1; }
    if (esp_partition_read(bolum, 0, &baslik, sizeof(baslik)) != ESP_OK || memcmp(baslik.sihir, "TKRP", 4) != 0) {
        printf("HATA: model paketi bulunamadi (paketle.py ile yazilmali)\n");
        return -1;
    }
    if (baslik.adet > 16) baslik.adet = 16;
    esp_partition_read(bolum, sizeof(baslik), kayit, baslik.adet * sizeof(PaketKaydi));
    return 0;
}

static void liste(void)
{
    printf("Paketteki modeller (%lu):\n", (unsigned long)baslik.adet);
    for (int i = 0; i < (int)baslik.adet; i++)
        printf("  %s %-12s %lu bayt, sozluk %lu\n", i == etkin ? "*" : " ", kayit[i].ad,
               (unsigned long)kayit[i].model_uz, (unsigned long)kayit[i].vocab);
}

static int model_yukle(const char *ad)
{
    int i = 0;
    for (; i < (int)baslik.adet; i++) if (strcmp(kayit[i].ad, ad) == 0) break;
    if (i == (int)baslik.adet) { printf("Boyle bir model yok: %s\n", ad); return -1; }
    if (etkin >= 0) { transformer_birak(&tr); tokenizer_birak(&tok); etkin = -1; }
    int64_t t0 = esp_timer_get_time();
    uint8_t *m = heap_caps_malloc(kayit[i].model_uz, MALLOC_CAP_SPIRAM);
    uint8_t *k = heap_caps_malloc(kayit[i].tok_uz, MALLOC_CAP_SPIRAM);
    int r = (!m || !k) ? -10 : 0;
    if (!r && esp_partition_read(bolum, kayit[i].model_ofs, m, kayit[i].model_uz) != ESP_OK) r = -11;
    if (!r && esp_partition_read(bolum, kayit[i].tok_ofs, k, kayit[i].tok_uz) != ESP_OK) r = -12;
    if (!r) r = transformer_kur(&tr, m, kayit[i].model_uz);
    if (!r) r = tokenizer_kur(&tok, k, kayit[i].tok_uz, tr.config.vocab_size);
    free(m);
    free(k);
    if (r) { printf("HATA: model yuklenemedi (%d)\n", r); return -1; }
    etkin = i;
    komut_modeli = strncmp(ad, "evkomut", 7) == 0;
    Config *c = &tr.config;
    printf("Model: %s | dim %d, %d katman, %d bas, sozluk %d, baglam %d | %.1f ms\n", ad, c->dim, c->n_layers, c->n_heads,
           c->vocab_size, c->seq_len, (esp_timer_get_time() - t0) / 1000.0);
    printf("Bos bellek: ic %u KB, PSRAM %u KB\n", (unsigned)(heap_caps_get_free_size(MALLOC_CAP_INTERNAL) / 1024),
           (unsigned)(heap_caps_get_free_size(MALLOC_CAP_SPIRAM) / 1024));
    return 0;
}

/* ------------------------------------------------------------ masal */
static bool yazdir(const char *p, void *ctx)
{
    /* yazdırılamayan tek baytlık denetim kodlarını atla; UTF-8 baytları (>=0x80) geçer */
    if (p[0] && !p[1] && (unsigned char)p[0] < 0x20 && p[0] != '\n' && p[0] != '\t') return true;
    fputs(p, stdout);
    return true;
}

static UretimSonucu masal(const char *istem, bool sessiz)
{
    Sampler s;
    sampler_kur(&s, tr.config.vocab_size, T1_SICAKLIK, T1_TOPP, tohum++);
    if (!sessiz) printf(">>> ");  /* başlangıç metni üretim döngüsünde basılır (run.c gibi) */
    UretimSonucu r = uret(&tr, &tok, &s, istem, T1_YENI_TOKEN, sessiz ? NULL : yazdir, NULL);
    sampler_birak(&s);
    printf("\n[%d yeni token, %.2f tok/s, tohum %llu]\n", r.uretilen, r.tok_s, tohum - 1);
    return r;
}

static void olc(const char *istem)
{
    float toplam = 0;
    for (int i = 0; i < 3; i++) {
        UretimSonucu r = masal(istem, false);
        toplam += r.tok_s;
    }
    printf("OLCUM: 3 calistirma ortalamasi %.2f tok/s (model %s, iki cekirdek)\n", toplam / 3, kayit[etkin].ad);
}

/* ------------------------------------------------------------ ev komutu */
typedef struct { char buf[256]; size_t n; } Toplayici;

static bool topla(const char *p, void *ctx)
{
    Toplayici *t = ctx;
    size_t l = strlen(p);
    if (t->n + l < sizeof(t->buf)) { memcpy(t->buf + t->n, p, l); t->n += l; t->buf[t->n] = '\0'; }
    return strchr(t->buf, '}') == NULL;  /* JSON kapanınca dur */
}

static void ev_komutu(const char *komut)
{
    char istem[300];
    snprintf(istem, sizeof(istem), "%s =>", komut);
    Sampler s;
    sampler_kur(&s, tr.config.vocab_size, 0.0f, 0.0f, 1);  /* açgözlü: sıcaklık 0 */
    Toplayici t = {.n = 0};
    t.buf[0] = '\0';
    int64_t t0 = esp_timer_get_time();
    UretimSonucu r = uret(&tr, &tok, &s, istem, 48, topla, &t);
    int64_t ms = (esp_timer_get_time() - t0) / 1000;
    sampler_birak(&s);
    char *bas = strchr(t.buf, '{'), *son = strchr(t.buf, '}');
    if (bas && son) son[1] = '\0';
    const char *json = bas ? bas : t.buf;
    printf("KOMUT: %s\nJSON: %s\n", komut, json);
    cJSON *j = bas && son ? cJSON_Parse(bas) : NULL;
    if (!j) {
        printf("SONUC: gecersiz JSON (LED degismedi) [%lld ms]\n", (long long)ms);
        return;
    }
    const cJSON *oda = cJSON_GetObjectItem(j, "oda"), *cihaz = cJSON_GetObjectItem(j, "cihaz"),
                *islem = cJSON_GetObjectItem(j, "islem"), *deger = cJSON_GetObjectItem(j, "deger");
    const char *c = cJSON_IsString(cihaz) ? cihaz->valuestring : "", *is = cJSON_IsString(islem) ? islem->valuestring : "";
    if (strcmp(c, "isik") == 0) {
        if (strcmp(is, "ac") == 0) led_ac();
        else if (strcmp(is, "kapat") == 0) led_kapat();
        else if (strcmp(is, "renk") == 0 && cJSON_IsString(deger)) led_renk(deger->valuestring);
        printf("LED: %s", led_durum());
    } else {
        printf("LED: degismedi (%s bu kartta yok, yalniz JSON)", c);
    }
    printf(" | oda: %s [%lld ms, %d token]\n", cJSON_IsString(oda) ? oda->valuestring : "?", (long long)ms, r.uretilen);
    cJSON_Delete(j);
}

/* ------------------------------------------------------------ ana döngü */
static void yardim(void)
{
    printf("Komutlar: /liste  /model <ad>  /olc [metin]  /tohum <n>  /led <renk|kapat>  /yardim\n"
           "Masal modelinde duz satir = baslangic metni. evkomut modelinde duz satir = ev komutu.\n");
}

void app_main(void)
{
    konsol_kur();
    led_kur(48);
    vTaskDelay(pdMS_TO_TICKS(500));
    printf("\n=== YEREL DIL MODELI (ESP32-S3, internet yok) ===\n");
    printf("Wi-Fi ve Bluetooth: baslatilmadi (radyo kapali)\n");
    matmul_iki_cekirdek_baslat();
    if (paket_ac() == 0) {
        liste();
        if (baslik.adet) model_yukle(kayit[0].ad);
    }
    yardim();
    char satir[256];
    for (;;) {
        printf("\n%s> ", etkin >= 0 ? kayit[etkin].ad : "?");
        satir_oku(satir, sizeof(satir));
        printf("%s\n", satir);
        if (satir[0] == '/') {
            if (strncmp(satir, "/liste", 6) == 0) liste();
            else if (strncmp(satir, "/model ", 7) == 0) model_yukle(satir + 7);
            else if (strncmp(satir, "/olc", 4) == 0 && etkin >= 0) olc(satir[4] == ' ' ? satir + 5 : "Bir gün Tekir");
            else if (strncmp(satir, "/tohum ", 7) == 0) { tohum = strtoull(satir + 7, NULL, 10); printf("tohum %llu\n", tohum); }
            else if (strncmp(satir, "/led ", 5) == 0) { if (strcmp(satir + 5, "kapat") == 0) led_kapat(); else led_renk(satir + 5); printf("LED: %s\n", led_durum()); }
            else yardim();
        } else if (etkin >= 0) {
            if (komut_modeli) ev_komutu(satir);
            else masal(satir, false);
        }
    }
}
