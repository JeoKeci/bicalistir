r"""Kot aktarıcı: WebODM'in zemin modelinden (DTM) ölçülmüş kotları okur; AutoCAD (DXF), Netcad (metin) ve
Excel olarak çıkarır.

Noktalar iki yoldan gelir (ikisi birlikte de olur):
  --noktalar  Kendi nokta listen: Nokta;Sağa_Y;Yukarı_X[;Kot]. Kot sütunu varsa (ör. YKN'lerin ölçülmüş kotu)
              DTM'den okunan kotla karşılaştırılır ve fark kontrol dosyasına yazılır.
  --aralik    Karelaj: koordinatları bu aralığın tam katları olan noktalar (ör. 5 -> ...865,000 ...870,000).
              --sinir verilirse yalnız o çokgenin içi, verilmezse DTM'nin dolu olduğu her yer.

Kotlar DTM'den çift doğrusal (bilinear) örneklemeyle okunur. Komşu dört hücreden biri boşsa nokta atlanır.
Koordinatlar --sistem'de (ör. TM33) yazılır; DTM başka sistemdeyse (WebODM'de UTM) dönüşüm koordinat.py ile yapılır.

ÖNEMLİ: Burada yazan kot, modelin kotudur. Modelin doğruluğunu ancak modele VERMEDİĞİN halkalar gösterir
(bağımsız kontrol noktası). YKN olarak kullanılmış noktalardaki küçük fark bağımsız bir test değildir.

Çıktılar (--cikti klasörüne, --ad önekiyle):
  <ad>_kot.dxf          AutoCAD / Netcad için: nokta, artı işareti, nokta adı ve kot yazısı (DXF R12)
  <ad>_kot_netcad.txt   Netcad nokta listesi düzeni: "NoktaNo Y X Z", boşluklu, başlıksız
  <ad>_kot.csv          Nokta;Saga_Y;Yukari_X;Kot;Kod (Excel'de açılır)
  <ad>_kot.xlsx         Excel (openpyxl kuruluysa)
  <ad>_kontrol.csv      Kotu verilmiş noktalarda verilen kot, DTM kotu ve fark

Kullanım:
    python kot_aktar.py --dtm gorev/odm_dem/dtm.tif --sistem TM33 --aralik 5 --sinir sinir.csv --cikti cikti
    python kot_aktar.py --dtm gorev/odm_dem/dtm.tif --sistem TM33 --noktalar ykn.csv --cikti cikti
Gerekenler: Python 3.9+, numpy, Pillow; Excel çıktısı için openpyxl  (pip install numpy pillow openpyxl)
"""

import argparse
import datetime
import math
import re
import sys
from pathlib import Path

import numpy as np
from PIL import Image

from koordinat import donustur
from koordinat import sistem as sistem_kur

sys.stdout.reconfigure(encoding="utf-8")
Image.MAX_IMAGE_PIXELS = None


# ----------------------------------------------------------------------------- GeoTIFF okuma
class Raster:
    """Tek bantlı GeoTIFF (WebODM'in dtm.tif / dsm.tif dosyaları). Pillow ile okunur; GDAL gerekmez."""

    def __init__(self, yol, sistem_metni=None):
        im = Image.open(yol)
        t = im.tag_v2
        if 33550 not in t or 33922 not in t:
            sys.exit(f"{yol}: GeoTIFF konum bilgisi (ModelPixelScale / ModelTiepoint) yok")
        sx, sy = t[33550][:2]
        i, j, _, x0, y0, _ = t[33922][:6]
        anahtar = {}
        gk = t.get(34735)
        if gk:
            for n in range(gk[3]):
                k, loc, _, val = gk[4 + 4 * n: 8 + 4 * n]
                if loc == 0:
                    anahtar[k] = val
        # 1025 GTRasterTypeGeoKey: 1 = hücre alanı (GDAL varsayılanı), 2 = hücre merkezi
        merkez = 0.0 if anahtar.get(1025, 1) == 2 else 0.5
        self.col0, self.row0 = i - (x0 / sx) - merkez, j + (y0 / sy) - merkez
        self.sx, self.sy = sx, sy
        self.sol, self.ust = x0 - i * sx, y0 + j * sy   # sol üst köşe (yaklaşık; yalnız sınır kutusu için)
        if sistem_metni:
            self.sistem = sistem_kur(sistem_metni)
        elif anahtar.get(3072) and anahtar[3072] != 32767:
            self.sistem = sistem_kur(f"EPSG:{anahtar[3072]}")
        else:
            sys.exit(f"{yol}: koordinat sistemi okunamadı; --dtm-sistem ile verin (ör. UTM36N)")
        im.load()
        a = np.asarray(im, dtype=np.float64)
        bos = ~np.isfinite(a)
        nd = t.get(42113)
        if nd is not None:
            try:
                bos |= a == float(str(nd).strip("\x00 "))
            except ValueError:
                pass
        self.a, self.bos = a, bos
        self.h, self.w = a.shape
        self.ad = Path(yol).name

    def kenarlar(self):
        """Raster'ın dış sınırı (kendi sisteminde): x_min, y_min, x_max, y_max."""
        return self.sol, self.ust - self.h * self.sy, self.sol + self.w * self.sx, self.ust

    def ornekle(self, x, y):
        """Çift doğrusal örnekleme; x, y dizileri raster'ın sisteminde. Boş ya da dışarıda: NaN."""
        x, y = np.asarray(x, dtype=np.float64), np.asarray(y, dtype=np.float64)
        cc = x / self.sx + self.col0
        rr = -y / self.sy + self.row0
        i0, j0 = np.floor(rr).astype(np.int64), np.floor(cc).astype(np.int64)
        ic = (i0 >= 0) & (j0 >= 0) & (i0 + 1 < self.h) & (j0 + 1 < self.w)
        out = np.full(x.shape, np.nan)
        i, j, fr, fc = i0[ic], j0[ic], (rr - i0)[ic], (cc - j0)[ic]
        q = [self.a[i, j], self.a[i, j + 1], self.a[i + 1, j], self.a[i + 1, j + 1]]
        b = self.bos[i, j] | self.bos[i, j + 1] | self.bos[i + 1, j] | self.bos[i + 1, j + 1]
        v = q[0] * (1 - fr) * (1 - fc) + q[1] * (1 - fr) * fc + q[2] * fr * (1 - fc) + q[3] * fr * fc
        v[b] = np.nan
        out[ic] = v
        return out


# ----------------------------------------------------------------------------- noktalar
def _sayi(s):
    return float(str(s).strip().replace(",", "."))


def _ayir(s):
    parca = s.split(";") if ";" in s else s.split("\t") if "\t" in s else s.split(",") if s.count(",") in (2, 3) else s.split()
    return [t.strip() for t in parca if t.strip()]


def noktalari_oku(yol, adli=True):
    """adli: Nokta;Y;X[;Kot]  -  adsız (sınır çokgeni): Y;X. Başlık satırı ve # ile başlayan satırlar atlanır."""
    out = []
    for satir in Path(yol).read_text(encoding="utf-8-sig").splitlines():
        s = satir.strip()
        if not s or s.startswith("#"):
            continue
        p = _ayir(s)
        try:
            if adli:
                y, x = _sayi(p[1]), _sayi(p[2])
                z = _sayi(p[3]) if len(p) > 3 and p[3] else None
                out.append((p[0], y, x, z))
            else:
                out.append((_sayi(p[-2]), _sayi(p[-1])))
        except (ValueError, IndexError):
            continue  # başlık
    if not out:
        sys.exit(f"{yol}: satır okunamadı")
    ys = [p[1] if adli else p[0] for p in out]
    if not all(100000 <= y <= 900000 for y in ys):
        sys.exit(f"{yol}: Sağa (Y) değerleri 100.000-900.000 arasında olmalı. Y ve X sütunları yer değiştirmiş olabilir.")
    return out


def cokgen_icinde(y, x, cokgen):
    """Işın yöntemi; y, x dizileri. cokgen: [(Y, X), ...]."""
    y, x = np.asarray(y), np.asarray(x)
    ic = np.zeros(y.shape, dtype=bool)
    n = len(cokgen)
    for k in range(n):
        yi, xi = cokgen[k]
        yj, xj = cokgen[k - 1]
        kes = ((xi > x) != (xj > x)) & (y < (yj - yi) * (x - xi) / (xj - xi + 1e-12) + yi)
        ic ^= kes
    return ic


# ----------------------------------------------------------------------------- yazıcılar
def dxf_yaz(yol, kayitlar, cokgen, yazi_boyu):
    """DXF R12 (AC1009), yalnız varlıklar bölümü: AutoCAD, Netcad, QGIS ve LibreCAD açar.
    Katmanlar: NOKTA (nokta + artı), NOKTA_NO, NOKTA_KOT, KONTROL (kotu verilmiş noktalar), SINIR."""
    h = yazi_boyu
    s = ["0", "SECTION", "2", "HEADER", "9", "$ACADVER", "1", "AC1009", "9", "$DWGCODEPAGE", "3", "ANSI_1254",
         "0", "ENDSEC", "0", "SECTION", "2", "ENTITIES"]

    def f(v):
        return f"{v:.3f}"

    for r in kayitlar:
        y, x, z = r["y"], r["x"], r["kot"]
        katman, renk = ("KONTROL", 1) if r["verilen"] is not None else ("NOKTA", 7)
        s += ["0", "POINT", "8", katman, "62", str(renk), "10", f(y), "20", f(x), "30", f(z)]
        a = 0.3 * h
        for (y1, x1, y2, x2) in ((y - a, x, y + a, x), (y, x - a, y, x + a)):
            s += ["0", "LINE", "8", katman, "62", str(renk), "10", f(y1), "20", f(x1), "30", f(z),
                  "11", f(y2), "21", f(x2), "31", f(z)]
        s += ["0", "TEXT", "8", "NOKTA_NO", "62", "3", "10", f(y + 0.4 * h), "20", f(x + 0.25 * h), "30", f(z),
              "40", f"{h:.3f}", "1", r["ad"]]
        s += ["0", "TEXT", "8", "NOKTA_KOT", "62", "2", "10", f(y + 0.4 * h), "20", f(x - 1.1 * h), "30", f(z),
              "40", f"{0.8 * h:.3f}", "1", f"{z:.2f}"]
    if cokgen:
        s += ["0", "POLYLINE", "8", "SINIR", "62", "4", "66", "1", "70", "1", "10", "0.0", "20", "0.0", "30", "0.0"]
        for y, x in cokgen:
            s += ["0", "VERTEX", "8", "SINIR", "10", f(y), "20", f(x), "30", "0.0"]
        s += ["0", "SEQEND", "8", "SINIR"]
    s += ["0", "ENDSEC", "0", "EOF"]
    Path(yol).write_bytes(("\r\n".join(s) + "\r\n").encode("cp1254", errors="replace"))


def excel_yaz(yol, kayitlar, bilgi, dsm_var):
    try:
        from openpyxl import Workbook
        from openpyxl.styles import Font
    except ImportError:
        print("Excel dosyası atlandı: openpyxl kurulu değil (pip install openpyxl)")
        return False
    wb = Workbook()
    ws = wb.active
    ws.title = "Kotlar"
    baslik = ["Nokta", "Sağa (Y)", "Yukarı (X)", "Kot (DTM)"] + (["Kot (DSM)"] if dsm_var else []) + \
        ["Verilen kot", "Fark (DTM - verilen)", "Kod"]
    ws.append(baslik)
    for c in ws[1]:
        c.font = Font(bold=True)
    for r in kayitlar:
        ws.append([r["ad"], round(r["y"], 3), round(r["x"], 3), round(r["kot"], 3)]
                  + ([None if r["dsm"] is None else round(r["dsm"], 3)] if dsm_var else [])
                  + [r["verilen"], None if r["verilen"] is None else round(r["kot"] - r["verilen"], 3), r["kod"]])
    for i, gen in enumerate([10, 14, 14, 11] + ([11] if dsm_var else []) + [11, 18, 10], 1):
        ws.column_dimensions[ws.cell(1, i).column_letter].width = gen
    for row in ws.iter_rows(min_row=2, min_col=2, max_col=len(baslik) - 1):
        for c in row:
            c.number_format = "0.000"
    wb2 = wb.create_sheet("Bilgi")
    for satir in bilgi:
        wb2.append([satir])
    wb2.column_dimensions["A"].width = 110
    wb.save(yol)
    return True


# ----------------------------------------------------------------------------- ana akış
def main():
    ap = argparse.ArgumentParser(description="WebODM DTM'sinden ölçülmüş kotlarla DXF / Netcad / Excel üretir")
    ap.add_argument("--dtm", required=True, help="WebODM'in zemin modeli: odm_dem/dtm.tif")
    ap.add_argument("--dsm", default=None, help="İsteğe bağlı yüzey modeli: odm_dem/dsm.tif (karşılaştırma sütunu)")
    ap.add_argument("--sistem", required=True, help="Çıktı koordinat sistemi: TM33, UTM36N, EPSG:5255 ...")
    ap.add_argument("--dtm-sistem", default=None, help="DTM'nin sistemi (dosyadan okunamazsa), ör. UTM36N")
    ap.add_argument("--noktalar", default=None, help="Nokta;Sağa_Y;Yukarı_X[;Kot] (--sistem'de)")
    ap.add_argument("--aralik", type=float, default=None, help="Karelaj aralığı, metre (ör. 5)")
    ap.add_argument("--sinir", default=None, help="Karelaj sınırı: çokgen köşeleri, her satırda Sağa_Y;Yukarı_X")
    ap.add_argument("--cikti", required=True, help="Çıktı klasörü")
    ap.add_argument("--ad", default="arazi", help="Dosya adı öneki (varsayılan: arazi)")
    args = ap.parse_args()
    if not args.noktalar and not args.aralik:
        ap.error("--noktalar ya da --aralik verin")

    hedef = sistem_kur(args.sistem)
    dtm = Raster(args.dtm, args.dtm_sistem)
    dsm = Raster(args.dsm, args.dtm_sistem) if args.dsm else None
    print(f"DTM: {dtm.ad}, {dtm.w} x {dtm.h} hücre, hücre {dtm.sx * 100:.1f} cm, {dtm.sistem.ad}; çıktı {hedef.ad}")

    def hedeften(y, x, r):
        """Çıktı sistemindeki noktalar -> raster'ın sistemi."""
        if r.sistem.epsg == hedef.epsg:
            return np.asarray(y, float), np.asarray(x, float)
        p = [donustur(hedef, r.sistem, a, b) for a, b in zip(y, x)]
        return np.array([q[0] for q in p]), np.array([q[1] for q in p])

    kayitlar = []
    # 1) Verilen noktalar
    if args.noktalar:
        pts = noktalari_oku(args.noktalar)
        ry, rx = hedeften([p[1] for p in pts], [p[2] for p in pts], dtm)
        kot = dtm.ornekle(ry, rx)
        ds = dsm.ornekle(*hedeften([p[1] for p in pts], [p[2] for p in pts], dsm)) if dsm else None
        disarida = 0
        for k, (ad, y, x, z) in enumerate(pts):
            if not np.isfinite(kot[k]):
                disarida += 1
                print(f"  {ad}: DTM'nin dışında ya da boş hücrede, atlandı")
                continue
            kayitlar.append({"ad": ad, "y": y, "x": x, "kot": float(kot[k]), "verilen": z,
                             "dsm": None if ds is None or not np.isfinite(ds[k]) else float(ds[k]),
                             "kod": "KONTROL" if z is not None else "NOKTA"})
        print(f"Verilen noktalar: {len(pts)}; {len(pts) - disarida} noktada kot okundu")

    # 2) Karelaj
    cokgen = noktalari_oku(args.sinir, adli=False) if args.sinir else None
    if args.aralik:
        a = args.aralik
        if cokgen:
            ymin, ymax = min(p[0] for p in cokgen), max(p[0] for p in cokgen)
            xmin, xmax = min(p[1] for p in cokgen), max(p[1] for p in cokgen)
        else:  # DTM'nin dış sınırının çıktı sistemindeki karşılığı (köşeler ve kenar ortaları)
            x0, y0, x1, y1 = dtm.kenarlar()
            kose = [(x0, y0), (x1, y0), (x0, y1), (x1, y1), ((x0 + x1) / 2, y0), ((x0 + x1) / 2, y1),
                    (x0, (y0 + y1) / 2), (x1, (y0 + y1) / 2)]
            ky = [donustur(dtm.sistem, hedef, e, n) for e, n in kose]
            ymin, ymax = min(p[0] for p in ky), max(p[0] for p in ky)
            xmin, xmax = min(p[1] for p in ky), max(p[1] for p in ky)
        ys = [i * a for i in range(math.ceil(ymin / a), math.floor(ymax / a) + 1)]
        xs = [i * a for i in range(math.ceil(xmin / a), math.floor(xmax / a) + 1)]
        gy, gx = (np.array(v, dtype=float) for v in zip(*[(sy, sx) for sy in ys for sx in xs]))
        if cokgen:
            ic = cokgen_icinde(gy, gx, cokgen)
            gy, gx = gy[ic], gx[ic]
        kot = dtm.ornekle(*hedeften(gy, gx, dtm))
        ds = dsm.ornekle(*hedeften(gy, gx, dsm)) if dsm else None
        k = 0
        for i in range(len(gy)):
            if not np.isfinite(kot[i]):
                continue
            k += 1
            kayitlar.append({"ad": f"K{k}", "y": float(gy[i]), "x": float(gx[i]), "kot": float(kot[i]), "verilen": None,
                             "dsm": None if ds is None or not np.isfinite(ds[i]) else float(ds[i]), "kod": "DTM_KOT"})
        print(f"Karelaj {a:g} m: {len(gy)} aday noktanın {k}'inde kot okundu"
              + ("" if cokgen else " (sınır verilmedi: DTM'nin dolu olduğu her yer; kenarlar zayıftır, --sinir önerilir)"))
    if not kayitlar:
        sys.exit("Hiç kot okunamadı. Koordinat sistemini (--sistem) ve dosyaları kontrol edin.")

    # 3) Yazma
    out = Path(args.cikti)
    out.mkdir(parents=True, exist_ok=True)
    on = out / args.ad
    yazi = 0.65 * min(1.0, (args.aralik or 6.0) / 6.0)
    dxf_yaz(f"{on}_kot.dxf", kayitlar, cokgen, yazi)
    with open(f"{on}_kot_netcad.txt", "w", encoding="cp1254", errors="replace", newline="\r\n") as f:
        f.write("\n".join(f"{r['ad']} {r['y']:.3f} {r['x']:.3f} {r['kot']:.3f}" for r in kayitlar) + "\n")
    with open(f"{on}_kot.csv", "w", encoding="utf-8-sig") as f:
        f.write("Nokta;Saga_Y;Yukari_X;Kot;Kod\n")
        f.write("".join(f"{r['ad']};{r['y']:.3f};{r['x']:.3f};{r['kot']:.3f};{r['kod']}\n" for r in kayitlar))
    kontrol = [r for r in kayitlar if r["verilen"] is not None]
    if kontrol:
        farklar = [r["kot"] - r["verilen"] for r in kontrol]
        rms = math.sqrt(sum(d * d for d in farklar) / len(farklar))
        with open(f"{on}_kontrol.csv", "w", encoding="utf-8-sig") as f:
            f.write("Nokta;Verilen_Kot;DTM_Kot;Fark_DTM_eksi_Verilen\n")
            f.write("".join(f"{r['ad']};{r['verilen']:.3f};{r['kot']:.3f};{r['kot'] - r['verilen']:+.3f}\n" for r in kontrol))
            f.write(f"\nRMS;{rms:.3f}\nEn_buyuk_fark;{max(map(abs, farklar)):.3f}\nNokta_sayisi;{len(kontrol)}\n")
        print(f"Kontrol: {len(kontrol)} noktada DTM - verilen kot: RMS {rms * 100:.1f} cm, "
              f"en büyük {max(map(abs, farklar)) * 100:.1f} cm. (YKN olarak kullanılan noktalar bağımsız test değildir.)")
    bilgi = [
        f"Kaynak: {dtm.ad} ({dtm.sistem.ad}, hücre {dtm.sx * 100:.1f} cm)" + (f", {dsm.ad}" if dsm else ""),
        f"Koordinatlar: {hedef.ad} (EPSG:{hedef.epsg}). Sağa = Y (doğu), Yukarı = X (kuzey). Datum dönüşümü yapılmaz.",
        "Kotlar DTM'den çift doğrusal örneklemeyle okundu; komşu hücrelerden biri boşsa nokta atlandı.",
        "Kod KONTROL: kotu verilmiş nokta (YKN ya da kontrol noktası). YKN olarak kullanılan noktalardaki fark bağımsız test değildir.",
        f"Hazırlanma: {datetime.date.today():%d.%m.%Y}, kot_aktar.py (github.com/JeoKeci/bicalistir, dron-arazi-olcumu)",
    ]
    excel = excel_yaz(f"{on}_kot.xlsx", kayitlar, bilgi, dsm is not None)
    kotlar = [r["kot"] for r in kayitlar]
    print(f"{len(kayitlar)} nokta yazıldı, kot {min(kotlar):.2f} - {max(kotlar):.2f} m -> {out}"
          f" ({args.ad}_kot.dxf, _kot_netcad.txt, _kot.csv{', _kot.xlsx' if excel else ''}{', _kontrol.csv' if kontrol else ''})")


if __name__ == "__main__":
    main()
