"""Türkçe 1 MB modelleri eğitir (llama2.c model.py; Karpathy'nin stories260K ayarları). 8 Aralık 2026.
Model: dim 64, 5 katman, 8 baş (4 KV), sözlük 512, bağlam 512, dropout 0,05 → ~260 bin parametre.
"Türkçe öğrenme anı" için belirli adımlarda kayıt alınır (--kayit) ve son model llama2.c v0 .bin'e aktarılır.
Windows'ta torch.compile yok; fp32 eğitim (GTX 1660 Ti'de bf16 yok, model küçük).
Kullanım (videodaki modellerin gerçek ayarları, her koşunun ozet.json'undan):
  python -I egit.py --adim 20000 --deger_her 1000 --cikti ciktilar/tr260k               (masal_tr, sıfırdan, ~3 saat)
  python -I egit.py --adim 600 --baslangic ciktilar/tr260k/son.pt --ek_veri veri/tekir --ek_oran 0.25 \
         --lr 3e-4 --isinma 50 --kayit 0,25,50,100,150,200,300,400 --deger_her 25 --cikti ciktilar/tekir
         (Tekir ek eğitimi; çipteki tekir.bin 50. adımdır: aktar.py ciktilar/tekir/adim_000050.pt ...)
  python -I egit.py --adim 4000 --veri veri_evkomut --isinma 200 --kayit 0,500,1000,2000,3000 --deger_her 500 \
         --cikti ciktilar/evkomut_v2                                                      (evkomut)
--ek_veri: yığının --ek_oran kadarı bu klasörün train.bin'inden gelir (ek eğitimde genel Türkçe unutulmasın diye).
"""
import os
import argparse
from contextlib import nullcontext
import json
import math
import sys
import time
from pathlib import Path

import numpy as np
import torch

sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, os.environ.get("LLAMA2C", "llama2.c"))  # karpathy/llama2.c klonu
from model import ModelArgs, Transformer  # noqa: E402
from export import legacy_export  # noqa: E402

HERE = Path(__file__).resolve().parent
ap = argparse.ArgumentParser()
ap.add_argument("--adim", type=int, default=30000)
ap.add_argument("--veri", default="veri")
ap.add_argument("--ek_veri", default=None)
ap.add_argument("--ek_oran", type=float, default=0.25)
ap.add_argument("--cikti", default="ciktilar/tr260k")
ap.add_argument("--baslangic", default=None)
ap.add_argument("--lr", type=float, default=1e-3)
ap.add_argument("--yigin", type=int, default=128)
ap.add_argument("--isinma", type=int, default=1000)
ap.add_argument("--sozluk", type=int, default=512)
ap.add_argument("--kayit", default="0,100,300,1000,3000,10000")
ap.add_argument("--deger_her", type=int, default=2000)
ap.add_argument("--tohum", type=int, default=1337)
ap.add_argument("--fp16", action="store_true", help="karışık hassasiyet (autocast fp16 + GradScaler)")
a = ap.parse_args()
torch.manual_seed(a.tohum)
np.random.seed(a.tohum)
dev = "cuda" if torch.cuda.is_available() else "cpu"
VERI, OUT = HERE / a.veri, HERE / a.cikti
OUT.mkdir(parents=True, exist_ok=True)
L = 512
KAYIT_ADIMLARI = {int(x) for x in a.kayit.split(",") if x} | {a.adim}

args = ModelArgs(dim=64, n_layers=5, n_heads=8, n_kv_heads=4, vocab_size=a.sozluk, multiple_of=4, max_seq_len=L, dropout=0.05)
model = Transformer(args).to(dev)
if a.baslangic:
    ck = torch.load(HERE / a.baslangic, map_location=dev)
    model.load_state_dict(ck["model"])
n_param = sum(p.numel() for p in model.parameters())
opt = model.configure_optimizers(0.01, a.lr, (0.9, 0.99), "cuda" if dev == "cuda" else "cpu")
tr = np.memmap(VERI / "train.bin", dtype=np.uint16, mode="r")
va = np.memmap(VERI / "val.bin", dtype=np.uint16, mode="r")
ek_tr = np.memmap(HERE / a.ek_veri / "train.bin", dtype=np.uint16, mode="r") if a.ek_veri else None
ek_va = np.memmap(HERE / a.ek_veri / "val.bin", dtype=np.uint16, mode="r") if a.ek_veri else None
n_ek = round(a.yigin * a.ek_oran) if a.ek_veri else 0
baglam = torch.autocast("cuda", dtype=torch.float16) if a.fp16 else nullcontext()
olcek = torch.amp.GradScaler("cuda", enabled=a.fp16)


def parca(d, b):
    ix = np.random.randint(0, len(d) - L - 1, size=b)
    x = np.stack([d[i:i + L].astype(np.int64) for i in ix])
    y = np.stack([d[i + 1:i + 1 + L].astype(np.int64) for i in ix])
    return x, y


def yigin(d, b, ek=None, nek=0):
    x, y = parca(d, b - nek)
    if nek:
        xe, ye = parca(ek, nek)
        x, y = np.concatenate([x, xe]), np.concatenate([y, ye])
    return torch.from_numpy(x).to(dev, non_blocking=True), torch.from_numpy(y).to(dev, non_blocking=True)


@torch.no_grad()
def degerlendir(d, n=50):
    model.eval()
    k = []
    for _ in range(n):
        x, y = yigin(d, 64)
        with baglam:
            model(x, y)
        k.append(model.last_loss.item())
    model.train()
    return float(np.mean(k))


def lr_ada(i):
    if i < a.isinma:
        return a.lr * (i + 1) / a.isinma
    p = (i - a.isinma) / max(1, a.adim - a.isinma)
    return a.lr * 0.1 + 0.5 * (1 + math.cos(math.pi * min(1.0, p))) * (a.lr - a.lr * 0.1)


def kaydet(i, kayip, ek_kayip):
    torch.save({"model": model.state_dict(), "model_args": vars(args), "adim": i, "val_kayip": kayip, "ek_val_kayip": ek_kayip},
               OUT / f"adim_{i:06d}.pt")


log = open(OUT / "egitim_log.txt", "a", encoding="utf-8")
print(f"parametre {n_param:,} | cihaz {dev} | eğitim token {len(tr):,} | doğrulama token {len(va):,} | "
      f"ek veri {a.ek_veri} ({n_ek}/{a.yigin} satır) | ayarlar {vars(a)}", file=log, flush=True)
print(f"parametre {n_param:,} | cihaz {dev} | eğitim token {len(tr):,}", flush=True)
gecmis = []
t0 = time.time()
for i in range(a.adim + 1):
    if i in KAYIT_ADIMLARI or i % a.deger_her == 0:
        vk = degerlendir(va)
        ek_vk = degerlendir(ek_va, 20) if a.ek_veri else None
        satir = f"adım {i:6d} | doğrulama kaybı {vk:.4f}" + (f" | ek doğrulama {ek_vk:.4f}" if ek_vk else "") + \
                f" | {time.time() - t0:7.0f} sn"
        print(satir, flush=True)
        print(satir, file=log, flush=True)
        gecmis.append({"adim": i, "val": round(vk, 4), "ek_val": round(ek_vk, 4) if ek_vk else None, "sn": round(time.time() - t0)})
        if i in KAYIT_ADIMLARI:
            kaydet(i, vk, ek_vk)
    if i == a.adim:
        break
    for g in opt.param_groups:
        g["lr"] = lr_ada(i)
    x, y = yigin(tr, a.yigin, ek_tr, n_ek)
    with baglam:
        model(x, y)
        loss = model.last_loss
    opt.zero_grad(set_to_none=True)
    olcek.scale(loss).backward()
    olcek.unscale_(opt)
    torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
    olcek.step(opt)
    olcek.update()
    if i == 50:
        hiz = (time.time() - t0) / 51
        print(f"hız ~{hiz:.3f} sn/adım → {a.adim} adım ~{hiz * a.adim / 60:.0f} dk", flush=True)
model.eval()
torch.save({"model": model.state_dict(), "model_args": vars(args), "adim": a.adim}, OUT / "son.pt")
legacy_export(model.cpu(), str(OUT / "model.bin"))
print("bitti:", OUT / "model.bin", (OUT / "model.bin").stat().st_size, "bayt", flush=True)
json.dump({"parametre": n_param, "adim": a.adim, "sure_sn": round(time.time() - t0), "ayarlar": vars(a), "gecmis": gecmis},
          open(OUT / "ozet.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
