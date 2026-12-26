/* Tekir Araba, ana program (Video 17, 25 Aralık 2026, Claude).
 *
 * Kontrol görevi saniyede 100 kez: duyular_oku() -> hareket_adim() -> motor_yaz(). Refleks bu döngüdedir;
 * telefon, seri port ya da (sonra) dil modeli yalnız istek bırakır, motorlara doğrudan dokunmaz.
 * Seri port (USB-UART, 115200): 'yardim'. Telefon: Wi-Fi TekirAraba, http://192.168.4.1 */
#include <math.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "araba.h"
#include "beyin.h"
#include "driver/uart.h"
#include "driver/uart_vfs.h"
#include "duyular.h"
#include "esp_heap_caps.h"
#include "esp_timer.h"
#include "freertos/FreeRTOS.h"
#include "freertos/queue.h"
#include "freertos/semphr.h"
#include "freertos/task.h"
#include "hat.h"
#include "kart.h"
#include "nvs.h"
#include "nvs_flash.h"

#define KONSOL ((uart_port_t)CONFIG_ESP_CONSOLE_UART_NUM)
#define NABIZ_US 1500000          /* telefon bu kadar susarsa durulur; 16 Aralık'ta en uzun boşluk 1,23 sn'ydi */
#define PIL_BITTI_V 3.8f          /* giderken 10 sn boyunca bunun altı: dur */

/* ---------------------------------------------------------------- ayarlar */
/* Yeni ayar hep sona eklenir: kartta kalan eski kayıt daha kısadır, eksik kalan ayar ilk değerini alır (yer ölçümleri kaybolmaz). */
typedef struct { uint32_t surum; ayar_t h; float aci_carpan, kenar_cm, teker_var, anahtar_var, carpma_g; } kalici_t;
#define AYAR_SURUM 1
#define AYAR_ESKI_BOY offsetof(kalici_t, anahtar_var)   /* 25 Aralık 2026'daki kayıt */
static kalici_t ay;
static const struct { const char *ad; float *v; float az, cok; } AYAR[] = {
    {"hiz_yavas", &ay.h.hiz[0], 30, 100}, {"hiz_normal", &ay.h.hiz[1], 30, 100}, {"hiz_hizli", &ay.h.hiz[2], 30, 100},
    {"don_hiz", &ay.h.don_hiz, 30, 100}, {"don_yavas", &ay.h.don_yavas, 30, 100}, {"kp", &ay.h.kp, 0, 10}, {"ki", &ay.h.ki, 0, 10},
    {"esik_taban", &ay.h.esik_taban, 30, 600}, {"esik_hiz", &ay.h.esik_hiz, 0, 10}, {"ongoru_aci", &ay.h.ongoru_aci, 0, 0.5f},
    {"ongoru_yol", &ay.h.ongoru_yol, 0, 0.5f}, {"cm_sn", &ay.h.cm_sn, 5, 150}, {"derece_sn", &ay.h.derece_sn, 30, 700},
    {"sikisma_ma", &ay.h.sikisma_ma, 0, 3000}, {"aci_carpan", &ay.aci_carpan, 0.8f, 1.2f}, {"kenar_cm", &ay.kenar_cm, 0.1f, 3}, {"teker_var", &ay.teker_var, 0, 1},
    {"anahtar_var", &ay.anahtar_var, 0, 1}, {"carpma_g", &ay.carpma_g, 0, 4},
};
#define AYAR_N ((int)(sizeof(AYAR) / sizeof(AYAR[0])))
static volatile bool ayar_degisti;

static void ayar_ilk(void)
{
    memset(&ay, 0, sizeof(ay));
    ay.surum = AYAR_SURUM;
    hareket_varsayilan(&ay.h);
    ay.aci_carpan = 1;
    ay.kenar_cm = 0.51f;          /* 65 mm teker (tahmin), turda 40 kenar; teker ölçülünce düzelir */
    ay.teker_var = 0;             /* sayaç takılınca 1 yapılır */
    ay.anahtar_var = 0;           /* PCF8574 sol göz için takılı ama çarpma anahtarı yok: boş bacaklar "basılı" okunur */
    ay.carpma_g = 0;              /* çarpma sayılan sarsıntı; yerde ölçülene kadar kapalı */
}

static void ayar_kaydet(void)
{
    nvs_handle_t n;
    if (nvs_open("araba", NVS_READWRITE, &n) != ESP_OK) return;
    if (nvs_set_blob(n, "ayar", &ay, sizeof(ay)) == ESP_OK) nvs_commit(n);
    nvs_close(n);
}

static void ayar_oku(void)
{
    nvs_handle_t n;
    ayar_ilk();
    kalici_t k = ay;
    size_t u = sizeof(k);
    if (nvs_open("araba", NVS_READONLY, &n) != ESP_OK) return;
    if (nvs_get_blob(n, "ayar", &k, &u) == ESP_OK && u >= AYAR_ESKI_BOY && k.surum == AYAR_SURUM) ay = k;
    nvs_close(n);
}

int ayar_yaz(const char *ad, float v)
{
    for (int i = 0; i < AYAR_N; i++)
        if (!strcmp(AYAR[i].ad, ad)) {
            if (!(v >= AYAR[i].az && v <= AYAR[i].cok)) return -2;
            *AYAR[i].v = v;
            ayar_kaydet();
            ayar_degisti = true;
            return 0;
        }
    return -1;
}

bool ayar_varsayilan(void)
{
    ayar_ilk();
    ayar_kaydet();
    ayar_degisti = true;
    return true;
}

int ayar_json(char *b, size_t n)
{
    int u = snprintf(b, n, "{");
    for (int i = 0; i < AYAR_N && u < (int)n; i++)
        u += snprintf(b + u, n - (size_t)u, "%s\"%s\":[%.3f,%.3f,%.3f]", i ? "," : "", AYAR[i].ad, *AYAR[i].v, AYAR[i].az, AYAR[i].cok);
    if (u < (int)n) u += snprintf(b + u, n - (size_t)u, "}");
    return u;
}

/* ---------------------------------------------------------------- kontrol görevi */
enum { IT_PROGRAM, IT_DUR, IT_ELLE, IT_TARA, IT_SIFIRLA };
typedef struct { int tur, kaynak, sol, sag, ms; program_t p; char metin[64]; char *neden; size_t neden_n; bool *oldu; SemaphoreHandle_t bitti; } istek_t;

static QueueHandle_t istekler;
static hareket_t h;
static anlik_t anlik;
static portMUX_TYPE anlik_kilit = portMUX_INITIALIZER_UNLOCKED;
static volatile int64_t nabiz_us;
static volatile float pil_v = -1;
static int kaynak;
static TaskHandle_t kontrol_g;
static volatile int dongu_en_uzun_us;

void araba_nabiz(void) { nabiz_us = esp_timer_get_time(); }

void araba_anlik(anlik_t *a)
{
    portENTER_CRITICAL(&anlik_kilit);
    *a = anlik;
    portEXIT_CRITICAL(&anlik_kilit);
}

static void istek_isle(const istek_t *i, const duyu_t *d)
{
    switch (i->tur) {
        case IT_PROGRAM: {
            const char *n = NULL;
            if (i->p.n == 1 && i->p.a[0].is == IS_DUR) hareket_dur(&h, d, "dur komutu");
            else {
                n = hareket_baslat(&h, &i->p, d);
                if (!n) kaynak = i->kaynak;
            }
            *i->oldu = n == NULL;
            snprintf(i->neden, i->neden_n, "%s", n ? n : "");
            break;
        }
        case IT_DUR: hareket_dur(&h, d, i->metin); break;
        case IT_ELLE: hareket_elle(&h, d, i->sol, i->sag, i->ms); break;
        case IT_TARA: if (!hareket_suruyor(&h)) duyular_tara(); else printf("önce dur\n"); break;
        case IT_SIFIRLA: duyular_aci_sifirla(); break;
    }
    if (i->bitti) xSemaphoreGive(i->bitti);
}

static void kontrol(void *arg)
{
    TickType_t son = xTaskGetTickCount();
    duyu_t d;
    motor_cikti_t m = {0};
    anlik_t y;
    int64_t son_motor = 0, pil_dusuk = 0;
    uint32_t tur = 0;
    float sarsinti = 0;
    memset(&d, 0, sizeof(d));
    memset(&y, 0, sizeof(y));
    for (;;) {
        vTaskDelayUntil(&son, pdMS_TO_TICKS(10));
        int64_t bas = esp_timer_get_time();
        if (m.sol || m.sag || m.fren) son_motor = bas;
        duyular_oku(&d, bas - son_motor > 500000);
        if (ay.anahtar_var < 0.5f) d.anahtar_var = d.on_sol = d.on_sag = d.arka = 0;
        if (duyu_bilgi.sarsinti > sarsinti) sarsinti = duyu_bilgi.sarsinti;
        d.yol_var = ay.teker_var > 0.5f;
        d.yol_cm = (float)teker_say() * ay.kenar_cm;
        d.pil_v = pil_v;
        if (ayar_degisti) { ayar_degisti = false; h.ayar = ay.h; duyu_aci_carpan = ay.aci_carpan; duyu_carpma_g = ay.carpma_g; }

        istek_t i;
        while (xQueueReceive(istekler, &i, 0) == pdTRUE) istek_isle(&i, &d);
        if (h.mod == MOD_PROGRAM && (kaynak == KAYNAK_WEB || kaynak == KAYNAK_BEYIN_WEB) && d.us - nabiz_us > NABIZ_US) hareket_dur(&h, &d, "telefon sustu");
        if (h.mod == MOD_PROGRAM && d.pil_v >= 0 && d.pil_v < PIL_BITTI_V) { if (!pil_dusuk) pil_dusuk = d.us; else if (d.us - pil_dusuk > 10000000) hareket_dur(&h, &d, "AA piller bitti"); }
        else pil_dusuk = 0;

        hareket_adim(&h, &d, &m);
        motor_yaz((int)m.sol, (int)m.sag, m.fren != 0);
        motor_bekci_vur();

        olay_t o;
        while (hareket_olay_al(&h, &o)) kayit_olay(&o);

        y.d = d;
        y.m = m;
        hareket_ozet(&h, &d, &y.o);
        bool kaydet = tur++ % 10 == 0;
        if (kaydet) { y.sarsinti = sarsinti; sarsinti = 0; }
        portENTER_CRITICAL(&anlik_kilit);
        anlik = y;
        portEXIT_CRITICAL(&anlik_kilit);
        if (kaydet) kayit_sur(&y);
        int s = (int)(esp_timer_get_time() - bas);
        if (h.mod != MOD_BOS && s > dongu_en_uzun_us) dongu_en_uzun_us = s;
    }
}

bool araba_komut(const char *kalip, int k, char *neden, size_t n)
{
    istek_t i = {.tur = IT_PROGRAM, .kaynak = k, .neden = neden, .neden_n = n};
    int r = kalip_coz(kalip, &i.p);
    if (r != KALIP_TAMAM) { snprintf(neden, n, "%s", kalip_hata(r)); return false; }
    static StaticSemaphore_t sb[KAYNAK_SAYISI];
    static SemaphoreHandle_t s[KAYNAK_SAYISI];
    if (!s[k]) s[k] = xSemaphoreCreateBinaryStatic(&sb[k]);     /* kaynak başına bir tane: her kaynak tek görevden çağırır */
    bool oldu = false;
    i.oldu = &oldu;
    i.bitti = s[k];
    if (k == KAYNAK_WEB || k == KAYNAK_BEYIN_WEB) araba_nabiz();
    xQueueSend(istekler, &i, portMAX_DELAY);
    xSemaphoreTake(s[k], portMAX_DELAY);
    return oldu;
}

static void istek_at(int tur, const char *metin, int sol, int sag, int ms)
{
    istek_t i = {.tur = tur, .sol = sol, .sag = sag, .ms = ms};
    if (metin) snprintf(i.metin, sizeof(i.metin), "%s", metin);
    xQueueSend(istekler, &i, pdMS_TO_TICKS(100));
}

void araba_dur(const char *neden) { istek_at(IT_DUR, neden, 0, 0, 0); }
void araba_elle(int sol, int sag, int ms) { istek_at(IT_ELLE, NULL, sol, sag, ms); }

/* ---------------------------------------------------------------- gösterge: halka, pil, seri porta olaylar */
static volatile int halka_elle_ms;       /* seri 'halka' komutu bu kadar süre gösterir */
static renk_t halka_elle_renk;

static renk_t kisik(renk_t c, int yuzde) { return (renk_t){(uint8_t)(c.r * yuzde / 100), (uint8_t)(c.g * yuzde / 100), (uint8_t)(c.b * yuzde / 100)}; }

static void gosterge(void *arg)
{
    static const renk_t SECIM[ISIK_SAYISI] = {{0, 0, 0}, {40, 40, 40}, {45, 0, 0}, {0, 40, 0}, {0, 0, 45}, {40, 28, 0}, {40, 40, 40}};
    const renk_t YESIL = {0, 22, 0}, TURUNCU = {36, 14, 0}, KIRMIZI = {45, 0, 0}, MAVI = {0, 10, 40}, MOR = {30, 0, 30};
    renk_t secili = {0, 0, 0}, p[HALKA_N];
    bool secildi = false;
    uint32_t gorulen = 0, tur = 0;
    int kirmizi = 0, mor = 0;
    for (;;) {
        anlik_t a;
        olay_kaydi_t o;
        araba_anlik(&a);
        while (gorulen < kayit_son_olay()) {
            if (!kayit_olay_al(++gorulen, &o)) continue;
            if (o.kod != OL_BASLADI && o.kod != OL_ISIK && o.kod != OL_YAPAMAM) printf("[%8.2f] %s\n", o.us / 1e6, o.metin);   /* bu üçü adım olarak da yazılır */
            if (o.kod == OL_ISIK) {
                program_t t;
                if (kalip_coz(o.metin, &t) == KALIP_TAMAM) { secili = SECIM[t.a[0].deger % ISIK_SAYISI]; secildi = t.a[0].deger != ISIK_SONDUR; }
            } else if (o.kod == OL_ENGEL) kirmizi = 8;
            else if (o.kod == OL_CARPTI || o.kod == OL_SIKISTI) kirmizi = 20;
            else if (o.kod == OL_YAPAMAM) mor = 24;
        }
        for (int i = 0; i < HALKA_N; i++) {
            renk_t c = secildi ? secili : (renk_t){0, 0, 0};
            if (a.o.mod != MOD_BOS && !secildi) c = YESIL;
            if (strstr(a.o.durum, "etraf")) { int k = (i - (int)tur + 1200) % HALKA_N; c = kisik(MAVI, k < 5 ? 100 - k * 20 : 4); }        /* dönen ışık */
            else if (strstr(a.o.durum, "dönüyor")) { int k = (strstr(a.o.durum, "sola") ? i + (int)tur : i - (int)tur + 1200) % HALKA_N; c = kisik(TURUNCU, k < 6 ? 100 : 15); }
            else if (strstr(a.o.durum, "geri")) c = TURUNCU;
            if (kirmizi && (kirmizi < 9 || kirmizi % 4 < 2)) c = KIRMIZI;
            if (mor) c = mor % 12 < 6 ? MOR : (renk_t){0, 0, 0};
            if (halka_elle_ms > 0) c = halka_elle_renk;
            p[i] = c;
        }
        halka_goster(p);
        if (kirmizi) kirmizi--;
        if (mor) mor--;
        if (halka_elle_ms > 0) halka_elle_ms = halka_elle_ms - 50;
        if (tur++ % 20 == 0) { float v = pil_olc(); pil_v = pil_v < 0 ? v : pil_v * 0.6f + v * 0.4f; }
        vTaskDelay(pdMS_TO_TICKS(50));
    }
}

/* ---------------------------------------------------------------- seri port */
static void konsol_kur(void)
{
    setvbuf(stdin, NULL, _IONBF, 0);
    setvbuf(stdout, NULL, _IONBF, 0);
    uart_driver_install(KONSOL, 1024, 4096, 0, NULL, 0);
    uart_vfs_dev_use_driver(CONFIG_ESP_CONSOLE_UART_NUM);
    uart_vfs_dev_port_set_rx_line_endings(CONFIG_ESP_CONSOLE_UART_NUM, ESP_LINE_ENDINGS_CR);
    uart_vfs_dev_port_set_tx_line_endings(CONFIG_ESP_CONSOLE_UART_NUM, ESP_LINE_ENDINGS_CRLF);
}

static void satir_oku(char *b, size_t n)
{
    size_t i = 0;
    for (;;) {
        int c = fgetc(stdin);
        if (c == EOF) { vTaskDelay(pdMS_TO_TICKS(10)); continue; }
        if (c == '\n' || c == '\r') { if (!i) continue; break; }
        if (i + 1 < n) b[i++] = (char)c;
    }
    b[i] = '\0';
}

static void yardim(void)
{
    printf("  i2c                  hattaki parçaları listele\n"
           "  duyu [sn]            bütün sensörleri canlı yaz (varsayılan 3 sn)\n"
           "  sifirla              açı sensörünün sıfır noktası (araba sabit dursun)\n"
           "  s <cümle>            beyne söyle: s iki metre ilerle sonra sağa dön\n"
           "  k <komut>            komut kalıbı: k sag 90; ileri 50 cm   |   k gez 30 sn\n"
           "  dur\n"
           "  sol|sag|iki <güç> [ms]   tekerleri tek tek dene (-100..100, en çok 3000 ms)\n"
           "  teker                sayaç: 5 sn boyunca elle çevir, kenarları say\n"
           "  halka <r> <g> <b>    halkayı 3 sn boya (0..50)\n"
           "  pil                  AA paketi\n"
           "  ayar [ad değer]      ayarları göster ya da değiştir (kalıcı); ayar ilk = hepsi başa\n"
           "  durum                bellek, görevler, döngü süresi\n");
}

static void duyu_goster(int sn)
{
    for (int i = 0; i < sn * 5; i++) {
        anlik_t a;
        araba_anlik(&a);
        const duyu_t *d = &a.d;
        printf("sol %5d mm | sağ %5d mm | anahtar %s%s%s%s | açı %7.1f (%6.1f/sn)%s | akım %5.0f mA%s | teker %lu | pil %.2f V%s | sarsıntı %.2f g%s\n", (int)d->sol_mm, (int)d->sag_mm,
               d->anahtar_var ? "" : "YOK", d->on_sol ? "SOL " : "", d->on_sag ? "SAĞ " : "", d->arka ? "ARKA" : "-", d->aci, d->aci_hizi, d->aci_var ? "" : " YOK",
               d->akim_ma, d->akim_var ? "" : " YOK", (unsigned long)teker_say(), d->pil_v, d->devrik ? " | DEVRİK" : "", duyu_bilgi.sarsinti_en, duyu_carpma_g > 0 && duyu_bilgi.sarsinti_en > duyu_carpma_g ? " ÇARPMA" : "");
        duyu_bilgi.sarsinti_en = 0;
        vTaskDelay(pdMS_TO_TICKS(200));
    }
}

static void durum_yaz(void)
{
    const duyu_bilgi_t *b = &duyu_bilgi;
    printf("iç bellek boş %u (en az %u), PSRAM boş %u\n", (unsigned)heap_caps_get_free_size(MALLOC_CAP_INTERNAL), (unsigned)heap_caps_get_minimum_free_size(MALLOC_CAP_INTERNAL),
           (unsigned)heap_caps_get_free_size(MALLOC_CAP_SPIRAM));
    printf("kontrol görevi: yığın en az %u boş, döngü en uzun %d us, I2C turu en uzun %d us, I2C hatası %lu\n", (unsigned)uxTaskGetStackHighWaterMark(kontrol_g), dongu_en_uzun_us, b->en_uzun_us,
           (unsigned long)b->hat_hatasi);
    printf("gözler: sol 0x%02X %lu ölçüm, sağ 0x%02X %lu ölçüm | anahtar 0x%02X ham 0x%02X | açı 0x%02X kimlik 0x%02X, eğim %.0f | akım 0x%02X, motor gerilimi %.2f V | teker atılan %lu | telefon %d\n",
           b->sol.adres, (unsigned long)b->sol.sayi, b->sag.adres, (unsigned long)b->sag.sayi, b->anahtar_adres, b->anahtar_ham, b->aci_adres, b->aci_kimlik, b->egim, b->akim_adres, b->gerilim_v,
           (unsigned long)teker_atilan, web_bagli());
}

static void konsol_isle(char *s)
{
    char k[16] = "", ad[24] = "";
    int x = 0, y = 0, z = 0;
    int n = sscanf(s, "%15s %d %d %d", k, &x, &y, &z);
    if (!strcmp(k, "k") && s[1] == ' ') {
        char neden[96];
        if (araba_komut(s + 2, KAYNAK_SERI, neden, sizeof(neden))) printf("başladı\n");
        else printf("olmadı: %s\n", neden);
    } else if (!strcmp(k, "s") && s[1] == ' ') {
        if (!beyin_sor(s + 2, KAYNAK_SERI)) printf("beyin yok ya da meşgul\n");
        vTaskDelay(pdMS_TO_TICKS(1500));                  /* cevap gelsin, istem araya girmesin */
    } else if (!strcmp(k, "dur")) araba_dur("dur komutu");
    else if (!strcmp(k, "i2c")) { istek_at(IT_TARA, NULL, 0, 0, 0); vTaskDelay(pdMS_TO_TICKS(400)); }
    else if (!strcmp(k, "sifirla")) { istek_at(IT_SIFIRLA, NULL, 0, 0, 0); printf("arabaya dokunma, 2 sn\n"); vTaskDelay(pdMS_TO_TICKS(2000)); printf("%s\n", duyu_bilgi.aci_hazir ? "sıfırlandı" : "OLMADI: kıpırdıyor ya da sensör yok"); }
    else if (!strcmp(k, "duyu")) duyu_goster(n >= 2 && x > 0 && x <= 60 ? x : 3);
    else if (!strcmp(k, "sol") || !strcmp(k, "sag") || !strcmp(k, "iki")) {
        if (n < 2) { printf("örnek: sol 60 1000\n"); return; }
        int ms = n >= 3 && y > 0 ? (y > 3000 ? 3000 : y) : 1000;
        araba_elle(k[1] == 'a' ? 0 : x, k[1] == 'o' ? 0 : x, ms);
        printf("%s %%%d, %d ms\n", k, x, ms);
    } else if (!strcmp(k, "teker")) {
        uint32_t b0 = teker_say(), a0 = teker_atilan;
        printf("tekeri elle bir tam tur çevir, 5 sn...\n");
        vTaskDelay(pdMS_TO_TICKS(5000));
        printf("%lu kenar (bir turda 40 beklenir), atılan %lu\n", (unsigned long)(teker_say() - b0), (unsigned long)(teker_atilan - a0));
    } else if (!strcmp(k, "halka")) { halka_elle_renk = (renk_t){(uint8_t)x, (uint8_t)y, (uint8_t)z}; halka_elle_ms = 3000; }
    else if (!strcmp(k, "pil")) printf("AA paketi %.2f V\n", pil_v);
    else if (!strcmp(k, "ayar")) {
        float v;
        if (sscanf(s, "%*s %23s %f", ad, &v) == 2) { int r = ayar_yaz(ad, v); printf("%s\n", r == 0 ? "kaydedildi" : r == -1 ? "böyle bir ayar yok" : "sınır dışı"); }
        else if (!strcmp(ad, "ilk")) { ayar_varsayilan(); printf("ayarlar başa döndü\n"); }
        else for (int i = 0; i < AYAR_N; i++) printf("  %-11s %.3f  (%.2f..%.2f)\n", AYAR[i].ad, *AYAR[i].v, AYAR[i].az, AYAR[i].cok);
    } else if (!strcmp(k, "durum")) durum_yaz();
    else if (!strcmp(k, "yardim")) yardim();
    else printf("bilinmeyen komut: %s ('yardim' yaz)\n", k);
}

void app_main(void)
{
    konsol_kur();
    esp_err_t e = nvs_flash_init();
    if (e == ESP_ERR_NVS_NO_FREE_PAGES || e == ESP_ERR_NVS_NEW_VERSION_FOUND) { nvs_flash_erase(); e = nvs_flash_init(); }
    if (e != ESP_OK) printf("HATA: NVS (%s)\n", esp_err_to_name(e));
    ayar_oku();
    kart_kur();
    kayit_kur();
    pil_v = pil_olc();
    if (hat_kur(PIN_SDA, PIN_SCL)) duyular_kur();
    duyu_aci_carpan = ay.aci_carpan;
    duyu_carpma_g = ay.carpma_g;
    hareket_kur(&h, &ay.h);
    istekler = xQueueCreate(8, sizeof(istek_t));
    xTaskCreatePinnedToCore(kontrol, "kontrol", 6144, NULL, ONCELIK_KONTROL, &kontrol_g, 1);
    xTaskCreatePinnedToCore(gosterge, "gosterge", 4096, NULL, ONCELIK_GOSTERGE, NULL, 0);
    beyin_kur();
    web_kur();
    printf("\nTEKİR ARABA hazır (Video 17). 'yardim' yaz.\n");
    char s[160];
    for (;;) {
        printf("araba> ");
        satir_oku(s, sizeof(s));
        konsol_isle(s);
    }
}
