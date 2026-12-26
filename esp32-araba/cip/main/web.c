/* Kartın kendi Wi-Fi'si ve sayfası (Video 17, 25 Aralık 2026, Claude).
 *   /            sayfa
 *   /d?n=1&o=N   o anki hâl (JSON); n=1 nabız, o = sayfanın gördüğü son olay
 *   /s?m=...     Türkçe cümle: beyin okur, araba yapar
 *   /k?p=...     komut kalıbını çalıştır        /dur
 *   /m?s=&g=     tuşla sürüş (400 ms sürer)     /sifirla  açı sıfırı (araba dururken)
 *   /ayar?ad=&d= ayar yaz, /ayar tek başına: hepsi (JSON)
 *   /kayit.csv, /olay.csv, /saat?ms= */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "araba.h"
#include "beyin.h"
#include "duyular.h"
#include "esp_event.h"
#include "esp_http_server.h"
#include "esp_netif.h"
#include "esp_wifi.h"

#define AG_ADI "TekirAraba"
#define AG_SIFRE "bunu-degistir" /* en az 8 harf; kendi şifreni yaz */
#define AG_KANAL 1
#define ELLE_MS 400

extern const uint8_t sayfa_bas[] asm("_binary_sayfa_html_start");
extern const uint8_t sayfa_son[] asm("_binary_sayfa_html_end");

static volatile int bagli;
int web_bagli(void) { return bagli; }

/* ---------------------------------------------------------------- yardımcılar */
static int onalti(char c) { return c >= '0' && c <= '9' ? c - '0' : c >= 'a' && c <= 'f' ? c - 'a' + 10 : c >= 'A' && c <= 'F' ? c - 'A' + 10 : -1; }

static void url_coz(char *s)
{
    char *y = s;
    for (; *s; s++, y++) {
        if (*s == '+') *y = ' ';
        else if (*s == '%' && s[1] && s[2] && onalti(s[1]) >= 0 && onalti(s[2]) >= 0) { *y = (char)(onalti(s[1]) * 16 + onalti(s[2])); s += 2; }
        else *y = *s;
    }
    *y = '\0';
}

/* Sorgudaki değeri çözülmüş hâliyle verir; yoksa false. */
static bool sorgu(httpd_req_t *r, const char *ad, char *b, size_t n)
{
    char q[720];                                  /* 200 baytlık Türkçe cümle %XX ile 600 olur */
    if (httpd_req_get_url_query_str(r, q, sizeof(q)) != ESP_OK || httpd_query_key_value(q, ad, b, n) != ESP_OK) return false;
    url_coz(b);
    return true;
}

static int sorgu_sayi(httpd_req_t *r, const char *ad, int yoksa)
{
    char b[16];
    return sorgu(r, ad, b, sizeof(b)) ? atoi(b) : yoksa;
}

static esp_err_t json(httpd_req_t *r, const char *b)
{
    httpd_resp_set_type(r, "application/json; charset=utf-8");
    httpd_resp_set_hdr(r, "Cache-Control", "no-store");
    return httpd_resp_send(r, b, HTTPD_RESP_USE_STRLEN);
}

/* ---------------------------------------------------------------- sayfalar */
static esp_err_t sayfa(httpd_req_t *r)
{
    httpd_resp_set_type(r, "text/html; charset=utf-8");
    httpd_resp_set_hdr(r, "Cache-Control", "no-store");
    return httpd_resp_send(r, (const char *)sayfa_bas, sayfa_son - sayfa_bas);
}

static esp_err_t durum(httpd_req_t *r)
{
    static char b[3000];                         /* HTTP sunucusu tek görev */
    static beyin_hal_t bh;
    anlik_t a;
    beyin_hal(&bh);
    if (sorgu_sayi(r, "n", 0)) araba_nabiz();
    uint32_t gor = (uint32_t)sorgu_sayi(r, "o", 0), son = kayit_son_olay();
    araba_anlik(&a);
    const duyu_t *d = &a.d;
    const duyu_bilgi_t *k = &duyu_bilgi;
    int u = snprintf(b, sizeof(b),
                     "{\"mod\":%d,\"durum\":\"%s\",\"neden\":\"%s\",\"prog\":\"%s\",\"adim\":%d,\"n\":%d,\"sol\":%d,\"sag\":%d,\"esik\":%d,\"hiz\":%d,\"an\":[%d,%d,%d],\"aci\":%.1f,"
                     "\"yol\":%.1f,\"akim\":%.0f,\"pil\":%.2f,\"devrik\":%d,\"m\":[%d,%d,%d],\"carpma\":%d,\"engel\":%d,\"kalan\":%.0f,\"x\":%.1f,\"y\":%.1f,"
                     "\"var\":{\"sol\":%d,\"sag\":%d,\"an\":%d,\"aci\":%d,\"acikart\":%d,\"yol\":%d,\"akim\":%d},\"olay\":[",
                     (int)a.o.mod, a.o.durum, a.o.neden, a.o.prog, (int)a.o.adim, (int)a.o.n, (int)d->sol_mm, (int)d->sag_mm, (int)a.o.esik, (int)a.o.hiz, (int)d->on_sol, (int)d->on_sag, (int)d->arka, d->aci, d->yol_cm, d->akim_ma, d->pil_v,
                     (int)d->devrik, (int)a.m.sol, (int)a.m.sag, (int)a.m.fren, (int)a.o.carpma, (int)a.o.engel, a.o.gez_kalan_sn, a.o.x, a.o.y, (int)d->sol_takili, (int)d->sag_takili, (int)d->anahtar_var, (int)d->aci_var,
                     k->aci_adres != 0, (int)d->yol_var, (int)d->akim_var);
    if (gor > son) gor = 0;                       /* kart yeniden başlamış */
    if (son - gor > 8) gor = son - 8;
    bool ilk = true;
    for (uint32_t i = gor + 1; i <= son && u < (int)sizeof(b) - 160; i++) {
        olay_kaydi_t o;
        if (!kayit_olay_al(i, &o)) continue;
        u += snprintf(b + u, sizeof(b) - (size_t)u, "%s[%lu,%d,\"%s\"]", ilk ? "" : ",", (unsigned long)o.no, o.kod, o.metin);
        ilk = false;
    }
    for (char *c = bh.cumle; *c; c++) if (*c == '"' || *c == '\\' || (unsigned char)*c < 32) *c = ' ';
    snprintf(b + u, sizeof(b) - (size_t)u, "],\"son\":%lu,\"beyin\":{\"no\":%lu,\"cumle\":\"%s\",\"komut\":\"%s\",\"neden\":\"%s\",\"ms\":%d,\"parca\":%d,\"dusunuyor\":%d}}", (unsigned long)son,
             (unsigned long)bh.no, bh.cumle, bh.komut, bh.neden, bh.ms, bh.parca, bh.dusunuyor);
    return json(r, b);
}

static esp_err_t komut(httpd_req_t *r)
{
    char p[160], neden[96], b[160];
    if (!sorgu(r, "p", p, sizeof(p))) return json(r, "{\"oldu\":false,\"neden\":\"komut yok\"}");
    bool ok = araba_komut(p, KAYNAK_WEB, neden, sizeof(neden));
    snprintf(b, sizeof(b), "{\"oldu\":%s,\"neden\":\"%s\"}", ok ? "true" : "false", neden);
    return json(r, b);
}

static esp_err_t cumle(httpd_req_t *r)
{
    char m[620];
    if (!sorgu(r, "m", m, sizeof(m))) return json(r, "{\"oldu\":false,\"neden\":\"cümle yok\"}");
    araba_nabiz();
    return json(r, beyin_sor(m, KAYNAK_WEB) ? "{\"oldu\":true}" : "{\"oldu\":false,\"neden\":\"beyin meşgul\"}");
}

static esp_err_t bos(httpd_req_t *r)
{
    httpd_resp_set_status(r, "204 No Content");
    return httpd_resp_send(r, NULL, 0);
}

static esp_err_t dur(httpd_req_t *r) { araba_dur("telefondan DUR"); return bos(r); }

static esp_err_t elle(httpd_req_t *r)
{
    araba_elle(sorgu_sayi(r, "s", 0), sorgu_sayi(r, "g", 0), ELLE_MS);
    return bos(r);
}

static esp_err_t sifirla(httpd_req_t *r)
{
    anlik_t a;
    araba_anlik(&a);
    if (a.o.mod == MOD_BOS) duyular_aci_sifirla();
    return bos(r);
}

static esp_err_t ayar(httpd_req_t *r)
{
    static char b[1400];
    char ad[24], v[16];
    if (sorgu(r, "ad", ad, sizeof(ad)) && sorgu(r, "d", v, sizeof(v))) {
        int s = ayar_yaz(ad, strtof(v, NULL));
        return json(r, s == 0 ? "{\"oldu\":true}" : s == -1 ? "{\"oldu\":false,\"neden\":\"böyle bir ayar yok\"}" : "{\"oldu\":false,\"neden\":\"sınır dışı\"}");
    }
    ayar_json(b, sizeof(b));
    return json(r, b);
}

static esp_err_t saat(httpd_req_t *r)
{
    char v[24];
    if (sorgu(r, "ms", v, sizeof(v))) kayit_saat(strtoll(v, NULL, 10));
    return bos(r);
}

static esp_err_t kayit_ver(httpd_req_t *r)
{
    static char b[2048];
    bool olay = r->user_ctx != NULL;
    httpd_resp_set_type(r, "text/csv; charset=utf-8");
    httpd_resp_set_hdr(r, "Content-Disposition", olay ? "attachment; filename=\"tekir_olay.csv\"" : "attachment; filename=\"tekir_kayit.csv\"");
    int u = snprintf(b, sizeof(b), "%s", olay ? "saat_ms,kart_ms,olay,metin\n" : KAYIT_BASLIK);
    uint32_t son = kayit_son_olay(), bas = son > 250 ? son - 250 : 0;
    int n = olay ? (int)(son - bas) : kayit_satir_sayisi();
    for (int i = 0; i < n; i++) {
        u += olay ? kayit_olay_satir(bas + (uint32_t)i + 1, b + u, sizeof(b) - (size_t)u) : kayit_satir(i, b + u, sizeof(b) - (size_t)u);
        if (u > (int)sizeof(b) - 200) { if (httpd_resp_send_chunk(r, b, u) != ESP_OK) return ESP_FAIL; u = 0; }
    }
    if (u) httpd_resp_send_chunk(r, b, u);
    return httpd_resp_send_chunk(r, NULL, 0);
}

/* ---------------------------------------------------------------- kurulum */
static void wifi_olay(void *arg, esp_event_base_t taban, int32_t kimlik, void *veri)
{
    if (kimlik == WIFI_EVENT_AP_STACONNECTED) { bagli = bagli + 1; printf("[Wi-Fi: telefon bağlandı]\n"); }
    else if (kimlik == WIFI_EVENT_AP_STADISCONNECTED) { if (bagli) bagli = bagli - 1; araba_dur("telefon ağdan çıktı"); printf("[Wi-Fi: telefon ayrıldı]\n"); }
}

void web_kur(void)
{
    ESP_ERROR_CHECK(esp_netif_init());
    ESP_ERROR_CHECK(esp_event_loop_create_default());
    esp_netif_create_default_wifi_ap();
    wifi_init_config_t cfg = WIFI_INIT_CONFIG_DEFAULT();
    ESP_ERROR_CHECK(esp_wifi_init(&cfg));
    ESP_ERROR_CHECK(esp_wifi_set_storage(WIFI_STORAGE_RAM));
    ESP_ERROR_CHECK(esp_event_handler_instance_register(WIFI_EVENT, ESP_EVENT_ANY_ID, wifi_olay, NULL, NULL));
    wifi_config_t ap;
    memset(&ap, 0, sizeof(ap));
    memcpy(ap.ap.ssid, AG_ADI, strlen(AG_ADI));
    ap.ap.ssid_len = strlen(AG_ADI);
    memcpy(ap.ap.password, AG_SIFRE, strlen(AG_SIFRE));
    ap.ap.channel = AG_KANAL;
    ap.ap.max_connection = 2;
    ap.ap.authmode = WIFI_AUTH_WPA2_PSK;
    ESP_ERROR_CHECK(esp_wifi_set_mode(WIFI_MODE_AP));
    ESP_ERROR_CHECK(esp_wifi_set_config(WIFI_IF_AP, &ap));
    ESP_ERROR_CHECK(esp_wifi_start());

    httpd_handle_t s = NULL;
    httpd_config_t c = HTTPD_DEFAULT_CONFIG();
    c.lru_purge_enable = true;
    c.max_uri_handlers = 14;
    c.stack_size = 8192;
    if (httpd_start(&s, &c) != ESP_OK) { printf("HATA: HTTP sunucusu açılamadı\n"); return; }
    const struct { const char *y; esp_err_t (*f)(httpd_req_t *); void *ctx; } U[] = {
        {"/", sayfa, NULL}, {"/d", durum, NULL}, {"/s", cumle, NULL}, {"/k", komut, NULL}, {"/dur", dur, NULL}, {"/m", elle, NULL}, {"/sifirla", sifirla, NULL}, {"/ayar", ayar, NULL},
        {"/saat", saat, NULL}, {"/kayit.csv", kayit_ver, NULL}, {"/olay.csv", kayit_ver, (void *)1}, {"/favicon.ico", bos, NULL},
    };
    for (size_t i = 0; i < sizeof(U) / sizeof(U[0]); i++) {
        httpd_uri_t u = {.uri = U[i].y, .method = HTTP_GET, .handler = U[i].f, .user_ctx = U[i].ctx};
        httpd_register_uri_handler(s, &u);
    }
    printf("Sayfa: Wi-Fi '%s', http://192.168.4.1\n", AG_ADI);
}
