/* Cümleden komuta (Video 17, 25 Aralık 2026, Claude). Dil modelinin önündeki ve arkasındaki küçük yardımcılar:
 *   1. cümle sadeleşir (kalip.c cumle_sade), birkaç söz modelin bildiği biçime çevrilir ("saat yönünde" -> "sağa", "onbeş" -> "on beş");
 *   2. uzun cümle bağlaçlardan ("sonra", "ardından", "ve" ...) bölünür, her parça modele ayrı sorulur, cevaplar birleşir;
 *   3. model yalnız cümlede geçen sayıları yazabilir.
 * Neden: v1 modeli tek ve iki işlik cümlede %99, dört işlikte %80 yapıyordu; yanlışların çoğu atlanan adım ve karışan sayıydı.
 * ESP-IDF'e bağlı değil; sınav da bilgisayarda aynı dosyayla koşulur. Tek görevden çağrılır (durumu statik). */
#pragma once
#include <stddef.h>
#include <stdint.h>
#include "llama2.h"

/* bol: cümle en az bu kadar sözse bölünür; 0 = hiç bölme.
 * bol_adim: 0 = hemen böl; n = önce bütününü sor, cevap en az n adımsa böl ve adımı çok olan cevabı al. */
typedef struct { int duzelt, sayi, bol, bol_adim; } anla_ayar_t;
extern anla_ayar_t anla_ayar;

typedef struct { int parca, token; int64_t us; } anla_t;

anla_t anla(Transformer *t, Tokenizer *tok, const char *cumle, char *komut, size_t n);
void cumle_duzelt(char *s, size_t n);                    /* sade cümle üstünde çalışır */
