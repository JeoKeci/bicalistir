/* Dosyalar arası ortak bildirimler (Video 17, 25 Aralık 2026, Claude). */
#pragma once
#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>
#include "hareket.h"

/* Görev öncelikleri. ESP-IDF'inkiler: Wi-Fi 23 (çekirdek 0), esp_timer 22, lwIP 18, HTTP sunucusu 5. */
#define ONCELIK_KONTROL 15   /* çekirdek 1: sensörler, refleks, motorlar */
#define ONCELIK_GOSTERGE 4   /* çekirdek 0: halka, pil, seri porta olay yazma */

enum { KAYNAK_SERI, KAYNAK_WEB, KAYNAK_BEYIN, KAYNAK_BEYIN_WEB, KAYNAK_SAYISI };   /* araba_komut her kaynaktan tek görevle çağrılır */

/* ---- main.c: arabanın o anki hâli ve komutlar (her görevden çağrılabilir) */
typedef struct {
    duyu_t d;
    motor_cikti_t m;
    ozet_t o;
    float sarsinti;          /* son 100 ms'nin en sert yatay sarsıntısı, g */
} anlik_t;

void araba_anlik(anlik_t *a);
/* Komut kalıbını (kalip.h) çalıştırır. true = başladı; değilse neden doludur. */
bool araba_komut(const char *kalip, int kaynak, char *neden, size_t n);
void araba_dur(const char *neden);
void araba_elle(int sol, int sag, int ms);
void araba_nabiz(void);      /* telefondaki sayfa yaşıyor; 1,5 sn gelmezse telefondan başlayan hareket durur */

/* ---- main.c: ayarlar (NVS'te kalır) */
int ayar_yaz(const char *ad, float deger);   /* 0 tamam, -1 böyle bir ayar yok, -2 sınır dışı */
int ayar_json(char *b, size_t n);
bool ayar_varsayilan(void);

/* ---- kayit.c: olaylar ve saniyede 10 satırlık sürüş kaydı (PSRAM) */
typedef struct { uint32_t no; int64_t us; int kod; char metin[96]; } olay_kaydi_t;
void kayit_kur(void);
void kayit_olay(const olay_t *o);
uint32_t kayit_son_olay(void);
bool kayit_olay_al(uint32_t no, olay_kaydi_t *o);      /* no: 1'den başlar; düşmüşse false */
void kayit_sur(const anlik_t *a);                      /* 100 ms'de bir */
void kayit_saat(int64_t epoch_ms);                     /* telefonun saati; kayda gerçek saat yazılır */
int kayit_satir_sayisi(void);
int kayit_satir(int i, char *b, size_t n);             /* CSV satırı; i = 0 en eskisi */
int kayit_olay_satir(uint32_t no, char *b, size_t n);
extern const char KAYIT_BASLIK[];

/* ---- web.c */
void web_kur(void);
int web_bagli(void);         /* ağdaki telefon sayısı */
