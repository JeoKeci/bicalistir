"""evkomut modeline serbest cümle sorar (ölçüm değil; çekim için yanılma/başarı anı bulmak). 8 Aralık 2026.
Bilgisayardaki çıktı çiple birebir aynıdır (zor küme 40/40, T2 20/20 aynı).
Kullanım: python -I serbest_dene.py "cümle 1" "cümle 2" ...   [--model ciktilar/evkomut_v2/son.pt]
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
ap.add_argument("cumleler", nargs="+")
ap.add_argument("--model", default="ciktilar/evkomut_v2/son.pt")
ap.add_argument("--veri", default="veri_evkomut")
a = ap.parse_args()
tok = Tokenizer(str(HERE / a.veri / "tok512_ev.model"))
ck = torch.load(HERE / a.model, map_location="cpu")
m = Transformer(ModelArgs(**ck["model_args"]))
m.load_state_dict(ck["model"])
m.eval()
with torch.no_grad():
    for c in a.cumleler:
        ids = torch.tensor([tok.encode(f"{c} =>", bos=True, eos=False)])
        bas = ids.shape[1]
        for _ in range(48):
            nxt = m(ids)[:, -1, :].argmax(-1)
            if nxt.item() == tok.bos_id:
                break
            ids = torch.cat([ids, nxt[:, None]], dim=1)
            if "}" in tok.decode(ids[0, bas:].tolist()):
                break
        print(f"{c}  →  {tok.decode(ids[0, bas:].tolist()).strip()}")
