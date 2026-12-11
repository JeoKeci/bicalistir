"""Eğitim kaybı çizimi (Pillow ile, matplotlib yok). Girdi: kayip_egrisi.json. Çıktı: PNG (1920x1080).
Kullanım: python -X utf8 ince_ayar/kayip_cizimi.py <kayip_egrisi.json> <cikis.png>
"""
import json
import sys

from PIL import Image, ImageDraw, ImageFont

G, Y = 1920, 1080
SOL, SAG, UST, ALT = 190, 90, 200, 170
ZEMIN, CIZGI, AYRILAN, YAZI, SOLUK = (250, 250, 247), (0, 32, 84), (231, 102, 23), (25, 25, 25), (170, 170, 170)


def yazi_tipi(boyut, kalin=False):
    for ad in (("segoeuib.ttf" if kalin else "segoeui.ttf"), ("arialbd.ttf" if kalin else "arial.ttf")):
        try:
            return ImageFont.truetype(f"C:/Windows/Fonts/{ad}", boyut)
        except OSError:
            continue
    return ImageFont.load_default()


def main(giris, cikis):
    e = json.load(open(giris, encoding="utf-8"))
    x, y = e["adim"], e["kayip"]
    ax, ay = e["ayrilan_adim"], e["ayrilan_kayip"]
    xmax = max(x + ax)
    ymin, ymax = 0.6, 1.2
    im = Image.new("RGB", (G, Y), ZEMIN)
    d = ImageDraw.Draw(im)

    def px(a, b):
        return SOL + (a / xmax) * (G - SOL - SAG), UST + (1 - (b - ymin) / (ymax - ymin)) * (Y - UST - ALT)

    d.text((SOL, 60), "BİLGE 9B ince ayarı: hata nasıl düştü", font=yazi_tipi(56, True), fill=YAZI)
    d.text((SOL, 130), "372 adım, 18 dakika, bulutta bir ekran kartı", font=yazi_tipi(34), fill=(90, 90, 90))
    for v in (0.6, 0.7, 0.8, 0.9, 1.0, 1.1, 1.2):
        _, py = px(0, v)
        d.line([(SOL, py), (G - SAG, py)], fill=(225, 225, 220), width=2)
        d.text((SOL - 20, py), f"{v:.1f}".replace(".", ","), font=yazi_tipi(30), fill=SOLUK, anchor="rm")
    for v in range(0, xmax + 1, 50):
        qx, _ = px(v, ymin)
        d.text((qx, Y - ALT + 22), str(v), font=yazi_tipi(30), fill=SOLUK, anchor="mt")
    d.text(((SOL + G - SAG) / 2, Y - 70), "Eğitim adımı", font=yazi_tipi(34, True), fill=(90, 90, 90), anchor="mm")
    d.line([px(a, b) for a, b in zip(x, y)], fill=CIZGI, width=5, joint="curve")
    d.line([px(a, b) for a, b in zip(ax, ay)], fill=AYRILAN, width=4)
    for a, b in zip(ax, ay):
        qx, qy = px(a, b)
        d.ellipse([qx - 11, qy - 11, qx + 11, qy + 11], fill=AYRILAN)
    lx, ly = G - SAG - 640, UST + 10
    d.line([(lx, ly + 20), (lx + 60, ly + 20)], fill=CIZGI, width=6)
    d.text((lx + 80, ly + 20), "Eğitim örneklerinde hata", font=yazi_tipi(32), fill=YAZI, anchor="lm")
    d.ellipse([lx + 19, ly + 69, lx + 41, ly + 91], fill=AYRILAN)
    d.text((lx + 80, ly + 80), "Hiç görmediği örneklerde hata", font=yazi_tipi(32), fill=YAZI, anchor="lm")
    bx, by = px(ax[0], ay[0])
    d.text((bx + 26, by), f"{ay[0]:.2f}".replace(".", ","), font=yazi_tipi(34, True), fill=AYRILAN, anchor="lm")
    sx, sy = px(ax[-1], ay[-1])
    d.text((sx - 20, sy - 40), f"{ay[-1]:.2f}".replace(".", ","), font=yazi_tipi(34, True), fill=AYRILAN, anchor="rb")
    im.save(cikis)
    print("yazıldı:", cikis)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
