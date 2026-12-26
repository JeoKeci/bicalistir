#pragma once
typedef void *SemaphoreHandle_t;
#define xSemaphoreCreateBinary() ((void *)0)
#define xSemaphoreTake(s, t) ((void)(s))
#define xSemaphoreGive(s) ((void)(s))
