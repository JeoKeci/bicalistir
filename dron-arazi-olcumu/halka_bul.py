r"""Halka bulucu: yer kontrol noktası (YKN) halkalarını dron fotoğraflarında bulur ve WebODM / ODM için
piksel konumları ölçülmüş bir gcp_list.txt yazar.

Girdi:
  --fotograflar  Dik (nadir) çekilmiş DJI fotoğrafları. Konum, yükseklik ve yön fotoğrafın içindeki DJI
                 bilgisinden okunur (GpsLatitude, GpsLongitude, RelativeAltitude, GimbalYawDegree).
  --noktalar     YKN listesi: Nokta;Sağa_Y;Yukarı_X;Kot  (ölçülmüş değerler, --sistem'deki koordinatlarla)
  --tohumlar     Her nokta için halkanın gözle bulunmuş BİR konumu: Nokta;Fotoğraf;u;v
                 (Fotoğraf: dosya adı ya da DJI sıra numarası, ör. 0172; u, v: piksel). Tohum, halkanın
                 tipini (beyaz / koyu / kırmızı) ve çapını öğretir.

Yöntem (4 Kasım 2026'daki 56 m uçuşunda geliştirildi):
  1. İnce çember süzgeci: belirli yarıçapta ince bir çizgiyi (+) iki yanındaki zeminle (-) karşılaştıran
     eşleşik süzgeç. Dolu yuvarlak taşlara ve düz izlere neredeyse tepki vermez.
  2. Düzeltilmiş kamera modeli: dron GPS konumu + gimbal yönü modeline üç düzeltme eklenir:
     genel yön sapması (pusula), genel ölçek (odak / kalkış kotu) ve fotoğraf başına GPS kayması
     (zamanla yumuşak değiştiği için gözlemsiz fotoğraflarda komşulardan ara değerlenir).
  3. Turlar: tohumlardan başlanır; her turda model bütün fotoğraflara uygulanır, halka daralan bir
     pencerede (2 m -> 0,45 m) aranır, güvenli bulgular eklenir ve model yeniden kurulur.
     Modelle uyuşmayan (artığı büyük) bulgular atılır.

  4. --tekrar N: bütün arama N kez yapılır; her seferinde bulunan yön sapması ve ölçek bir sonrakinin
     başlangıç değeri olur. Dronun pusula sapması bilinmiyorsa gerekir.

ÖNEMLİ: Sonuç gözle kontrol edilmeden kullanılmamalı. halka_kontrol.jpg'de artı işareti halkanın merkezinde
değilse o gözlemi --ret ile çıkarıp yeniden çalıştırın. Ölçülen başarı (4 Kasım 2026, 56 m uçuşu, elle
doğrulanan 65 gözleme göre, 5 piksel içinde doğru sayıldı):
  - bu uçuşa göre ayarlı başlangıç (--odak-px 5440 --yon-sapmasi -6 --olcek 1.077): 40 gözlemin 33'ü doğru (%82)
  - hiç ayar vermeden: 21 gözlemin 16'sı doğru; pusula sapması bilinmeyince ilk turda az halka yakalanıyor
  - hiç ayar vermeden, --tekrar 4: 42 gözlemin 36'sı doğru (%86); son tekrarda yön sapması -5,1 derece,
    ölçek 1,034 bulundu. Süre tekrar sayısıyla katlanır.
En iyi durumda bile elle bulunan 65 gözlemin 29'u kaçıyor. Hataların çoğu çakıl, iz ve boyalı rakamlar.

Çıktılar (--cikti klasörüne):
  gcp_list.txt          WebODM / ODM biçimi (ilk satır sistemin EPSG kodu)
  halka_tespitleri.csv  kabul edilen bütün gözlemler: z-skoru, tur ve model artığı
  halka_kontrol.jpg     her gözlemin kesiti, merkezde artı

Kullanım:
    python halka_bul.py --fotograflar ucus/images --noktalar noktalar.csv --sistem TM33 ^
        --tohumlar tohumlar.csv --kalkis-kotu 731 --cikti ucus/halka
    Hatalı gözlemleri çıkarmak için:  --ret N5:0188,N10:0216
Gerekenler: Python 3.9+, numpy, Pillow  (pip install numpy pillow)
"""

import argparse
import math
import os
import re
import sys
from collections import Counter
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

from koordinat import sistem as sistem_kur

sys.stdout.reconfigure(encoding="utf-8")

TIP_ADI = {("lum", 1.0): "beyaz", ("lum", -1.0): "koyu", ("red", 1.0): "kirmizi"}
TURLAR = [(2.0, 12.0), (1.0, 8.0), (0.6, 6.0), (0.45, 6.0)]  # (arama yarıçapı m, en düşük z-skoru)
CAP_35MM_KOSEGEN = math.hypot(36.0, 24.0)  # 35 mm filmin köşegeni (43,27 mm)


# ----------------------------------------------------------------------------- ince çember süzgeci
def _ring_kernel(r, wl, ws, Rk):
    """Yarıçapı r olan ince çember: çizgi (+) ve iki yanındaki bantlar (-), toplam sıfır. Boyut (2Rk+1)^2."""
    yy, xx = np.mgrid[-Rk: Rk + 1, -Rk: Rk + 1]
    dd = np.abs(np.hypot(xx, yy) - r)
    line = dd <= wl
    side = (dd > wl + 0.5) & (dd <= wl + 0.5 + ws)
    k = np.zeros(dd.shape)
    k[line] = 1.0 / max(1, line.sum())
    k[side] = -1.0 / max(1, side.sum())
    return k


def channels(crop):
    """Kanal adı -> görüntü: parlaklık ve kırmızılık."""
    return {"lum": crop.mean(axis=-1), "red": crop[..., 0] - np.maximum(crop[..., 1], crop[..., 2])}


def ring_response(ch_img, radii, wl, ws):
    """Kanal görüntüsünde verilen yarıçaplar için ince çember süzgeç yanıtı (en büyük) ve en iyi yarıçap."""
    H, W = ch_img.shape
    Rk = int(math.ceil(max(radii) + wl + ws + 2))
    K = 2 * Rk + 1
    shape = (H + K - 1, W + K - 1)
    F = np.fft.rfft2(ch_img, shape)
    best = np.full((H, W), -np.inf)
    best_r = np.zeros((H, W))
    for r in radii:
        full = np.fft.irfft2(F * np.fft.rfft2(_ring_kernel(r, wl, ws, Rk), shape), shape)
        resp = full[Rk: Rk + H, Rk: Rk + W]
        upd = resp > best
        best[upd] = resp[upd]
        best_r[upd] = r
    return best, best_r


def ring_candidates(img, u0, v0, half, radii, wl, ws, mode, k=1):
    """(u0, v0) çevresinde +/-half pikselde, tek bir halka tipi için en güçlü k aday (çakışma bastırmalı)."""
    W, H = img.size
    pad = int(max(radii) + wl + ws + 4)
    x0, y0 = int(max(0, u0 - half - pad)), int(max(0, v0 - half - pad))
    x1, y1 = int(min(W, u0 + half + pad)), int(min(H, v0 + half + pad))
    if x1 - x0 < 3 * pad or y1 - y0 < 3 * pad:
        return []
    crop = np.asarray(img.crop((x0, y0, x1, y1)), dtype=np.float64) / 255.0
    ch, sign = mode
    resp, rmap = ring_response(sign * channels(crop)[ch], radii, wl, ws)
    yy, xx = np.mgrid[0: y1 - y0, 0: x1 - x0]
    inside = np.hypot(xx + x0 - u0, yy + y0 - v0) <= half
    inside[:pad, :] = False
    inside[-pad:, :] = False
    inside[:, :pad] = False
    inside[:, -pad:] = False
    if not inside.any():
        return []
    vals = resp[inside]
    med = np.median(vals)
    mad = np.median(np.abs(vals - med)) * 1.4826 + 1e-12
    z = np.where(inside, (resp - med) / mad, -np.inf)
    nms = int(2 * max(radii))
    out = []
    for _ in range(k):
        py, px = np.unravel_index(np.argmax(z), z.shape)
        val = z[py, px]
        if not np.isfinite(val):
            break
        dx = dy = 0.0
        if 0 < px < z.shape[1] - 1 and np.isfinite(z[py, px - 1]) and np.isfinite(z[py, px + 1]):
            den = z[py, px - 1] - 2 * val + z[py, px + 1]
            dx = 0.5 * (z[py, px - 1] - z[py, px + 1]) / den if den < 0 else 0.0
        if 0 < py < z.shape[0] - 1 and np.isfinite(z[py - 1, px]) and np.isfinite(z[py + 1, px]):
            den = z[py - 1, px] - 2 * val + z[py + 1, px]
            dy = 0.5 * (z[py - 1, px] - z[py + 1, px]) / den if den < 0 else 0.0
        out.append({"u": x0 + px + dx, "v": y0 + py + dy, "z": float(val), "r": float(rmap[py, px])})
        z[max(0, py - nms): py + nms + 1, max(0, px - nms): px + nms + 1] = -np.inf
    return out


def line_params(gsd):
    """Çizgi yarı genişliği ve yan bant genişliği (piksel)."""
    return max(1.0, 0.02 / gsd), max(2.0, 0.05 / gsd)


# ----------------------------------------------------------------------------- fotoğraflar
def _sayi(s):
    return float(str(s).strip().replace(",", "."))


def dogal_sira(s):
    """'N2' < 'N10' gibi doğal sıralama anahtarı."""
    return [int(t) if t.isdigit() else t.lower() for t in re.split(r"(\d+)", str(s))]


def fotograflari_oku(klasor, sistem, kalkis_kotu, odak_px=None):
    """Klasördeki dik (gimbal <= -80 derece) DJI fotoğrafları. Kamera konumu --sistem'in koordinatlarıyla."""
    dosyalar = sorted(p for p in Path(klasor).iterdir() if p.suffix.lower() in (".jpg", ".jpeg"))
    cams = []
    for p in dosyalar:
        with open(p, "rb") as fp:
            head = fp.read(524288).decode("latin-1", errors="ignore")
        tags = dict(re.findall(r'drone-dji:([A-Za-z0-9_]+)="([^"]+)"', head))
        if "GpsLatitude" not in tags or "RelativeAltitude" not in tags:
            continue
        if float(tags.get("GimbalPitchDegree", 0.0)) > -80.0:
            continue
        lat, lon = float(tags["GpsLatitude"]), float(tags["GpsLongitude"])
        dogu, kuzey = sistem.ileri(lat, lon)
        with Image.open(p) as im:  # yalnız başlık okunur
            w_px, h_px = im.size
            f35 = im.getexif().get_ifd(0x8769).get(41989)  # FocalLengthIn35mmFilm
        if odak_px:
            f_px = float(odak_px)
        elif f35:
            f_px = float(f35) * math.hypot(w_px, h_px) / CAP_35MM_KOSEGEN
        else:
            sys.exit(f"{p.name}: 35 mm eşdeğer odak bilgisi yok; --odak-px ile verin")
        m = re.match(r"DJI_\d+_(\d+)_", p.name)
        cams.append({
            "name": p.name, "path": str(p), "w": w_px, "h": h_px, "f_px": f_px,
            "seq": m.group(1) if m else None,
            "y": dogu, "x": kuzey,                                  # Sağa Y (doğu), Yukarı X (kuzey)
            "cam_z": float(tags["RelativeAltitude"]) + kalkis_kotu,  # kamera kotu (m)
            "yaw": math.radians(float(tags["GimbalYawDegree"])),
        })
    # Sıra numarası: DJI dosya adındaki numara (ardışık çekim bilgisi model için önemli). Numara yoksa ya da
    # tekrar ediyorsa (iki uçuş aynı klasörde) dosya adı sırası kullanılır.
    seqs = [c["seq"] for c in cams]
    if None in seqs or len(set(seqs)) != len(seqs):
        for i, c in enumerate(cams):
            c["seq"] = f"{i + 1:04d}"
    return cams


def noktalari_oku(yol):
    """Nokta;Sağa_Y;Yukarı_X;Kot. Ayraç ; , sekme ya da boşluk; ondalık virgül de olur; başlık satırı atlanır."""
    pts = {}
    for satir in Path(yol).read_text(encoding="utf-8-sig").splitlines():
        s = satir.strip()
        if not s or s.startswith("#"):
            continue
        parca = s.split(";") if ";" in s else s.split("\t") if "\t" in s else s.split(",") if s.count(",") == 3 else s.split()
        parca = [t.strip() for t in parca if t.strip()]
        try:
            y, x, z = (_sayi(t) for t in parca[1:4])
        except (ValueError, IndexError):
            continue  # başlık
        pts[parca[0]] = (y, x, z)
    if not pts:
        sys.exit(f"{yol}: nokta okunamadı (beklenen: Nokta;Sağa_Y;Yukarı_X;Kot)")
    ys = [p[0] for p in pts.values()]
    if not all(100000 <= y <= 900000 for y in ys):
        sys.exit(f"{yol}: Sağa (Y) değerleri 100.000-900.000 arasında olmalı. Y ve X sütunları yer değiştirmiş olabilir.")
    return pts


# ----------------------------------------------------------------------------- kamera modeli
class Model:
    """Dron GPS + gimbal yönü modeli; genel yön sapması, ölçek ve fotoğraf başına GPS kaymasıyla düzeltilir."""

    def __init__(self, cam_by_seq, pts, dpsi, k):
        self.cams, self.pts = cam_by_seq, pts
        self.dpsi0, self.k0 = dpsi, k
        self.dpsi, self.k = dpsi, k
        self.off = {}

    def offset(self, seq):
        if seq in self.off:
            return self.off[seq]
        if not self.off:
            return 0.0, 0.0
        ks = sorted(self.off, key=int)
        t = np.array([int(s) for s in ks])
        return (float(np.interp(int(seq), t, [self.off[s][0] for s in ks])),
                float(np.interp(int(seq), t, [self.off[s][1] for s in ks])))

    def project(self, seq, pid, dpsi=None, k=None, off=None):
        c = self.cams[seq]
        py, px, pz = self.pts[pid]
        dE, dN = off if off is not None else self.offset(seq)
        dpsi = self.dpsi if dpsi is None else dpsi
        k = self.k if k is None else k
        dy, dx = py - (c["y"] + dE), px - (c["x"] + dN)
        h = c["cam_z"] - pz
        f = c["f_px"] * k
        yaw = c["yaw"] + dpsi
        fwd = dy * math.sin(yaw) + dx * math.cos(yaw)
        right = dy * math.cos(yaw) - dx * math.sin(yaw)
        return c["w"] / 2 + right / h * f, c["h"] / 2 - fwd / h * f, h / f

    def fit(self, obs, fit_global=True):
        """obs: {(pid, seq): {"u","v"}}. Gauss-Newton; genel parametrelere zayıf ön bilgi (başlangıç değerleri)."""
        photos = sorted({s for (_, s) in obs}, key=int)
        if not photos:
            return
        idx = {s: i for i, s in enumerate(photos)}
        keys = list(obs)
        ng = 2 if fit_global else 0
        npar = ng + 2 * len(photos)
        p = np.zeros(npar)
        if fit_global:
            p[0], p[1] = self.dpsi, self.k
        for s in photos:
            p[ng + 2 * idx[s]: ng + 2 * idx[s] + 2] = self.offset(s)

        def res(q):
            dpsi, k = (q[0], q[1]) if fit_global else (self.dpsi, self.k)
            out = []
            for (pid, s) in keys:
                i = ng + 2 * idx[s]
                u, v, _ = self.project(s, pid, dpsi, k, (q[i], q[i + 1]))
                out += [u - obs[(pid, s)]["u"], v - obs[(pid, s)]["v"]]
            if fit_global:  # 2 derece ya da %3 sapma ~ 10 piksel artık kadar "maliyetli"
                out += [(q[0] - self.dpsi0) * 10.0 / math.radians(2.0), (q[1] - self.k0) * 10.0 / 0.03]
            # GPS kayması zamanla yumuşak değişir: ardışık (<= 2 fotoğraf aralı) fotoğraflar arasında 0,5 m'lik
            # sıçrama ~10 piksel artık kadar maliyetli. Böylece tek gözlemli bir fotoğraftaki yanlış bulgu, o
            # fotoğrafın serbest kaymasıyla "açıklanamaz" ve büyük artık verir.
            for a, b in zip(photos, photos[1:]):
                if int(b) - int(a) <= 2:
                    ia, ib = ng + 2 * idx[a], ng + 2 * idx[b]
                    out += [20.0 * (q[ia] - q[ib]), 20.0 * (q[ia + 1] - q[ib + 1])]
            return np.array(out)

        for _ in range(30):
            r0 = res(p)
            J = np.zeros((len(r0), npar))
            for j in range(npar):
                dp = np.zeros(npar)
                dp[j] = 1e-6 if j < ng else 1e-3
                J[:, j] = (res(p + dp) - r0) / dp[j]
            step = np.linalg.solve(J.T @ J + np.eye(npar) * 1e-6, -J.T @ r0)
            p += step
            if np.max(np.abs(step)) < 1e-7:
                break
        if fit_global:
            self.dpsi, self.k = p[0], p[1]
        self.off = {s: (p[ng + 2 * idx[s]], p[ng + 2 * idx[s] + 1]) for s in photos}

    def residuals(self, obs):
        out = {}
        for (pid, s), d in obs.items():
            u, v, _ = self.project(s, pid)
            out[(pid, s)] = math.hypot(u - d["u"], v - d["v"])
        return out


def _font(boyut):
    for ad in ("C:/Windows/Fonts/segoeui.ttf", "DejaVuSans.ttf", "Arial.ttf", "/System/Library/Fonts/Helvetica.ttc"):
        try:
            return ImageFont.truetype(ad, boyut)
        except OSError:
            continue
    return ImageFont.load_default()


# ----------------------------------------------------------------------------- ana akış
def main():
    ap = argparse.ArgumentParser(description="YKN halkalarını dron fotoğraflarında bulur, gcp_list.txt yazar")
    ap.add_argument("--fotograflar", required=True, help="Fotoğraf klasörü (dik çekilmiş DJI fotoğrafları)")
    ap.add_argument("--noktalar", required=True, help="Nokta;Sağa_Y;Yukarı_X;Kot (ölçülmüş YKN listesi)")
    ap.add_argument("--sistem", required=True, help="Noktaların koordinat sistemi: TM33, UTM36N, EPSG:5255 ...")
    ap.add_argument("--tohumlar", required=True, help="Nokta;Fotoğraf;u;v (gözle bulunmuş yaklaşık halka merkezleri)")
    ap.add_argument("--cikti", required=True, help="Çıktı klasörü")
    ap.add_argument("--kalkis-kotu", type=float, required=True,
                    help="Dronun kalktığı yerin zemin kotu (m). Kamera kotu = RelativeAltitude + bu değer. "
                         "Kalkış yerinin yakınındaki bir YKN'nin kotu iş görür.")
    ap.add_argument("--odak-px", type=float, default=None,
                    help="Odak uzaklığı (piksel, fotoğrafın kendi genişliği için). Verilmezse fotoğrafın 35 mm "
                         "eşdeğer odağından hesaplanır.")
    ap.add_argument("--yon-sapmasi", type=float, default=0.0, help="Başlangıç pusula sapması (derece)")
    ap.add_argument("--olcek", type=float, default=1.0, help="Başlangıç ölçek düzeltmesi (odak ve kot hatası)")
    ap.add_argument("--halka-cap", default="28,50",
                    help="Halka dış çapı aralığı, cm (varsayılan 28,50; bizimkiler 31-46 cm ölçüldü)")
    ap.add_argument("--ret", default="", help="Gözle kontrolde hatalı bulunan gözlemler, ör. N5:0188,N10:0216")
    ap.add_argument("--tekrar", type=int, default=1,
                    help="Bütün aramayı N kez yap; her seferinde bulunan yön sapması ve ölçek bir sonrakinin "
                         "başlangıcı olur. Dronunun pusula sapmasını bilmiyorsan 4 öner (süre N katına çıkar).")
    args = ap.parse_args()

    sistem = sistem_kur(args.sistem)
    cap_alt, cap_ust = (float(t) / 100 for t in args.halka_cap.split(","))
    yaricap = (cap_alt / 2, cap_ust / 2)
    cams = fotograflari_oku(args.fotograflar, sistem, args.kalkis_kotu, args.odak_px)
    if not cams:
        sys.exit("Dik çekilmiş DJI fotoğrafı bulunamadı (DJI konum bilgisi ve gimbal <= -80 derece gerekir)")
    cam_by_seq = {c["seq"]: c for c in cams}
    adla = {c["name"].lower(): c["seq"] for c in cams}
    sayiyla = {int(s): s for s in cam_by_seq}

    def seq_coz(metin):
        """Dosya adı ya da sıra numarası (0172 ya da 172) -> sıra anahtarı."""
        metin = metin.strip()
        if metin.lower() in adla:
            return adla[metin.lower()]
        return sayiyla.get(int(metin), metin) if metin.isdigit() else metin

    pts = noktalari_oku(args.noktalar)
    reject = {(p.strip(), seq_coz(s)) for p, s in (x.split(":", 1) for x in args.ret.split(",") if ":" in x)}
    print(f"{len(cams)} dik fotoğraf, {len(pts)} nokta ({sistem.ad}); odak {cams[0]['f_px']:.0f} px")

    # 1) Tohumlar: halka tipi, çapı ve ilk gözlemler
    seeds = {}
    for line in open(args.tohumlar, encoding="utf-8-sig"):
        if line.strip() and not line.startswith("#"):
            parca = [s.strip() for s in line.split(";")[:4]]
            try:
                su, sv = _sayi(parca[2]), _sayi(parca[3])
            except (ValueError, IndexError):
                continue  # başlık
            seeds[parca[0]] = (seq_coz(parca[1]), su, sv)

    def bul(dpsi_bas, k_bas, ayrinti):
        """Tohumlardan başlayıp turlarla halkaları arar. dpsi_bas, k_bas: genel parametrelerin başlangıç değeri."""
        model = Model(cam_by_seq, pts, dpsi_bas, k_bas)
        obs, ringm = {}, {}
        for pid, (seq, su, sv) in sorted(seeds.items(), key=lambda kv: dogal_sira(kv[0])):
            if seq not in cam_by_seq or pid not in pts:
                print(f"{pid}: tohum fotoğrafı ({seq}) ya da nokta bulunamadı, atlandı")
                continue
            c = cam_by_seq[seq]
            g = (c["cam_z"] - pts[pid][2]) / (c["f_px"] * k_bas)
            img = Image.open(c["path"]).convert("RGB")
            radii = list(np.arange(yaricap[0] / g, yaricap[1] / g + 0.5, 1.0))
            wl, ws = line_params(g)
            best = None
            for mode in TIP_ADI:
                # dar pencere: tohum gözle doğrulandığı için yakındaki rakama / taşa kaymasın
                cand = ring_candidates(img, su, sv, 0.25 / g, radii, wl, ws, mode, k=1)
                if cand and (best is None or cand[0]["z"] > best[0]["z"]):
                    best = (cand[0], mode)
            if not best:
                print(f"{pid}: tohum çevresinde halka bulunamadı")
                continue
            d, mode = best
            ringm[pid] = (mode, d["r"] * g)
            obs[(pid, seq)] = {"u": d["u"], "v": d["v"], "z": d["z"], "tur": "tohum"}
            if ayrinti:
                print(f"{pid:4s} tohum {seq}: merkez ({d['u']:.1f},{d['v']:.1f}), çap {2 * d['r'] * g * 100:.0f} cm, "
                      f"tip {TIP_ADI[mode]}, z {d['z']:.1f}")
        model.fit(obs, fit_global=False)

        # 2) Turlar
        dropped = set(reject)
        for tur, (win_m, zmin) in enumerate(TURLAR, 1):
            added = 0
            for seq in sorted(cam_by_seq, key=int):
                todo = []
                for pid in ringm:
                    if (pid, seq) in obs or (pid, seq) in dropped:
                        continue
                    u, v, g = model.project(seq, pid)
                    c = cam_by_seq[seq]
                    m = 1.5 * ringm[pid][1] / g + 10
                    if g > 0 and m <= u < c["w"] - m and m <= v < c["h"] - m:
                        todo.append((pid, u, v, g))
                if not todo:
                    continue
                img = Image.open(cam_by_seq[seq]["path"]).convert("RGB")
                for pid, u, v, g in todo:
                    mode, r_m = ringm[pid]
                    r0 = r_m / g
                    wl, ws = line_params(g)
                    half = win_m / g
                    cand = ring_candidates(img, u, v, half, [r0 * f for f in (0.85, 0.92, 1.0, 1.08, 1.15)],
                                           wl, ws, mode, k=5)
                    # Model konumu iyi tahmin ediyor; pencere kenarındaki güçlü bir taş / iz, merkezdeki daha soluk
                    # halkayı geçmesin diye adaylar tahmine uzaklığa göre ağırlıklandırılır (sigma = pencerenin %50'si).
                    sig = 0.5 * half
                    best = max(cand, key=lambda q: q["z"] * math.exp(-((q["u"] - u) ** 2 + (q["v"] - v) ** 2) / (2 * sig * sig)),
                               default=None)
                    if best and best["z"] >= zmin and math.hypot(best["u"] - u, best["v"] - v) <= 0.75 * half:
                        obs[(pid, seq)] = {"u": best["u"], "v": best["v"], "z": best["z"], "tur": str(tur)}
                        added += 1
            model.fit(obs, fit_global=True)
            res = model.residuals(obs)
            rms = math.sqrt(np.mean([r * r for r in res.values()])) if res else 0.0
            bad = [key for key, r in res.items() if r > max(25.0, 3 * rms) and obs[key]["tur"] != "tohum"]
            for key in bad:
                del obs[key]
                dropped.add(key)
            if bad:
                model.fit(obs, fit_global=True)
            print(f"Tur {tur} (pencere {win_m} m, z>={zmin}): +{added} bulgu, {len(bad)} uyumsuz atıldı, "
                  f"toplam {len(obs)} | yön sapması {math.degrees(model.dpsi):+.2f} derece, ölçek {model.k:.4f}")

        return model, obs, ringm

    # 2) Turlar; --tekrar ile bulunan yön sapması ve ölçek bir sonraki çalıştırmanın başlangıcı olur
    dpsi_bas, k_bas = math.radians(args.yon_sapmasi), args.olcek
    for tekrar in range(1, args.tekrar + 1):
        if args.tekrar > 1:
            print(f"--- Tekrar {tekrar}/{args.tekrar}: başlangıç yön sapması {math.degrees(dpsi_bas):+.2f} derece, ölçek {k_bas:.4f}")
        model, obs, ringm = bul(dpsi_bas, k_bas, tekrar == 1)
        dpsi_bas, k_bas = model.dpsi, model.k

    # 3) Çıktılar
    os.makedirs(args.cikti, exist_ok=True)
    res = model.residuals(obs)
    keys = sorted(obs, key=lambda t: (dogal_sira(t[0]), int(t[1])))
    with open(os.path.join(args.cikti, "gcp_list.txt"), "w", encoding="utf-8", newline="\n") as f:
        f.write(f"EPSG:{sistem.epsg}\n")
        for pid, seq in keys:
            Y, X, Z = pts[pid]
            d = obs[(pid, seq)]
            f.write(f"{Y:.3f}\t{X:.3f}\t{Z:.3f}\t{d['u']:.2f}\t{d['v']:.2f}\t{cam_by_seq[seq]['name']}\t{pid}\n")
    with open(os.path.join(args.cikti, "halka_tespitleri.csv"), "w", encoding="utf-8-sig") as f:
        f.write("Nokta;Fotograf;Piksel_u;Piksel_v;z_skoru;Tur;Model_artigi_px\n")
        for pid, seq in keys:
            d = obs[(pid, seq)]
            f.write(f"{pid};{cam_by_seq[seq]['name']};{d['u']:.2f};{d['v']:.2f};{d['z']:.1f};{d['tur']};{res[(pid, seq)]:.1f}\n")

    T, cols = 150, 10
    font = _font(11)
    tiles, cache = [], (None, None)
    for pid, seq in keys:
        c = cam_by_seq[seq]
        if cache[0] != seq:
            cache = (seq, Image.open(c["path"]).convert("RGB"))
        d = obs[(pid, seq)]
        _, _, g = model.project(seq, pid)
        half = int(2.2 * ringm[pid][1] / g) + 12
        bx, by = int(d["u"]) - half, int(d["v"]) - half
        a = np.asarray(cache[1].crop((bx, by, bx + 2 * half, by + 2 * half)), dtype=np.float32)
        for ch in range(3):
            lo, hi = np.percentile(a[:, :, ch], [1, 99.5])
            a[:, :, ch] = np.clip((a[:, :, ch] - lo) / max(hi - lo, 1) * 255, 0, 255)
        t = Image.fromarray(a.astype(np.uint8)).resize((T, T), Image.Resampling.LANCZOS)
        dr = ImageDraw.Draw(t)
        sc = T / (2 * half)
        cx, cy = (d["u"] - bx) * sc, (d["v"] - by) * sc
        dr.line([(cx - 7, cy), (cx + 7, cy)], fill=(0, 255, 255), width=1)
        dr.line([(cx, cy - 7), (cx, cy + 7)], fill=(0, 255, 255), width=1)
        dr.rectangle([0, 0, T, 13], fill=(0, 0, 0))
        dr.text((2, 0), f"{pid} {seq} z{d['z']:.0f} t{d['tur'][0]}", fill=(255, 255, 0), font=font)
        tiles.append(t)
    if tiles:
        canvas = Image.new("RGB", (T * cols, T * ((len(tiles) + cols - 1) // cols)), (0, 0, 0))
        for i, t in enumerate(tiles):
            canvas.paste(t, ((i % cols) * T, (i // cols) * T))
        canvas.save(os.path.join(args.cikti, "halka_kontrol.jpg"), quality=92)

    cnt = Counter(p for p, _ in obs)
    print(f"\nToplam {len(obs)} gözlem. Nokta başına: " +
          ", ".join(f"{p}:{cnt.get(p, 0)}" for p in sorted(ringm, key=dogal_sira)))
    print("Gözle kontrol edin: " + os.path.join(args.cikti, "halka_kontrol.jpg"))


if __name__ == "__main__":
    main()
