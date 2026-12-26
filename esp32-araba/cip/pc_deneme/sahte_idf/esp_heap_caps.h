/* Bilgisayarda derlemek için: ESP-IDF'in bellek çağrıları düz malloc olur. */
#pragma once
#include <stdlib.h>
#define MALLOC_CAP_SPIRAM 0
#define MALLOC_CAP_8BIT 0
#define MALLOC_CAP_INTERNAL 0
#define heap_caps_calloc(n, s, c) calloc(n, s)
#define heap_caps_malloc(n, c) malloc(n)
