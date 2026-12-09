"""Türkçe 1 MB model için veri hazırlığı (Video 7, Bölüm 0, Deney 1). 8 Aralık 2026.
1) SentencePiece BPE kelime parçalayıcı, 512 parça. Ayarlar llama2.c'nin tok512'siyle aynı (tinystories.py train_vocab).
   60.000 masallık bir örnekle eğitilir.
2) Parçalayıcı llama2.c'nin .bin biçimine aktarılır (tokenizer.py export): çipteki C kodu bunu okur.
3) train/val JSONL → uint16 .bin; her masalın başında BOS (llama2.c'deki gibi).
Girdi: $TINYSTORIES_TR/{train,val}.jsonl (veri_cek.py)
Çıktı: egitim/veri/tok512_tr.model, tok512_tr.bin, train.bin, val.bin, hazirla_ozet.json
Kullanım: python -I hazirla.py
"""
import json
import os
import sys
from pathlib import Path

import numpy as np
import sentencepiece as spm

sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, os.environ.get("LLAMA2C", "llama2.c"))  # karpathy/llama2.c klonu
from tokenizer import Tokenizer  # noqa: E402

KAYNAK = Path(os.environ.get("TINYSTORIES_TR", "veri/TinyStories_Turkish"))
OUT = Path(__file__).resolve().parent / "veri"
OUT.mkdir(exist_ok=True)


def oku(ad):
    with open(KAYNAK / ad, encoding="utf-8") as f:
        for ln in f:
            yield json.loads(ln)["text"].strip()


# 1) parçalayıcı
ornek = OUT / "tok_egitim.txt"
with open(ornek, "w", encoding="utf-8") as f:
    for i, m in enumerate(oku("train.jsonl")):
        if i >= 60_000:
            break
        f.write(m + "\n")
prefix = str(OUT / "tok512_tr")
spm.SentencePieceTrainer.train(input=str(ornek), model_prefix=prefix, model_type="bpe", vocab_size=512, self_test_sample_size=0,
                               input_format="text", character_coverage=1.0, num_threads=os.cpu_count(), split_digits=True,
                               allow_whitespace_only_pieces=True, byte_fallback=True, unk_surface=r" \342\201\207 ",
                               normalization_rule_name="identity")
ornek.unlink()
# 2) llama2.c .bin
tok = Tokenizer(prefix + ".model")
tok.export()
# 3) ön işleme
ozet = {}
for ad, cikti in (("train.jsonl", "train.bin"), ("val.jsonl", "val.bin")):
    parcalar, n_masal = [], 0
    for m in oku(ad):
        parcalar.append(np.array(tok.encode(m, bos=True, eos=False), dtype=np.uint16))
        n_masal += 1
    dizi = np.concatenate(parcalar)
    dizi.tofile(OUT / cikti)
    ozet[cikti] = {"masal": n_masal, "token": int(dizi.size), "masal_basi_token": round(dizi.size / n_masal, 1)}
# 4) Tekir ek eğitim verisi (tekir_masallar.jsonl, Claude'un yazdığı 60 masal). Her 10. masal doğrulamaya (6 masal).
TEKIR = OUT / "tekir"
TEKIR.mkdir(exist_ok=True)
tekir = [json.loads(s)["text"].strip() for s in open(Path(__file__).resolve().parent / "tekir_masallar.jsonl", encoding="utf-8")]
for ad, kume in (("train.bin", [m for i, m in enumerate(tekir) if i % 10 != 9]),
                 ("val.bin", [m for i, m in enumerate(tekir) if i % 10 == 9])):
    dizi = np.concatenate([np.array(tok.encode(m, bos=True, eos=False), dtype=np.uint16) for m in kume])
    dizi.tofile(TEKIR / ad)
    ozet["tekir_" + ad] = {"masal": len(kume), "token": int(dizi.size)}
deneme = "Bir gün Tekir parka gitti. Çok mutluydu!"
ozet["ornek"] = {"metin": deneme, "parcalar": [tok.sp_model.id_to_piece(t) for t in tok.encode(deneme, bos=False, eos=False)],
                 "geri": tok.decode(tok.encode(deneme, bos=False, eos=False))}
ozet["tok512_tr.bin_bayt"] = os.path.getsize(prefix + ".bin")
(OUT / "hazirla_ozet.json").write_text(json.dumps(ozet, ensure_ascii=False, indent=1), encoding="utf-8")
print(json.dumps(ozet, ensure_ascii=False, indent=1))
