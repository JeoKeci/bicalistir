/*
 * llama2.c (run.c) ESP-IDF uyarlaması: Video 7, Bölüm 0, Deney 1. 8 Aralık 2026.
 * Özgün kod: https://github.com/karpathy/llama2.c (run.c), MIT Lisansı, Copyright (c) 2023 Andrej Karpathy.
 * Lisans metni: ../LICENSE-llama2c
 *
 * Hesap (ileri geçiş, BPE kelime parçalayıcı, örnekleme) run.c ile aynıdır. Değişenler:
 *  - dosya + mmap yerine bellekteki model: flash bölümünden PSRAM'e kopyalanır;
 *  - büyük tamponlar (KV önbelleği) PSRAM'de, küçük tamponlar iç bellekte;
 *  - matris çarpımı iki çekirdeğe bölünür (satırların yarısı çekirdek 1'de);
 *  - basım geri çağırmayla yapılır; zaman esp_timer ile ölçülür;
 *  - safe_printf yerine UTF-8 baytları da geçiren basım (Türkçe harfler kaybolmasın).
 * 25 Aralık 2026 (Video 17): uret_kisitli() eklendi: yalnız geçerli komut kalıbına uyan parçalar seçilir.
 *  - RoPE'nin kosinüs ve sinüsleri açılışta bir kez hesaplanır, istem okunurken çıkış katmanı atlanır; sonuç aynı, süre kısa.
 */
#include "llama2.h"
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <math.h>
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"
#include "freertos/semphr.h"
#include "esp_heap_caps.h"
#include "esp_timer.h"

/* ---------------------------------------------------------------- bellek */
static void *psram_calloc(size_t n, size_t s) { return heap_caps_calloc(n, s, MALLOC_CAP_SPIRAM | MALLOC_CAP_8BIT); }
static void *ic_calloc(size_t n, size_t s)
{
    void *p = heap_caps_calloc(n, s, MALLOC_CAP_INTERNAL | MALLOC_CAP_8BIT);
    return p ? p : psram_calloc(n, s);
}

static int malloc_run_state(RunState *s, Config *p)
{
    int kv_dim = (p->dim * p->n_kv_heads) / p->n_heads;
    s->x = ic_calloc(p->dim, sizeof(float));
    s->xb = ic_calloc(p->dim, sizeof(float));
    s->xb2 = ic_calloc(p->dim, sizeof(float));
    s->hb = ic_calloc(p->hidden_dim, sizeof(float));
    s->hb2 = ic_calloc(p->hidden_dim, sizeof(float));
    s->q = ic_calloc(p->dim, sizeof(float));
    s->att = ic_calloc((size_t)p->n_heads * p->seq_len, sizeof(float));
    s->logits = ic_calloc(p->vocab_size, sizeof(float));
    s->key_cache = psram_calloc((size_t)p->n_layers * p->seq_len * kv_dim, sizeof(float));
    s->value_cache = psram_calloc((size_t)p->n_layers * p->seq_len * kv_dim, sizeof(float));
    return (s->x && s->xb && s->xb2 && s->hb && s->hb2 && s->q && s->att && s->logits && s->key_cache && s->value_cache) ? 0 : -1;
}

static void free_run_state(RunState *s)
{
    free(s->x); free(s->xb); free(s->xb2); free(s->hb); free(s->hb2); free(s->q);
    free(s->att); free(s->logits); free(s->key_cache); free(s->value_cache);
    memset(s, 0, sizeof(*s));
}

static void memory_map_weights(TransformerWeights *w, Config *p, float *ptr, int shared_weights)
{
    int head_size = p->dim / p->n_heads;
    size_t n_layers = p->n_layers;
    w->token_embedding_table = ptr; ptr += (size_t)p->vocab_size * p->dim;
    w->rms_att_weight = ptr;        ptr += n_layers * p->dim;
    w->wq = ptr;                    ptr += n_layers * p->dim * (p->n_heads * head_size);
    w->wk = ptr;                    ptr += n_layers * p->dim * (p->n_kv_heads * head_size);
    w->wv = ptr;                    ptr += n_layers * p->dim * (p->n_kv_heads * head_size);
    w->wo = ptr;                    ptr += n_layers * (p->n_heads * head_size) * p->dim;
    w->rms_ffn_weight = ptr;        ptr += n_layers * p->dim;
    w->w1 = ptr;                    ptr += n_layers * p->dim * p->hidden_dim;
    w->w2 = ptr;                    ptr += n_layers * p->hidden_dim * p->dim;
    w->w3 = ptr;                    ptr += n_layers * p->dim * p->hidden_dim;
    w->rms_final_weight = ptr;      ptr += p->dim;
    ptr += p->seq_len * head_size / 2;  /* eski freq_cis_real (RoPE artık hesaplanıyor) */
    ptr += p->seq_len * head_size / 2;  /* eski freq_cis_imag */
    w->wcls = shared_weights ? w->token_embedding_table : ptr;
}

int transformer_kur(Transformer *t, const uint8_t *model, size_t len)
{
    memset(t, 0, sizeof(*t));
    if (len < sizeof(Config)) return -1;
    memcpy(&t->config, model, sizeof(Config));
    Config *p = &t->config;
    int shared = p->vocab_size > 0;
    p->vocab_size = abs(p->vocab_size);
    if (p->dim <= 0 || p->n_heads <= 0 || p->n_layers <= 0 || p->seq_len <= 0 || p->dim % p->n_heads) return -2;
    /* dosya boyutu yapılandırmayla tutarlı mı? */
    size_t hs = p->dim / p->n_heads, kv = (size_t)p->dim * p->n_kv_heads / p->n_heads, L = p->n_layers;
    size_t n = (size_t)p->vocab_size * p->dim + L * p->dim * 2 + L * p->dim * p->dim * 2 + L * p->dim * kv * 2 +
               L * p->dim * p->hidden_dim * 3 + p->dim + p->seq_len * hs + (shared ? 0 : (size_t)p->vocab_size * p->dim);
    if (sizeof(Config) + n * sizeof(float) != len) return -3;
    t->data = heap_caps_malloc(len, MALLOC_CAP_SPIRAM | MALLOC_CAP_8BIT);
    if (!t->data) return -4;
    memcpy(t->data, model, len);
    memory_map_weights(&t->weights, p, (float *)((uint8_t *)t->data + sizeof(Config)), shared);
    if (malloc_run_state(&t->state, p)) { free(t->data); t->data = NULL; return -5; }
    int hs2 = p->dim / p->n_heads;
    t->rope = psram_calloc((size_t)p->seq_len * hs2, sizeof(float));   /* konum başına cos, sin çiftleri */
    if (!t->rope) return -6;
    for (int pos = 0; pos < p->seq_len; pos++)
        for (int i = 0; i < hs2; i += 2) {
            float val = pos * (1.0f / powf(10000.0f, i / (float)hs2));
            t->rope[pos * hs2 + i] = cosf(val);
            t->rope[pos * hs2 + i + 1] = sinf(val);
        }
    return 0;
}

void transformer_birak(Transformer *t)
{
    free_run_state(&t->state);
    free(t->data);
    free(t->rope);
    t->data = NULL;
    t->rope = NULL;
}

/* ---------------------------------------------------------------- sinir ağı blokları */
static void rmsnorm(float *o, float *x, float *weight, int size)
{
    float ss = 0.0f;
    for (int j = 0; j < size; j++) ss += x[j] * x[j];
    ss /= size;
    ss += 1e-5f;
    ss = 1.0f / sqrtf(ss);
    for (int j = 0; j < size; j++) o[j] = weight[j] * (ss * x[j]);
}

static void softmax(float *x, int size)
{
    float max_val = x[0];
    for (int i = 1; i < size; i++) if (x[i] > max_val) max_val = x[i];
    float sum = 0.0f;
    for (int i = 0; i < size; i++) { x[i] = expf(x[i] - max_val); sum += x[i]; }
    for (int i = 0; i < size; i++) x[i] /= sum;
}

static inline void matmul_satir(float *xout, const float *x, const float *w, int n, int d0, int d1)
{
    for (int i = d0; i < d1; i++) {
        const float *wr = w + (size_t)i * n;
        float val = 0.0f;
        for (int j = 0; j < n; j++) val += wr[j] * x[j];
        xout[i] = val;
    }
}

/* iki çekirdek: çekirdek 1'deki işçi satırların ikinci yarısını hesaplar */
static struct { float *xout; const float *x, *w; int n, d0, d1; } is_;
static SemaphoreHandle_t sem_basla, sem_bitti;
static bool iki_cekirdek = false;

static void matmul_isci(void *arg)
{
    for (;;) {
        xSemaphoreTake(sem_basla, portMAX_DELAY);
        matmul_satir(is_.xout, is_.x, is_.w, is_.n, is_.d0, is_.d1);
        xSemaphoreGive(sem_bitti);
    }
}

/* Video 13 (16 Aralık 2026): işçinin önceliği dışarıdan verilir. Video 7'de configMAX_PRIORITIES - 2 idi.
 * Arabada refleks görevi modelin önüne geçebilmeli; bu yüzden işçi düşük öncelikte çalışır. */
void matmul_iki_cekirdek_baslat(int oncelik)
{
    if (iki_cekirdek) return;
    sem_basla = xSemaphoreCreateBinary();
    sem_bitti = xSemaphoreCreateBinary();
    if (sem_basla && sem_bitti &&
        xTaskCreatePinnedToCore(matmul_isci, "matmul1", 4096, NULL, oncelik, NULL, 1) == pdPASS)
        iki_cekirdek = true;
}

static void matmul(float *xout, float *x, float *w, int n, int d)
{
    /* W (d,n) @ x (n,) -> xout (d,) */
    if (!iki_cekirdek || d < 16) { matmul_satir(xout, x, w, n, 0, d); return; }
    int yari = d / 2;
    is_.xout = xout; is_.x = x; is_.w = w; is_.n = n; is_.d0 = yari; is_.d1 = d;
    xSemaphoreGive(sem_basla);
    matmul_satir(xout, x, w, n, 0, yari);
    xSemaphoreTake(sem_bitti, portMAX_DELAY);
}

static float *forward(Transformer *transformer, int token, int pos, bool cikis)
{
    Config *p = &transformer->config;
    TransformerWeights *w = &transformer->weights;
    RunState *s = &transformer->state;
    float *x = s->x;
    int dim = p->dim;
    int kv_dim = (p->dim * p->n_kv_heads) / p->n_heads;
    int kv_mul = p->n_heads / p->n_kv_heads;
    int hidden_dim = p->hidden_dim;
    int head_size = dim / p->n_heads;

    memcpy(x, w->token_embedding_table + (size_t)token * dim, dim * sizeof(*x));

    for (int l = 0; l < p->n_layers; l++) {
        rmsnorm(s->xb, x, w->rms_att_weight + l * dim, dim);
        int loff = l * p->seq_len * kv_dim;
        s->k = s->key_cache + loff + pos * kv_dim;
        s->v = s->value_cache + loff + pos * kv_dim;

        matmul(s->q, s->xb, w->wq + (size_t)l * dim * dim, dim, dim);
        matmul(s->k, s->xb, w->wk + (size_t)l * dim * kv_dim, dim, kv_dim);
        matmul(s->v, s->xb, w->wv + (size_t)l * dim * kv_dim, dim, kv_dim);

        /* RoPE */
        const float *rope = transformer->rope + (size_t)pos * head_size;
        for (int i = 0; i < dim; i += 2) {
            float fcr = rope[i % head_size], fci = rope[i % head_size + 1];
            int rotn = i < kv_dim ? 2 : 1;
            for (int v = 0; v < rotn; v++) {
                float *vec = v == 0 ? s->q : s->k;
                float v0 = vec[i], v1 = vec[i + 1];
                vec[i] = v0 * fcr - v1 * fci;
                vec[i + 1] = v0 * fci + v1 * fcr;
            }
        }

        /* çok başlı dikkat */
        for (int h = 0; h < p->n_heads; h++) {
            float *q = s->q + h * head_size;
            float *att = s->att + h * p->seq_len;
            for (int t = 0; t <= pos; t++) {
                float *k = s->key_cache + loff + t * kv_dim + (h / kv_mul) * head_size;
                float score = 0.0f;
                for (int i = 0; i < head_size; i++) score += q[i] * k[i];
                att[t] = score / sqrtf(head_size);
            }
            softmax(att, pos + 1);
            float *xb = s->xb + h * head_size;
            memset(xb, 0, head_size * sizeof(float));
            for (int t = 0; t <= pos; t++) {
                float *v = s->value_cache + loff + t * kv_dim + (h / kv_mul) * head_size;
                float a = att[t];
                for (int i = 0; i < head_size; i++) xb[i] += a * v[i];
            }
        }

        matmul(s->xb2, s->xb, w->wo + (size_t)l * dim * dim, dim, dim);
        for (int i = 0; i < dim; i++) x[i] += s->xb2[i];

        rmsnorm(s->xb, x, w->rms_ffn_weight + l * dim, dim);
        matmul(s->hb, s->xb, w->w1 + (size_t)l * dim * hidden_dim, dim, hidden_dim);
        matmul(s->hb2, s->xb, w->w3 + (size_t)l * dim * hidden_dim, dim, hidden_dim);
        for (int i = 0; i < hidden_dim; i++) {
            float val = s->hb[i];
            val *= (1.0f / (1.0f + expf(-val)));  /* SiLU */
            s->hb[i] = val * s->hb2[i];
        }
        matmul(s->xb, s->hb, w->w2 + (size_t)l * dim * hidden_dim, hidden_dim, dim);
        for (int i = 0; i < dim; i++) x[i] += s->xb[i];
    }
    if (!cikis) return NULL;
    rmsnorm(x, x, w->rms_final_weight, dim);
    matmul(s->logits, x, w->wcls, p->dim, p->vocab_size);
    return s->logits;
}

/* ---------------------------------------------------------------- BPE kelime parçalayıcı */
static int compare_tokens(const void *a, const void *b) { return strcmp(((TokenIndex *)a)->str, ((TokenIndex *)b)->str); }

int tokenizer_kur(Tokenizer *t, const uint8_t *veri, size_t len, int vocab_size)
{
    memset(t, 0, sizeof(*t));
    t->vocab_size = vocab_size;
    t->vocab = calloc(vocab_size, sizeof(char *));
    t->vocab_scores = calloc(vocab_size, sizeof(float));
    if (!t->vocab || !t->vocab_scores) return -1;
    for (int i = 0; i < 256; i++) { t->byte_pieces[i * 2] = (unsigned char)i; t->byte_pieces[i * 2 + 1] = '\0'; }
    size_t o = 0;
    if (len < 4) return -2;
    memcpy(&t->max_token_length, veri, 4); o = 4;
    for (int i = 0; i < vocab_size; i++) {
        int l;
        if (o + 8 > len) return -3;
        memcpy(t->vocab_scores + i, veri + o, 4); o += 4;
        memcpy(&l, veri + o, 4); o += 4;
        if (l < 0 || o + (size_t)l > len) return -4;
        t->vocab[i] = malloc(l + 1);
        if (!t->vocab[i]) return -5;
        memcpy(t->vocab[i], veri + o, l); o += l;
        t->vocab[i][l] = '\0';
    }
    t->sorted_vocab = malloc(vocab_size * sizeof(TokenIndex));
    if (!t->sorted_vocab) return -6;
    for (int i = 0; i < vocab_size; i++) { t->sorted_vocab[i].str = t->vocab[i]; t->sorted_vocab[i].id = i; }
    qsort(t->sorted_vocab, vocab_size, sizeof(TokenIndex), compare_tokens);
    return 0;
}

void tokenizer_birak(Tokenizer *t)
{
    if (t->vocab) for (int i = 0; i < t->vocab_size; i++) free(t->vocab[i]);
    free(t->vocab); free(t->vocab_scores); free(t->sorted_vocab);
    memset(t, 0, sizeof(*t));
}

static const char *decode(Tokenizer *t, int prev_token, int token)
{
    const char *piece = t->vocab[token];
    if (prev_token == 1 && piece[0] == ' ') piece++;
    unsigned char byte_val;
    if (sscanf(piece, "<0x%02hhX>", &byte_val) == 1) piece = (char *)t->byte_pieces + byte_val * 2;
    return piece;
}

static int str_lookup(const char *str, TokenIndex *sorted_vocab, int vocab_size)
{
    TokenIndex tok = {.str = str};
    TokenIndex *res = bsearch(&tok, sorted_vocab, vocab_size, sizeof(TokenIndex), compare_tokens);
    return res != NULL ? res->id : -1;
}

static void encode(Tokenizer *t, const char *text, int8_t bos, int8_t eos, int *tokens, int *n_tokens)
{
    char *str_buffer = malloc((t->max_token_length * 2 + 1 + 2) * sizeof(char));
    size_t str_len = 0;
    *n_tokens = 0;
    if (bos) tokens[(*n_tokens)++] = 1;
    if (text[0] != '\0') {
        int dummy_prefix = str_lookup(" ", t->sorted_vocab, t->vocab_size);
        tokens[(*n_tokens)++] = dummy_prefix;
    }
    for (const char *c = text; *c != '\0'; c++) {
        if ((*c & 0xC0) != 0x80) str_len = 0;
        str_buffer[str_len++] = *c;
        str_buffer[str_len] = '\0';
        if ((*(c + 1) & 0xC0) == 0x80 && str_len < 4) continue;
        int id = str_lookup(str_buffer, t->sorted_vocab, t->vocab_size);
        if (id != -1) {
            tokens[(*n_tokens)++] = id;
        } else {
            for (int i = 0; i < (int)str_len; i++) tokens[(*n_tokens)++] = (unsigned char)str_buffer[i] + 3;
        }
        str_len = 0;
    }
    while (1) {
        float best_score = -1e10;
        int best_id = -1, best_idx = -1;
        for (int i = 0; i < (*n_tokens - 1); i++) {
            sprintf(str_buffer, "%s%s", t->vocab[tokens[i]], t->vocab[tokens[i + 1]]);
            int id = str_lookup(str_buffer, t->sorted_vocab, t->vocab_size);
            if (id != -1 && t->vocab_scores[id] > best_score) { best_score = t->vocab_scores[id]; best_id = id; best_idx = i; }
        }
        if (best_idx == -1) break;
        tokens[best_idx] = best_id;
        for (int i = best_idx + 1; i < (*n_tokens - 1); i++) tokens[i] = tokens[i + 1];
        (*n_tokens)--;
    }
    if (eos) tokens[(*n_tokens)++] = 2;
    free(str_buffer);
}

/* ---------------------------------------------------------------- örnekleyici */
static int sample_argmax(float *probabilities, int n)
{
    int max_i = 0;
    float max_p = probabilities[0];
    for (int i = 1; i < n; i++) if (probabilities[i] > max_p) { max_i = i; max_p = probabilities[i]; }
    return max_i;
}

static int sample_mult(float *probabilities, int n, float coin)
{
    float cdf = 0.0f;
    for (int i = 0; i < n; i++) { cdf += probabilities[i]; if (coin < cdf) return i; }
    return n - 1;
}

static int compare_prob(const void *a, const void *b)
{
    const ProbIndex *a_ = a, *b_ = b;
    if (a_->prob > b_->prob) return -1;
    if (a_->prob < b_->prob) return 1;
    return 0;
}

static int sample_topp(float *probabilities, int n, float topp, ProbIndex *probindex, float coin)
{
    int n0 = 0;
    const float cutoff = (1.0f - topp) / (n - 1);
    for (int i = 0; i < n; i++) if (probabilities[i] >= cutoff) { probindex[n0].index = i; probindex[n0].prob = probabilities[i]; n0++; }
    qsort(probindex, n0, sizeof(ProbIndex), compare_prob);
    float cumulative_prob = 0.0f;
    int last_idx = n0 - 1;
    for (int i = 0; i < n0; i++) {
        cumulative_prob += probindex[i].prob;
        if (cumulative_prob > topp) { last_idx = i; break; }
    }
    float r = coin * cumulative_prob, cdf = 0.0f;
    for (int i = 0; i <= last_idx; i++) { cdf += probindex[i].prob; if (r < cdf) return probindex[i].index; }
    return probindex[last_idx].index;
}

void sampler_kur(Sampler *s, int vocab_size, float sicaklik, float topp, unsigned long long tohum)
{
    s->vocab_size = vocab_size;
    s->temperature = sicaklik;
    s->topp = topp;
    s->rng_state = tohum ? tohum : 1;
    s->probindex = malloc(vocab_size * sizeof(ProbIndex));
}

void sampler_birak(Sampler *s) { free(s->probindex); s->probindex = NULL; }

static unsigned int random_u32(unsigned long long *state)
{
    *state ^= *state >> 12;
    *state ^= *state << 25;
    *state ^= *state >> 27;
    return (*state * 0x2545F4914F6CDD1Dull) >> 32;
}
static float random_f32(unsigned long long *state) { return (random_u32(state) >> 8) / 16777216.0f; }

static int sample(Sampler *sampler, float *logits)
{
    if (sampler->temperature == 0.0f) return sample_argmax(logits, sampler->vocab_size);
    for (int q = 0; q < sampler->vocab_size; q++) logits[q] /= sampler->temperature;
    softmax(logits, sampler->vocab_size);
    float coin = random_f32(&sampler->rng_state);
    if (sampler->topp <= 0 || sampler->topp >= 1) return sample_mult(logits, sampler->vocab_size, coin);
    return sample_topp(logits, sampler->vocab_size, sampler->topp, sampler->probindex, coin);
}

/* ---------------------------------------------------------------- üretim döngüsü */
UretimSonucu uret(Transformer *t, Tokenizer *tok, Sampler *s, const char *istem, int yeni_token, parca_cb_t cb, void *ctx)
{
    UretimSonucu r = {0};
    if (!istem) istem = "";
    int *istem_tok = malloc((strlen(istem) + 3) * sizeof(int));
    int n_istem = 0;
    encode(tok, istem, 1, 0, istem_tok, &n_istem);
    r.istem_token = n_istem;
    int adim = n_istem - 1 + yeni_token;          /* run.c'deki 'steps': istem + yeni tokenler */
    if (adim > t->config.seq_len) adim = t->config.seq_len;
    int64_t bas = 0;
    int token = istem_tok[0], pos = 0, next;
    while (pos < adim) {
        float *logits = forward(t, token, pos, pos >= n_istem - 1);
        if (pos < n_istem - 1) {
            next = istem_tok[pos + 1];
        } else {
            next = sample(s, logits);
            r.uretilen++;
        }
        pos++;
        if (next == 1) break;                     /* BOS: dizinin sonu */
        const char *parca = decode(tok, token, next);
        token = next;
        if (bas == 0) bas = esp_timer_get_time(); /* run.c gibi ilk adım ölçüme girmez */
        if (cb && !cb(parca, ctx)) break;
    }
    if (pos > 1 && bas) {
        r.sure_us = esp_timer_get_time() - bas;
        r.tok_s = r.sure_us > 0 ? (pos - 1) / (r.sure_us / 1e6f) : 0;
    }
    free(istem_tok);
    return r;
}

/* ---------------------------------------------------------------- kısıtlı üretim
 * Her adımda en olası parçadan başlayarak, eklendiğinde metin hâlâ geçerli bir kalıbın başı olan ilk parça seçilir.
 * onek(metin): 0 geçersiz, 1 yarım, 2 tam. Bitiş (BOS) yalnız metin tamken seçilebilir. */
UretimSonucu uret_kisitli(Transformer *t, Tokenizer *tok, const char *istem, int en_cok, int (*onek)(const char *), char *cikti, size_t n)
{
    UretimSonucu r = {0};
    int *it = malloc((strlen(istem) + 3) * sizeof(int)), ni = 0;
    size_t u = 0;
    cikti[0] = '\0';
    if (!it) return r;
    encode(tok, istem, 1, 0, it, &ni);
    r.istem_token = ni;
    int64_t bas = esp_timer_get_time();
    int token = it[0], vocab = t->config.vocab_size;
    for (int pos = 0; pos < ni - 1 + en_cok && pos < t->config.seq_len; pos++) {
        bool uretiyor = pos >= ni - 1;
        float *lo = forward(t, token, pos, uretiyor);
        if (!uretiyor) { token = it[pos + 1]; continue; }
        int sec = -1;
        for (int k = 0; k < vocab && sec < 0; k++) {
            int e = sample_argmax(lo, vocab);
            if (lo[e] <= -1e30f) break;
            if (e == 1) { if (onek(cikti) == 2) sec = 1; }
            else if (e > 2) {
                const char *p = decode(tok, token, e);
                if (!u && *p == ' ') p++;
                size_t l = strlen(p);
                if (l && u + l < n) {
                    memcpy(cikti + u, p, l + 1);
                    if (onek(cikti)) { u += l; sec = e; }
                    else cikti[u] = '\0';
                }
            }
            if (sec < 0) lo[e] = -1e31f;
        }
        r.uretilen++;
        if (sec < 0 || sec == 1) break;
        token = sec;
    }
    r.sure_us = esp_timer_get_time() - bas;
    r.tok_s = r.sure_us > 0 ? (ni + r.uretilen) / (r.sure_us / 1e6f) : 0;
    free(it);
    return r;
}
