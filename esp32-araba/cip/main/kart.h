/* Kartın kendi donanımı: motorlar, ışık halkası, pil ölçümü, teker sayacı (Video 17, 25 Aralık 2026, Claude).
 * Bağlantılar README'deki tabloda. */
#pragma once
#include <stdbool.h>
#include <stdint.h>

#define PIN_SDA 3        /* 25 Aralık 2026'ya kadar 1'di. Kart iki breadboard'un arasına oturunca 1 havada kalıyor; 3, sensörlerin yanındaki sırada boştaki bacak.
                          * 3 bir açılış bacağı: yalnız JTAG kaynağını seçer, arabada JTAG kullanılmıyor */
#define PIN_SCL 14
#define PIN_TEKER 39     /* teker sayacı HC-020K; 5 V çıkışı 10K + 20K ile bölünür */
#define HALKA_N 12

void kart_kur(void);

/* motorlar: güç -100..100, artı = ileri; fren = iki motorun uçları kısa devre */
void motor_yaz(int sol, int sag, bool fren);
void motor_bekci_vur(void);               /* kontrol görevi her turda çağırır; 150 ms susarsa motorlar kapanır */

/* teker sayacı: dişlerin toplam sayısı, yönsüz */
uint32_t teker_say(void);
extern volatile uint32_t teker_atilan;     /* 2 ms'den sık geldiği için sayılmayan kenar (titreme) */

/* AA paketinin gerilimi (V); -1 = ölçülemedi */
float pil_olc(void);

/* halka: her LED ayrı; bileşen başına en çok 50/255 (5 V hattı 18650 kasasından) */
typedef struct { uint8_t r, g, b; } renk_t;
void halka_goster(const renk_t *p);        /* HALKA_N tane */
