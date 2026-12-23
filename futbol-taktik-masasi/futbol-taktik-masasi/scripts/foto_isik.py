"""Fotoğrafın ışığını okur: güneşin yeri, çatı gölgesinin sahadaki çizgisi, çimin rengi. sahne3d.py kullanır.

  python foto_isik.py kare_cikti/kare.json [--foto mac.png] [-o kontrol.png]

Nasıl: kamera belli olduğu için fotoğraftaki çim yukarıdan görünüşe serilir (metre). Oyuncu gölgelerinin ortak yönü ve
boyu güneşi verir; aydınlık/gölge haritası çatı gölgesinin çizgisini verir; temiz çim noktaları 3D çimin rengini ayarlar.
Bulut altında ya da gece fotoğrafında güneş aranmaz. Yalnız numpy ve Pillow.
"""

import argparse
import json
import math
import sys
import warnings
from pathlib import Path

import numpy as np

BOY = 1.74                                       # ortalama boy (m): gölge boyundan güneş yüksekliği
# stadyum.js ile aynı ölçüler: çatının iç kenarı bu planla gölge düşürür
PLAN_M, PLAN_R, CATI_D, CATI_Y = (49.0, 29.0), 12.0, 3.0, 34.2


def dogrusal(a):
    a = np.asarray(a, np.float64) / 255
    return np.where(a <= 0.04045, a / 12.92, ((a + 0.055) / 1.055) ** 2.4)


class Zemin:
    """Yer noktaları (x, z) → fotoğraf pikseli ve rengi."""

    def __init__(self, im, kare):
        k = kare["kamera"]
        self.a = np.asarray(im.convert("RGB"), np.float32)
        self.yuk, self.gen = self.a.shape[:2]
        o = self.gen / kare["kaynak"]["gen"]
        self.o = o
        f = np.array(k["ileri"], float)
        f /= np.linalg.norm(f)
        r = np.cross(f, k["yukari"])
        r /= np.linalg.norm(r)
        self.p, self.f, self.r, self.u = np.array(k["konum"], float), f, r, np.cross(r, f)
        self.odak = self.yuk / 2 / math.tan(math.radians(k["fov"]) / 2)
        self.k1 = k.get("k1") or 0.0

    def piksel(self, x, z, y=0.0):
        x, z = np.asarray(x, float), np.asarray(z, float)
        d = np.stack([x - self.p[0], np.full_like(x, y) - self.p[1], z - self.p[2]], -1)
        w = d @ self.f
        w1 = np.where(w > 0.5, w, np.nan)
        a, b = (d @ self.r) / w1, -(d @ self.u) / w1
        q = 1 + self.k1 * (a * a + b * b)
        return self.gen / 2 + self.odak * a * q, self.yuk / 2 + self.odak * b * q, w1

    def oku(self, px, py, pay=1):
        """Renk (0..255), dışarıda NaN. pay > 0: (2·pay+1)² piksel ortalaması."""
        ic = np.isfinite(px) & np.isfinite(py) & (px >= pay) & (py >= pay) & (px < self.gen - pay - 1) & (py < self.yuk - pay - 1)
        i, j = np.where(ic, px, 0).astype(int), np.where(ic, py, 0).astype(int)
        s, n = 0.0, 0
        for dy in range(-pay, pay + 1):
            for dx in range(-pay, pay + 1):
                s = s + self.a[np.clip(j + dy, 0, self.yuk - 1), np.clip(i + dx, 0, self.gen - 1)].astype(np.float64)
                n += 1
        return np.where(ic[..., None], s / n, np.nan)


def cizgi_uzakligi(x, z):
    """En yakın saha çizgisine uzaklık (m)."""
    ax, az = np.abs(x), np.abs(z)

    def parca(d, t, a, b):
        return np.where((t >= a) & (t <= b), np.abs(d), 99.0)
    L = [parca(ax - 52.5, az, 0, 34), parca(az - 34, ax, 0, 52.5), parca(x, az, 0, 34), parca(ax - 36, az, 0, 20.16), parca(az - 20.16, ax, 36, 52.5),
         parca(ax - 47, az, 0, 9.16), parca(az - 9.16, ax, 47, 52.5), np.abs(np.hypot(x, z) - 9.15), np.where(ax < 36.2, np.abs(np.hypot(ax - 41.5, z) - 9.15), 99.0),
         np.hypot(ax - 41.5, z), np.hypot(x, z)]
    return np.min(L, 0)


def cim_mi(c):
    """Çim rengi mi? Gölgede de güneşte de yeşil baskındır."""
    r, g, b = c[..., 0], c[..., 1], c[..., 2]
    with np.errstate(invalid="ignore"):
        return (g > r * 0.93) & (g > b * 1.10) & (g > 14)


def serbest(z, kare, px, py):
    """Oyuncu kutuları ve kale bölgesi dışında mı?"""
    ok = np.ones(px.shape, bool)
    for o in kare.get("oyuncular") or []:
        k = o.get("kutu")
        if k:
            k = [v * z.o for v in k]
            p = 0.18 * (k[3] - k[1]) + 2
            with np.errstate(invalid="ignore"):
                ok &= ~((px > k[0] - p) & (px < k[2] + p) & (py > k[1] - p) & (py < k[3] + p * 0.6))
    for s in (1, -1):                                                    # kalenin ağı çimin önündedir
        X = np.array([52.5, 52.5, 52.5, 52.5, 54.6, 54.6]) * s
        Y, Zz = np.array([0, 0, 2.44, 2.44, 0, 0]), np.array([-3.7, 3.7, -3.7, 3.7, -3.7, 3.7])
        P = [z.piksel(np.array(a), np.array(c), b) for a, b, c in zip(X, Y, Zz)]
        P = [(float(a), float(b)) for a, b, w in P if np.isfinite(a)]
        if len(P) == 6:
            u, v = [a for a, _ in P], [b for _, b in P]
            with np.errstate(invalid="ignore"):
                ok &= ~((px > min(u) - 3) & (px < max(u) + 3) & (py > min(v) - 3) & (py < max(v) + 3))
    return ok


def isik_haritasi(z, kare, adim=0.5):
    """Sahadaki temiz çim noktaları: x, z, renk (doğrusal), parlaklık."""
    X, Zz = np.meshgrid(np.arange(-52, 52.01, adim), np.arange(-33.5, 33.51, adim), indexing="ij")
    px, py, w = z.piksel(X, Zz)
    c = z.oku(px, py, 1)
    ok = cim_mi(c) & serbest(z, kare, px, py) & (cizgi_uzakligi(X, Zz) > 0.45)
    # bir pikselin yerdeki boyu 1,2 m'yi aşınca okuma güvenilmez
    egim = np.abs(z.p[1]) / np.maximum(np.hypot(X - z.p[0], Zz - z.p[2]), 1e-3)
    ok &= w / z.odak / np.maximum(np.sin(np.arctan(egim)), 1e-3) < 1.2
    d = dogrusal(np.nan_to_num(c))
    return X, Zz, d, d @ [0.2126, 0.7152, 0.0722], ok


def ikiye_ayir(v):
    """Log parlaklıkta iki tepe arasındaki çukur. Dönüş: eşik, oran (aydınlık/gölge), gölge payı, çukurun derinliği (0..1).
    (Otsu burada kayar: gölgedeki çim daha geniş dağılır.)"""
    a, b = np.percentile(v, [0.5, 99.5])
    h, k = np.histogram(v, 60, (a, b))
    h = np.convolve(np.pad(h.astype(float), 2, "edge"), [0.1, 0.2, 0.4, 0.2, 0.1], "valid")
    m = (k[:-1] + k[1:]) / 2
    sol, sag = np.maximum.accumulate(h), np.maximum.accumulate(h[::-1])[::-1]
    d = (np.minimum(sol, sag) - h) / np.maximum(np.minimum(sol, sag), 1e-9) * np.minimum(1, np.minimum(sol, sag) / (0.25 * h.max()))
    i = int(np.argmax(d))
    e = m[i]
    x, y = v[v > e], v[v <= e]
    if not len(x) or not len(y):
        return e, 1.0, 0.0, 0.0
    return e, math.exp(x.mean() - y.mean()), len(y) / len(v), float(d[i])


def gunes_bul(z, kare):
    """Oyuncu gölgelerinden güneş. Dönüş: {azimut, yukseklik, puan, kisi} ya da None. Azimut: 0 = +x, 90 = +z."""
    aci, yari = np.radians(np.arange(0, 360, 2.0)), np.arange(0.35, 7.0, 0.1)
    T, n = [], 0
    for o in kare.get("oyuncular") or []:
        if o.get("havada") or not o.get("kutu"):
            continue
        x, zz = o["x"], o["z"]
        if abs(x) > 52 or abs(zz) > 34:
            continue
        X, Z_ = x + np.cos(aci)[:, None] * yari, zz + np.sin(aci)[:, None] * yari
        px, py, w = z.piksel(X, Z_)
        c = z.oku(px, py, 0)
        L = dogrusal(np.nan_to_num(c)) @ [0.2126, 0.7152, 0.0722]
        # başka oyuncuların kutuları ve kendi gövdesi (kameradan uzağa düşen şerit) sayılmaz
        ok = np.isfinite(c[..., 0]) & (cizgi_uzakligi(X, Z_) > 0.18)
        for q in kare["oyuncular"]:
            k = q.get("kutu")
            if k:
                k = [v * z.o for v in k]
                with np.errstate(invalid="ignore"):
                    ok &= ~((px > k[0] - 1) & (px < k[2] + 1) & (py > k[1] - 1) & (py < k[3] - 0.02 * (k[3] - k[1])))
        dis = ok & (yari > 1.0)
        if dis.sum() < 400:
            continue
        ref = np.percentile(L[dis], 72)                                  # çevredeki aydınlık çim
        if ref <= 0:
            continue
        D = np.where(ok, np.clip(1 - L / ref, -0.3, 1), np.nan)
        if np.nanmedian(D[:, yari > 1.0]) > 0.30:                        # çevresi zaten yarı gölge: karar vermesin
            continue
        T.append(D)
        n += 1
    if n < 3:
        return None
    warnings.simplefilter("ignore", RuntimeWarning)                    # tamamı boş dilimler NaN kalır, aşağıda elenir
    with np.errstate(all="ignore"):
        M = np.nanmean(np.stack(T), 0)
        say = np.isfinite(np.stack(T)).sum(0)
    M = np.where(say >= max(2, 0.4 * n), M, np.nan)
    M = M - np.nanmedian(M, 0)                                           # halka ortancası: çim deseni ve genel eğim gider
    # yön: yakın bölümün (0,5–2 m) karanlığı; komşu yönlerle yumuşatılır
    yak = np.nanmean(np.where((yari > 0.5) & (yari < 2.0), M, np.nan), 1)
    yak = np.nan_to_num(yak, nan=-1)
    yum = sum(np.roll(yak, i) * w for i, w in ((-1, 0.25), (0, 0.5), (1, 0.25)))
    i = int(np.argmax(yum))
    tepe = yum[i]
    baska = np.sort(yum[[j for j in range(len(yum)) if min((j - i) % 180, (i - j) % 180) > 10]])[-1]
    if tepe < 0.17 or tepe < 1.6 * max(baska, 0.02):
        return None
    ko = [(i + j) % 180 for j in range(-4, 5)]
    a = np.array([yum[j] if yum[j] > 0 else 0 for j in ko])
    th = math.atan2(sum(a * np.sin(aci[ko])), sum(a * np.cos(aci[ko])))
    # boy: o yöndeki kesitte karanlığın yarıya indiği yer
    kes = np.nanmean(M[[(i - 1) % 180, i, (i + 1) % 180]], 0)
    kes = np.convolve(np.nan_to_num(np.pad(kes, 1, "edge")), [0.25, 0.5, 0.25], "valid")
    doruk = np.max(kes[(yari > 0.5) & (yari < 2.0)])
    alt = np.nonzero((yari > 0.9) & (kes < doruk * 0.42))[0]
    boy = float(yari[alt[0]]) if len(alt) else 6.9
    boy = max(0.7, boy)
    return {"azimut": round((math.degrees(th) + 180) % 360, 1), "yukseklik": round(math.degrees(math.atan(BOY / boy)), 1), "puan": round(float(tepe), 3), "kisi": n}


def plan_sdf(x, z):
    qx, qz = np.abs(x) - PLAN_M[0], np.abs(z) - PLAN_M[1]
    return np.hypot(np.maximum(qx, 0), np.maximum(qz, 0)) + np.minimum(np.maximum(qx, qz), 0) - PLAN_R


def cati_golgesi(X, Zz, aydinlik, gunes):
    """Stadyumun çatı gölgesi fotoğraftakiyle çakışsın diye kaydırma (m). Dönüş: [dx, dz], uyum (0..1), kaydırmasız uyum."""
    a, e = math.radians(gunes["azimut"]), math.radians(gunes["yukseklik"])
    s = CATI_Y / math.tan(e)
    x, z = X + math.cos(a) * s, Zz + math.sin(a) * s

    def uyum(dx, dz):
        g = plan_sdf(x + dx, z + dz) < CATI_D
        # iki sınıf eşit ağırlıkta: gölge azsa da çizgisi önemli
        return 0.5 * (g[aydinlik].mean() + (~g[~aydinlik]).mean())
    en = (uyum(0, 0), 0.0, 0.0)
    ilk = en[0]
    for adim, yari in ((4.0, 40), (1.0, 5), (0.25, 1.25)):
        cx, cz = en[1], en[2]
        for dx in np.arange(cx - yari, cx + yari + 1e-6, adim):
            for dz in np.arange(cz - yari, cz + yari + 1e-6, adim):
                p = uyum(dx, dz) - 0.0006 * math.hypot(dx, dz)
                if p > en[0]:
                    en = (p, float(dx), float(dz))
    return [round(en[1], 2), round(en[2], 2)], round(float(uyum(en[1], en[2])), 3), round(float(ilk), 3)


def oku(im, kare, gunduz, gunes=None):
    """Fotoğraftan ışık bilgisi. Dönüş: {gunes, golgeKay, cim, bilgi}. gunes verilmişse aranmaz."""
    z = Zemin(im, kare)
    X, Zz, d, L, ok = isik_haritasi(z, kare)
    out = {"gunes": gunes, "golgeKay": None, "cim": None, "bilgi": {}}
    if ok.sum() < 400:
        return out
    x, zz, d, L = X[ok], Zz[ok], d[ok], np.log(np.maximum(L[ok], 1e-4))
    esik, oran, pay, ayrilik = ikiye_ayir(L)
    iki = gunduz and oran > 1.75 and 0.04 < pay < 0.96 and ayrilik > 0.55
    aydinlik = L > esik if iki else np.ones(len(L), bool)
    out["bilgi"].update(nokta=int(ok.sum()), oran=round(oran, 2), golgePayi=round(pay, 2), ayrilik=round(ayrilik, 2), golgeli=bool(iki))
    if gunduz and not gunes:
        out["gunes"] = gunes = gunes_bul(z, kare)
        out["bilgi"]["gunes"] = "oyuncu gölgelerinden" if gunes else "bulunamadı"
    if gunes and iki:
        out["golgeKay"], u, ilk = cati_golgesi(x, zz, aydinlik, gunes)
        out["bilgi"].update(golgeUyumu=u, kaymadan=ilk)
        if u < 0.80 or u - ilk < 0.01:
            out["golgeKay"] = None
    # çim rengi örnekleri: sınırdan uzak, sahaya yayılmış
    kr = np.random.default_rng(5)
    s = kr.permutation(len(x))
    P = []
    for i in s:
        if any((x[i] - a) ** 2 + (zz[i] - b) ** 2 < 9 for a, b, *_ in P):
            continue
        if iki:
            y = (np.abs(x - x[i]) < 1.6) & (np.abs(zz - zz[i]) < 1.6)
            if not (aydinlik[y] == aydinlik[i]).all():
                continue
        P.append([round(float(x[i]), 2), round(float(zz[i]), 2), *[round(float(v), 5) for v in d[i]], int(aydinlik[i])])
        if len(P) >= 220:
            break
    out["cim"] = P if len(P) >= 25 else None
    return out


def foto_ac(yol):
    """Fotoğraf, ekranda göründüğü gibi: telefonun dosyaya yazdığı döndürme uygulanır."""
    from PIL import Image, ImageOps
    return ImageOps.exif_transpose(Image.open(yol)).convert("RGB")


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    from PIL import Image, ImageDraw
    ap = argparse.ArgumentParser(description="Fotoğrafın ışığını oku")
    ap.add_argument("kare")
    ap.add_argument("--foto")
    ap.add_argument("-o", "--cikti", help="yukarıdan görünüş kontrol resmi")
    args = ap.parse_args()
    yol = Path(args.kare)
    kare = json.loads(yol.read_text(encoding="utf-8"))
    foto = Path(args.foto) if args.foto else next((p for p in (yol.parent / kare["kaynak"]["dosya"], Path(kare["kaynak"]["dosya"])) if p.is_file()), None)
    im = foto_ac(foto)
    r = oku(im, kare, kare.get("isik") == "gunduz")
    print(json.dumps({k: (v if k != "cim" else f"{len(v or [])} nokta") for k, v in r.items()}, ensure_ascii=False))
    if args.cikti:
        z = Zemin(im, kare)
        X, Zz = np.meshgrid(np.arange(-52.5, 52.5, 0.08), np.arange(-34, 34, 0.08), indexing="xy")
        px, py, _ = z.piksel(X, Zz)
        c = np.nan_to_num(z.oku(px, py, 0), nan=20).astype(np.uint8)
        k = Image.fromarray(c)
        b = ImageDraw.Draw(k)

        def yer(x, zz):
            return (x + 52.5) / 0.08, (zz + 34) / 0.08
        if r["gunes"]:
            a, e = math.radians(r["gunes"]["azimut"]), math.radians(r["gunes"]["yukseklik"])
            for o in kare["oyuncular"]:
                L = BOY / math.tan(e)
                b.line([yer(o["x"], o["z"]), yer(o["x"] - math.cos(a) * L, o["z"] - math.sin(a) * L)], fill=(255, 60, 60), width=3)
            for kay, renk in ((r["golgeKay"], (255, 230, 0)), ([0, 0], (0, 200, 255))):
                if kay is None:
                    continue
                s = CATI_Y / math.tan(e)
                g = plan_sdf(X + math.cos(a) * s + kay[0], Zz + math.sin(a) * s + kay[1]) - CATI_D
                m = Image.fromarray(np.uint8((np.abs(g) < 0.22) * 255))
                k.paste(renk, (0, 0), m)
        k.save(args.cikti)


if __name__ == "__main__":
    main()
