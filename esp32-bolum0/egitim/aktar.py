"""Bir eğitim kaydını (adim_*.pt ya da son.pt) llama2.c v0 .bin dosyasına aktarır (çipin okuduğu biçim). 8 Aralık 2026.
Kullanım: python -I aktar.py ciktilar/tekir/adim_000100.pt ciktilar/tekir/model_adim100.bin
"""
import os
import sys
from pathlib import Path

import torch

sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, os.environ.get("LLAMA2C", "llama2.c"))  # karpathy/llama2.c klonu
from export import legacy_export  # noqa: E402
from model import ModelArgs, Transformer  # noqa: E402

HERE = Path(__file__).resolve().parent
kaynak, hedef = HERE / sys.argv[1], HERE / sys.argv[2]
ck = torch.load(kaynak, map_location="cpu")
m = Transformer(ModelArgs(**ck["model_args"]))
m.load_state_dict(ck["model"])
m.eval()
legacy_export(m, str(hedef))
print(f"{hedef} {hedef.stat().st_size:,} bayt | adım {ck['adim']} | doğrulama {ck.get('val_kayip')} | ek doğrulama {ck.get('ek_val_kayip')}")
