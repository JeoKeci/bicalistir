/* Arabadaki beyin kodunun bilgisayar denemesi (25 Aralık 2026, Claude): llama2.c + kalip.c, karttakiyle aynı dosyalar.
 * Kullanım: beyin_dene.exe model.bin tok.bin [duzelt sayi bol bol_adim] < cumleler.txt
 *   satır başına "düzeltilmiş cümle<TAB>komut<TAB>parça (token) sayısı<TAB>kaça bölündü". Dört sayı anla_ayar'dır; verilmezse karttaki hâli. */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "../main/anla.h"
#include "../main/kalip.h"
#include "../main/llama2.h"

static unsigned char *oku(const char *yol, size_t *n)
{
    FILE *f = fopen(yol, "rb");
    if (!f) { fprintf(stderr, "açılamadı: %s\n", yol); exit(1); }
    fseek(f, 0, SEEK_END); *n = (size_t)ftell(f); rewind(f);
    unsigned char *b = malloc(*n);
    if (fread(b, 1, *n, f) != *n) exit(1);
    fclose(f);
    return b;
}

int main(int argc, char **argv)
{
    size_t nm, nt;
    if (argc < 3) return 1;
    unsigned char *m = oku(argv[1], &nm), *k = oku(argv[2], &nt);
    static Transformer t;
    static Tokenizer tok;
    int r = transformer_kur(&t, m, nm);
    if (!r) r = tokenizer_kur(&tok, k, nt, t.config.vocab_size);
    if (r) { fprintf(stderr, "model kurulamadı (%d)\n", r); return 1; }
    if (argc > 6) anla_ayar = (anla_ayar_t){atoi(argv[3]), atoi(argv[4]), atoi(argv[5]), atoi(argv[6])};
    char s[600], sade[300], c[128];
    while (fgets(s, sizeof(s), stdin)) {
        s[strcspn(s, "\r\n")] = '\0';
        cumle_sade(s, sade, sizeof(sade));
        if (anla_ayar.duzelt) cumle_duzelt(sade, sizeof(sade));
        anla_t u = anla(&t, &tok, s, c, sizeof(c));
        printf("%s\t%s\t%d\t%d\n", sade, c, u.token, u.parca);
        fflush(stdout);
    }
    return 0;
}
