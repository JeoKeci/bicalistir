/* Sürüş kaydı: kurgudaki göstergeler (mesafe, açı, çarpma sayısı, saat) buradan yapılır.
 * PSRAM'de halka: 10 satır/sn, 30 dakika; son 256 olay. Kart kapanınca silinir, /kayit.csv ve /olay.csv ile alınır. */
#include "araba.h"
#include <math.h>
#include <stdio.h>
#include <string.h>
#include "esp_heap_caps.h"
#include "freertos/FreeRTOS.h"

#define KAYIT_N 18000
#define OLAY_KAYIT_N 256

typedef struct {
    uint32_t ms;
    int32_t aci10;
    uint32_t yol_mm;
    uint16_t sol, sag, pil_mv;
    int16_t akim;
    int8_t m_sol, m_sag;
    uint8_t bayrak, mod;
    uint16_t sarsinti;                      /* binde g */
    int16_t x, y;                           /* haritadaki yeri, cm */
} satir_t;                                  /* 32 bayt, hepsi 576 KB */

enum { BY_FREN = 1, BY_SOL = 2, BY_SAG = 4, BY_ARKA = 8, BY_DEVRIK = 16 };

const char KAYIT_BASLIK[] = "saat_ms,kart_ms,sol_mm,sag_mm,aci,yol_cm,akim_ma,pil_v,motor_sol,motor_sag,fren,on_sol,on_sag,arka,devrik,mod,sarsinti_g,x_cm,y_cm\n";

static satir_t *kayit;
static olay_kaydi_t *olaylar;
static volatile uint32_t kayit_say, olay_say;    /* şimdiye kadar yazılan */
static volatile int64_t saat_fark;               /* epoch ms - kart ms; 0 = saat bilinmiyor */
static portMUX_TYPE kilit = portMUX_INITIALIZER_UNLOCKED;

void kayit_kur(void)
{
    kayit = heap_caps_calloc(KAYIT_N, sizeof(satir_t), MALLOC_CAP_SPIRAM);
    olaylar = heap_caps_calloc(OLAY_KAYIT_N, sizeof(olay_kaydi_t), MALLOC_CAP_SPIRAM);
    if (!kayit || !olaylar) printf("UYARI: kayıt için yer ayrılamadı\n");
}

void kayit_saat(int64_t epoch_ms)
{
    extern int64_t esp_timer_get_time(void);
    int64_t f = epoch_ms - esp_timer_get_time() / 1000;
    portENTER_CRITICAL(&kilit);
    saat_fark = f;
    portEXIT_CRITICAL(&kilit);
}

static int64_t fark_al(void)
{
    portENTER_CRITICAL(&kilit);
    int64_t f = saat_fark;
    portEXIT_CRITICAL(&kilit);
    return f;
}

/* Yalnız kontrol görevi yazar; okuyan, yazılmakta olan satırı görmesin diye sayaç en son artar. */
void kayit_olay(const olay_t *o)
{
    if (!olaylar) return;
    olay_kaydi_t *k = &olaylar[olay_say % OLAY_KAYIT_N];
    k->no = olay_say + 1;
    k->us = o->us;
    k->kod = o->kod;
    memcpy(k->metin, o->metin, sizeof(k->metin));
    olay_say = olay_say + 1;
}

uint32_t kayit_son_olay(void) { return olay_say; }

bool kayit_olay_al(uint32_t no, olay_kaydi_t *o)
{
    if (!olaylar || no < 1 || no > olay_say || olay_say - no >= OLAY_KAYIT_N - 2) return false;
    *o = olaylar[(no - 1) % OLAY_KAYIT_N];
    return o->no == no;
}

static uint16_t u16(float v) { return (uint16_t)(v < 0 ? 0 : v > 65535 ? 65535 : v); }

void kayit_sur(const anlik_t *a)
{
    if (!kayit) return;
    satir_t *k = &kayit[kayit_say % KAYIT_N];
    const duyu_t *d = &a->d;
    k->ms = (uint32_t)(d->us / 1000);
    k->aci10 = (int32_t)lroundf(d->aci * 10);
    k->yol_mm = (uint32_t)(d->yol_cm * 10);
    k->sol = d->sol_mm < 0 ? 0 : u16((float)d->sol_mm);
    k->sag = d->sag_mm < 0 ? 0 : u16((float)d->sag_mm);
    k->pil_mv = u16(d->pil_v * 1000);
    k->akim = (int16_t)d->akim_ma;
    k->m_sol = (int8_t)a->m.sol;
    k->m_sag = (int8_t)a->m.sag;
    k->mod = (uint8_t)a->o.mod;
    k->sarsinti = u16(a->sarsinti * 1000);
    k->x = (int16_t)a->o.x;
    k->y = (int16_t)a->o.y;
    k->bayrak = (uint8_t)((a->m.fren ? BY_FREN : 0) | (d->on_sol ? BY_SOL : 0) | (d->on_sag ? BY_SAG : 0) | (d->arka ? BY_ARKA : 0) | (d->devrik ? BY_DEVRIK : 0));
    kayit_say = kayit_say + 1;
}

int kayit_satir_sayisi(void) { return (int)(kayit_say < KAYIT_N ? kayit_say : KAYIT_N); }

int kayit_satir(int i, char *b, size_t n)
{
    int say = kayit_satir_sayisi();
    if (!kayit || i < 0 || i >= say) return 0;
    satir_t k = kayit[(kayit_say - (uint32_t)say + (uint32_t)i) % KAYIT_N];
    int64_t f = fark_al();
    return snprintf(b, n, "%lld,%lu,%u,%u,%.1f,%.1f,%d,%.2f,%d,%d,%d,%d,%d,%d,%d,%u,%.2f,%d,%d\n", f ? (long long)(f + k.ms) : 0LL, (unsigned long)k.ms, k.sol, k.sag,
                    k.aci10 / 10.0f, k.yol_mm / 10.0f, k.akim, k.pil_mv / 1000.0f, k.m_sol, k.m_sag, !!(k.bayrak & BY_FREN), !!(k.bayrak & BY_SOL),
                    !!(k.bayrak & BY_SAG), !!(k.bayrak & BY_ARKA), !!(k.bayrak & BY_DEVRIK), k.mod, k.sarsinti / 1000.0f, k.x, k.y);
}

int kayit_olay_satir(uint32_t no, char *b, size_t n)
{
    static const char *AD[] = {"", "basladi", "adim", "sonuc", "engel", "carpti", "sikisti", "isik", "yapamam", "bitti", "durdu"};
    olay_kaydi_t o;
    if (!kayit_olay_al(no, &o)) return 0;
    int64_t f = fark_al(), ms = o.us / 1000;
    return snprintf(b, n, "%lld,%lld,%s,\"%s\"\n", f ? (long long)(f + ms) : 0LL, (long long)ms, o.kod >= 0 && o.kod <= OL_DURDU ? AD[o.kod] : "?", o.metin);
}
