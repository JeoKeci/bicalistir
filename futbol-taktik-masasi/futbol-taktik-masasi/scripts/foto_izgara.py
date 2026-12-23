"""Fotoğraftan eklem ve ayak noktası okumak için büyütülmüş, piksel ızgaralı kırpımlar.

  python foto_izgara.py mac.png -o izgara.png 440,440,530,500 395,320,465,390      # kırpım: x0,y0,x1,y1
  python foto_izgara.py mac.png -o izgara.png --kare is/kare/kare.json --id 9,24    # oyuncu numarasıyla

Izgaradaki sayılar fotoğrafın kendi pikselleridir; plan.json "eklem" ve duzeltme.json "px" alanlarına olduğu gibi yazılır.
"""

import argparse
import json
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, str(Path(__file__).resolve().parent))
from foto_isik import foto_ac                                                 # noqa: E402

sys.stdout.reconfigure(encoding="utf-8", errors="replace")


def yazi(boy):
    try:
        return ImageFont.load_default(size=boy)
    except TypeError:                                                       # eski Pillow
        return ImageFont.load_default()


def kirpim(im, kutu):
    x0, y0, x1, y1 = kutu
    o = max(2, min(24, 900 // max(x1 - x0, y1 - y0)))
    k = im.crop((x0, y0, x1, y1)).resize(((x1 - x0) * o, (y1 - y0) * o), Image.BICUBIC)
    d, F = ImageDraw.Draw(k, "RGBA"), yazi(15)
    ad = 5 if max(x1 - x0, y1 - y0) < 90 else 10 if max(x1 - x0, y1 - y0) < 220 else 50
    for yatay, bas, son in ((True, x0, x1), (False, y0, y1)):
        for v in range((bas + ad - 1) // ad * ad, son, ad):
            p, cift = (v - bas) * o, v % (ad * 2) == 0
            d.line([(p, 0), (p, k.height)] if yatay else [(0, p), (k.width, p)], fill=(255, 255, 255, 110 if cift else 50))
            if cift:
                d.text((p + 2, 1) if yatay else (2, p + 1), str(v), font=F, fill=(255, 255, 0, 255), stroke_width=2, stroke_fill=(0, 0, 0, 255))
    return k


def main():
    ap = argparse.ArgumentParser(description="Piksel ızgaralı büyütme")
    ap.add_argument("foto")
    ap.add_argument("kutu", nargs="*", help="x0,y0,x1,y1")
    ap.add_argument("-o", "--cikti", required=True)
    ap.add_argument("--kare", help="kare.json (--id ile)")
    ap.add_argument("--id", help="oyuncu numaraları, virgülle")
    ap.add_argument("--pay", type=int, default=10, help="oyuncu kutusunun çevresine eklenen piksel")
    args = ap.parse_intermixed_args()                                       # kırpımlar -o'dan sonra da yazılabilsin
    im = foto_ac(args.foto)
    L = []
    for a in args.kutu:
        try:
            x0, y0, x1, y1 = map(int, a.split(","))
        except ValueError:
            sys.exit(f"HATA: kırpım x0,y0,x1,y1 biçiminde olmalı: {a}")
        L.append((x0, y0, x1, y1))
    if args.id:
        if not args.kare:
            sys.exit("HATA: --id için --kare kare.json gerekir.")
        kisi = {str(o["id"]): o for o in json.loads(Path(args.kare).read_text(encoding="utf-8"))["oyuncular"]}
        for i in args.id.split(","):
            o = kisi.get(i.strip())
            if o is None:
                sys.exit(f"HATA: {i} numaralı oyuncu yok. Var olanlar: {', '.join(kisi)}")
            x0, y0, x1, y1 = o["kutu"]
            L.append((x0 - args.pay, y0 - args.pay, x1 + args.pay, y1 + args.pay))
    if not L:
        sys.exit("HATA: en az bir kırpım ya da --id verin.")
    P = []
    for x0, y0, x1, y1 in L:
        k = (max(0, int(x0)), max(0, int(y0)), min(im.width, int(x1)), min(im.height, int(y1)))
        if k[2] - k[0] < 4 or k[3] - k[1] < 4:
            sys.exit(f"HATA: kırpım fotoğrafın dışında ya da çok küçük: {x0},{y0},{x1},{y1}")
        P.append(kirpim(im, k))
    t = Image.new("RGB", (sum(p.width for p in P) + 8 * (len(P) - 1), max(p.height for p in P)), "white")
    x = 0
    for p in P:
        t.paste(p, (x, 0))
        x += p.width + 8
    t.save(args.cikti)
    print(f"{args.cikti} ({t.width}x{t.height}, {len(P)} kırpım)")


if __name__ == "__main__":
    main()
