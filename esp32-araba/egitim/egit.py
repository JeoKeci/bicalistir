"""Araba komut modelini eğitir (Video 17, 25 Aralık 2026, Claude). llama2.c model.py; Video 7'deki 1 MB'lık boyut:
dim 64, 5 katman, 8 baş (4 KV), sözlük 512, ~260 bin parametre.
Video 7'den farkı: her örnek ayrı satır (birleştirilmiş akış yok), kayıp asıl olarak komut kısmından gelir (cümlenin kendisi 0,05 ağırlıkla),
türler sabit oranla seçilir. Değerlendirme: üretilen komut doğru cevapla birebir aynı mı (açgözlü, kısıtsız).
Kullanım: python -X utf8 -u egit.py --dakika 40 --cikti ciktilar/v1"""
import argparse
import json
import math
import sys
import time
from collections import defaultdict
from pathlib import Path

import numpy as np
import torch
import torch.nn.functional as F

sys.stdout.reconfigure(encoding="utf-8")
HERE = Path(__file__).resolve().parent
sys.path.insert(0, r"../llama2.c")
from export import legacy_export  # noqa: E402
from model import ModelArgs, Transformer  # noqa: E402
from tokenizer import Tokenizer  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("--dakika", type=float, default=40)
ap.add_argument("--adim", type=int, default=0, help="0: süreye göre seçilir")
ap.add_argument("--cikti", default="ciktilar/v1")
ap.add_argument("--veri", default="veri")
ap.add_argument("--yigin", type=int, default=1024)
ap.add_argument("--lr", type=float, default=2e-3)
ap.add_argument("--dropout", type=float, default=0.03)
ap.add_argument("--giris_agirlik", type=float, default=0.05)
ap.add_argument("--deger_sn", type=float, default=240)
ap.add_argument("--tohum", type=int, default=1337)
ap.add_argument("--uzun", action="store_true", help="üç ve dört adımlı cümlelerin payını artırır; ağırlıkların kayan ortalamasını da kaydeder (ema.pt)")
a = ap.parse_args()
torch.manual_seed(a.tohum); rng = np.random.default_rng(a.tohum); dev = "cuda"
OUT = HERE / a.cikti; OUT.mkdir(parents=True, exist_ok=True)
V = np.load(HERE / a.veri / "veri.npz"); X = torch.from_numpy(V["egt"].astype(np.int16)).to(dev); BAS = torch.from_numpy(V["egt_bas"].astype(np.int64)).to(dev); SON = V["egt_son"].astype(np.int64); SONT = torch.from_numpy(SON).to(dev)
TUR = V["egt_tur"]; ORAN = np.array([.30, .36, .19, .15]); TURDE = [np.flatnonzero(TUR == t) for t in range(4)]
tok = Tokenizer(str(HERE / a.veri / "tok512.model"))
if a.uzun:                                                   # 25 Aralık 04:45: v1 dört adımlı cümlelerde %80'de kaldı
    AYRAC = np.array([tok.sp_model.id_to_piece(i).count(";") for i in range(512)], np.uint8); ADIM = 1 + AYRAC[V["egt"]].sum(1)
    TURDE = [np.flatnonzero(TUR == 0), np.flatnonzero((TUR == 1) & (ADIM <= 2)), np.flatnonzero((TUR == 1) & (ADIM == 3)), np.flatnonzero((TUR == 1) & (ADIM >= 4)), np.flatnonzero(TUR == 2), np.flatnonzero(TUR == 3)]
    ORAN = np.array([.24, .13, .15, .20, .17, .11]); print("grup büyüklükleri", [len(t) for t in TURDE])
args = ModelArgs(dim=64, n_layers=5, n_heads=8, n_kv_heads=4, vocab_size=512, multiple_of=4, max_seq_len=192, dropout=a.dropout)
model = Transformer(args).to(dev); n_par = sum(p.numel() for p in model.parameters())
opt = model.configure_optimizers(0.01, a.lr, (0.9, 0.99), "cuda")
log = open(OUT / "egitim_log.txt", "a", encoding="utf-8")


def yaz(s): print(s, flush=True); print(s, file=log, flush=True)


def gelistirme():
    G = [q.split(" => ") for q in (HERE / a.veri / "gelistirme.txt").read_text(encoding="utf-8").splitlines()][:1200]
    from uret import sade
    E = [q.split("|") for q in (HERE / "elle_gelistirme.txt").read_text(encoding="utf-8").splitlines() if q and not q.startswith("#")]
    ay = HERE / a.veri / "ayrik.txt"; AY = [q.split("|") for q in ay.read_text(encoding="utf-8").splitlines()] if ay.exists() else []
    return G, [(t, sade(s), h) for t, s, h in E], AY


@torch.no_grad()
def coz(cumleler, en_cok=44):
    model.eval(); grup = defaultdict(list); cik = [""] * len(cumleler)
    for i, s in enumerate(cumleler): grup[len(tok.encode(f"{s} =>", bos=True, eos=False))].append(i)
    for ix in grup.values():
        ids = torch.tensor([tok.encode(f"{cumleler[i]} =>", bos=True, eos=False) for i in ix], device=dev); b = ids.shape[1]; bit = torch.zeros(len(ix), dtype=torch.bool, device=dev)
        for _ in range(en_cok):
            n = model(ids)[:, -1, :].argmax(-1); n = torch.where(bit, torch.ones_like(n), n); ids = torch.cat([ids, n[:, None]], 1); bit |= n == 1
            if bool(bit.all()): break
        for r_, i in zip(ids[:, b:].tolist(), ix):
            if 1 in r_: r_ = r_[:r_.index(1)]
            cik[i] = tok.decode(r_).strip()
    model.train(); return cik


GEL, ELLE, AYRIK = gelistirme()


def degerlendir(ad):
    g = coz([s for s, _ in GEL]); dg = sum(c == h for c, (_, h) in zip(g, GEL)) / len(GEL); e = coz([s for _, s, _ in ELLE]); tur = defaultdict(lambda: [0, 0])
    for c, (t, _, h) in zip(e, ELLE): tur[t][0] += c == h; tur[t][1] += 1
    ek = ""
    if AYRIK:
        c = coz([s for _, s, _ in AYRIK]); q = defaultdict(lambda: [0, 0])
        for x, (t, _, h) in zip(c, AYRIK): q[t][0] += x == h; q[t][1] += 1
        ek = " | GÖRMEDİĞİ " + " ".join(f"{t} {v[0]}/{v[1]} (%{100 * v[0] / v[1]:.0f})" for t, v in q.items())
        (OUT / "ayrik_yanlis.txt").write_text("".join(f"[{t}] {s} -> {x}   ({h})\n" for x, (t, s, h) in zip(c, AYRIK) if x != h), encoding="utf-8")
    de = sum(v[0] for v in tur.values()); yaz(f"{ad}{ek} | kalıp {dg * 100:5.1f}% | elle {de}/{len(ELLE)} | " + " ".join(f"{t} {v[0]}/{v[1]}" for t, v in tur.items()))
    return dg, de, [(t, s, h, c) for c, (t, s, h) in zip(e, ELLE) if c != h]


def yiginlar():
    """Türü sabit oranla seç, uzunluğa göre grupla (dolgu az olsun)."""
    while True:
        n = 16 * a.yigin; ix = np.concatenate([rng.choice(TURDE[t], int(n * ORAN[t])) for t in range(len(TURDE))]); ix = ix[np.argsort(SON[ix] + rng.random(len(ix)))]
        P = [ix[i:i + a.yigin] for i in range(0, len(ix) - a.yigin + 1, a.yigin)]; rng.shuffle(P)
        for p in P: yield torch.from_numpy(p).to(dev), int(SON[p].max())


def adim_at(p, u):
    x = X[p, :u].long(); gir, hed = x[:, :-1].contiguous(), x[:, 1:].contiguous(); k = torch.arange(1, u, device=dev)[None]
    w = ((k >= BAS[p][:, None]) & (k < SONT[p][:, None])).float() + a.giris_agirlik * (k < BAS[p][:, None]).float()
    lo = model(gir, hed); L = F.cross_entropy(lo.reshape(-1, lo.size(-1)), hed.reshape(-1), reduction="none").view_as(w); return (L * w).sum() / w.sum()


yaz(f"parametre {n_par:,} | örnek {len(X):,} | {vars(a)}"); it = yiginlar(); t0 = time.time()
for _ in range(40): p, u = next(it); opt.zero_grad(set_to_none=True); adim_at(p, u).backward(); opt.step()
torch.cuda.synchronize(); hiz = (time.time() - t0) / 40; N = a.adim or int(a.dakika * 60 / hiz * .93); yaz(f"hız {hiz * 1000:.0f} ms/adım -> {N} adım, yaklaşık {N * hiz / 60:.0f} dk")
model = Transformer(args).to(dev); opt = model.configure_optimizers(0.01, a.lr, (0.9, 0.99), "cuda"); t0 = son_d = time.time(); top = []; en = (-1, -1); ema = None
for i in range(N):
    lr = a.lr * (i + 1) / 600 if i < 600 else a.lr * (.04 + .96 * .5 * (1 + math.cos(math.pi * (i - 600) / max(1, N - 600))))
    for g in opt.param_groups: g["lr"] = lr
    p, u = next(it); opt.zero_grad(set_to_none=True); L = adim_at(p, u); L.backward(); torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0); opt.step(); top.append(L.detach())
    if a.uzun and i >= N * .6 and i % 10 == 0:
        with torch.no_grad():
            if ema is None: ema = {k: v.detach().clone() for k, v in model.state_dict().items()}
            else:
                for k, v in model.state_dict().items():
                    if v.is_floating_point(): ema[k].mul_(.995).add_(v, alpha=.005)
    if time.time() - son_d > a.deger_sn or i == N - 1:
        son_d = time.time(); k = torch.stack(top).mean().item(); top = []; dg, de, y = degerlendir(f"adım {i + 1:6d} | {time.time() - t0:5.0f} sn | kayıp {k:.4f}")
        if (de, dg) >= en: en = (de, dg); torch.save({"model": model.state_dict(), "model_args": vars(args), "adim": i + 1, "elle": de, "kalip": dg}, OUT / "en_iyi.pt")
torch.save({"model": model.state_dict(), "model_args": vars(args), "adim": N}, OUT / "son.pt")
if ema is not None: torch.save({"model": ema, "model_args": vars(args), "adim": N}, OUT / "ema.pt")
for t, s, h, c in y: yaz(f"   [{t}] {s} -> {c}   (doğrusu {h})")
model.eval(); legacy_export(model.cpu(), str(OUT / "model.bin")); yaz(f"bitti: {time.time() - t0:.0f} sn, model.bin {(OUT / 'model.bin').stat().st_size:,} bayt")
json.dump({"parametre": n_par, "adim": N, "ayar": vars(a), "elle": en[0], "kalip": en[1]}, open(OUT / "ozet.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
