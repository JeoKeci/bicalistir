"""Ezber kontrolü: üretilen masal, eğitimdeki Tekir masallarından kopya mı? 8 Aralık 2026.
Her örnek için:
- 5'li sözcük dizilerinin (5-gram) yüzde kaçı eğitimdeki 54 Tekir masalında birebir geçiyor;
- eğitim masallarıyla ortak en uzun sözcük dizisi (kaç sözcük).
Yüksek oran = model ezberlemiş, yeni masal yazmıyor. Ekranda "yeni masal" demeden önce bu ölçülür.
Kullanım: python -I ozgunluk.py ciktilar/tekir/ornekler.txt
"""
import json
import re
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
HERE = Path(__file__).resolve().parent
tekir = [json.loads(s)["text"] for s in open(HERE / "tekir_masallar.jsonl", encoding="utf-8")]
egitim = [m for i, m in enumerate(tekir) if i % 10 != 9]  # hazirla.py ile aynı bölme


def sozcukler(s):
    return re.findall(r"[\wçğıöşüâîûÇĞİÖŞÜ']+", s.lower())


egt_soz = [sozcukler(m) for m in egitim]
egt_5 = {tuple(w[i:i + 5]) for w in egt_soz for i in range(len(w) - 4)}


def en_uzun_ortak(w):
    en = 0
    for e in egt_soz:  # sözcük düzeyinde en uzun ortak alt dizi (dinamik programlama)
        onceki = [0] * (len(e) + 1)
        for x in w:
            simdi = [0] * (len(e) + 1)
            for j, y in enumerate(e, 1):
                if x == y:
                    simdi[j] = onceki[j - 1] + 1
                    en = max(en, simdi[j])
            onceki = simdi
    return en


satirlar = Path(sys.argv[1]).read_text(encoding="utf-8").splitlines()
blok = None
for s in satirlar:
    if s.startswith("====="):
        blok = s.strip("= ")
        print("\n" + s)
        continue
    m = re.match(r"\[(\d+)\] (.*)", s)
    if not m:
        continue
    w = sozcukler(m.group(2))
    grams = [tuple(w[i:i + 5]) for i in range(len(w) - 4)]
    oran = 100 * sum(g in egt_5 for g in grams) / max(1, len(grams))
    print(f"[{m.group(1)}] {len(w)} sözcük | 5-gram kopya %{oran:.0f} | en uzun ortak dizi {en_uzun_ortak(w)} sözcük")
