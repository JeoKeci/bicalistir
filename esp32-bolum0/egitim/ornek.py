"""Kaydedilmiş adımlardan masal örneği üretir ("Türkçe öğrenme anı" ve T1). 8 Aralık 2026.
T1 ayarları (test_seti/README.md): başlangıç "Bir gün Tekir", 200 token, sıcaklık 0,8, top-p 0,9, 3 örnek.
Kullanım: python -I ornek.py ciktilar/tr260k [--tohum 7] [--adet 3]  → klasördeki her adim_*.pt için örnekler
"""
import os
import argparse
import sys
from pathlib import Path

import torch

sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, os.environ.get("LLAMA2C", "llama2.c"))  # karpathy/llama2.c klonu
from model import ModelArgs, Transformer  # noqa: E402
from tokenizer import Tokenizer  # noqa: E402

HERE = Path(__file__).resolve().parent
ap = argparse.ArgumentParser()
ap.add_argument("klasor")
ap.add_argument("--baslangic", default="Bir gün Tekir")
ap.add_argument("--token", type=int, default=200)
ap.add_argument("--adet", type=int, default=3)
ap.add_argument("--tohum", type=int, default=7)
a = ap.parse_args()
tok = Tokenizer(str(HERE / "veri" / "tok512_tr.model"))


def top_p_ornek(logits, sicaklik=0.8, p=0.9):
    olas = torch.softmax(logits / sicaklik, dim=-1)
    s, idx = torch.sort(olas, descending=True)
    kum = torch.cumsum(s, dim=-1)
    s[kum - s > p] = 0
    s /= s.sum()
    return idx[torch.multinomial(s, 1)]


cikti = []
for ck_yol in sorted((HERE / a.klasor).glob("adim_*.pt")):
    ck = torch.load(ck_yol, map_location="cpu")
    m = Transformer(ModelArgs(**ck["model_args"]))
    m.load_state_dict(ck["model"])
    m.eval()
    cikti.append(f"\n===== adım {ck['adim']} | doğrulama kaybı {ck.get('val_kayip', float('nan')):.3f}")
    for k in range(a.adet):
        torch.manual_seed(a.tohum + k)
        ids = torch.tensor([tok.encode(a.baslangic, bos=True, eos=False)])
        with torch.no_grad():
            for _ in range(a.token):
                logits = m(ids[:, -m.params.max_seq_len:])[:, -1, :]
                nxt = top_p_ornek(logits[0])
                if nxt.item() == tok.bos_id:
                    break
                ids = torch.cat([ids, nxt.view(1, 1)], dim=1)
        cikti.append(f"[{k + 1}] " + tok.decode(ids[0, 1:].tolist()).replace("\n", " / "))
metin = "\n".join(cikti)
(HERE / a.klasor / "ornekler.txt").write_text(metin, encoding="utf-8")
print(metin)
