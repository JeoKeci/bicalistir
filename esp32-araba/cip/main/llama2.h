/*
 * llama2.c (run.c) ESP-IDF uyarlaması: Video 7, Bölüm 0, Deney 1. 8 Aralık 2026.
 * Özgün kod: https://github.com/karpathy/llama2.c (run.c), MIT Lisansı, Copyright (c) 2023 Andrej Karpathy.
 * Lisans metni: ../LICENSE-llama2c
 */
#pragma once
#include <stdint.h>
#include <stddef.h>
#include <stdbool.h>

typedef struct {
    int dim, hidden_dim, n_layers, n_heads, n_kv_heads, vocab_size, seq_len;
} Config;

typedef struct {
    float *token_embedding_table, *rms_att_weight, *rms_ffn_weight;
    float *wq, *wk, *wv, *wo, *w1, *w2, *w3, *rms_final_weight, *wcls;
} TransformerWeights;

typedef struct {
    float *x, *xb, *xb2, *hb, *hb2, *q, *k, *v, *att, *logits, *key_cache, *value_cache;
} RunState;

typedef struct {
    Config config;
    TransformerWeights weights;
    RunState state;
    float *data;  /* PSRAM'deki model kopyası */
    float *rope;  /* konum x (cos, sin) */
} Transformer;

typedef struct { const char *str; int id; } TokenIndex;

typedef struct {
    char **vocab;
    float *vocab_scores;
    TokenIndex *sorted_vocab;
    int vocab_size;
    unsigned int max_token_length;
    unsigned char byte_pieces[512];
} Tokenizer;

typedef struct { float prob; int index; } ProbIndex;

typedef struct {
    int vocab_size;
    ProbIndex *probindex;
    float temperature, topp;
    unsigned long long rng_state;
} Sampler;

/* Üretilen her parça için çağrılır; false dönerse üretim durur. */
typedef bool (*parca_cb_t)(const char *parca, void *ctx);

typedef struct {
    int istem_token;     /* başlangıç metninin token sayısı (BOS dahil) */
    int uretilen;        /* üretilen yeni token sayısı */
    int64_t sure_us;     /* ilk adımdan sonraki üretim süresi (run.c gibi ilk adım sayılmaz) */
    float tok_s;
} UretimSonucu;

int  transformer_kur(Transformer *t, const uint8_t *model, size_t len);  /* 0 = tamam */
void transformer_birak(Transformer *t);
int  tokenizer_kur(Tokenizer *t, const uint8_t *veri, size_t len, int vocab_size);
void tokenizer_birak(Tokenizer *t);
void sampler_kur(Sampler *s, int vocab_size, float sicaklik, float topp, unsigned long long tohum);
void sampler_birak(Sampler *s);
void matmul_iki_cekirdek_baslat(int oncelik);  /* Video 13: işçi önceliği parametre */

/* istemden sonra en çok yeni_token kadar üretir (bağlam sınırına kadar); BOS gelirse durur. */
UretimSonucu uret(Transformer *t, Tokenizer *tok, Sampler *s, const char *istem, int yeni_token, parca_cb_t cb, void *ctx);

/* Yalnız onek(metin) != 0 olan metinleri yazar (kalip_onek). cikti her zaman geçerli bir kalıbın başıdır. */
UretimSonucu uret_kisitli(Transformer *t, Tokenizer *tok, const char *istem, int en_cok, int (*onek)(const char *), char *cikti, size_t n);
