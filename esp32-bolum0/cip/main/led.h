/* Karttaki WS2812 RGB LED (GPIO 48), 8 Aralık 2026. RMT kodu ESP-IDF örneğinden uyarlandı:
 * examples/peripherals/rmt/led_strip_simple_encoder (Unlicense OR CC0-1.0). */
#pragma once
void led_kur(int gpio);
void led_ac(void);                 /* son renkte yak (başlangıç: beyaz) */
void led_kapat(void);
void led_renk(const char *ad);     /* kirmizi, yesil, mavi, mor, beyaz → o renkte yak */
const char *led_durum(void);       /* "kapali" ya da "acik, <renk>" */
