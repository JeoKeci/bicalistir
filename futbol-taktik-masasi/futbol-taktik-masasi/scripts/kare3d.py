#!/usr/bin/env python3
"""Tek maç karesi -> kamera + oyuncuların sahadaki yerleri (metre).

Kullanım:
  python kare3d.py mac.png [--duzeltme duzeltme.json] [--cikti <klasör>] [--saha 105x68]
  python kare3d.py --noktalar          (ipucunda kullanılabilen saha noktaları)

Çıktı klasörü: kare.json, kontrol.png (saha çizgileri + numaralı kutular), parca_*.png (büyütülmüş oyuncular),
               kusbakisi.png (yukarıdan yerleşim).

Süre: ilk çalışma 20-60 sn (zor karede 2-3 dk). Aynı kare, aynı kamera ipucu ve aynı çıktı klasörüyle yeniden
çalıştırılınca kamera kare.json'dan okunur (5-10 sn): oyuncu düzeltmeleri hızlı denenir.

Sıra (elle geçiş zorunludur; oyuncuların yaklaşık onda biri kaçar, birkaç fazla kutu çıkar):
  1. Düzeltmesiz çalıştır, kontrol.png'yi aç. Camgöbeği çizgiler sahadaki çizgilere, mor çerçeve kaleye oturmalı.
     Kale direkleri hesapta kullanılmaz: mor çerçevenin oturması bağımsız sağlamadır.
  2. Kamera tutmadıysa ya da güven "dusuk" ise duzeltme.json'a kamera.noktalar yaz (4-6 nokta, birkaç piksel
     kayık olabilir; araç çizgilere kendisi oturtur). Kamera değişince oyuncu numaraları da değişebilir.
  3. Sonra oyuncular: eksik olanı {"ekle": true, "px": [ayak]}, fazla olanı {"id": 7, "sil": true} ile düzelt.
     Turuncu e1, e2… aracın emin olamadığı lekelerdir: oyuncuysa {"ekle": true, "aday": 1, "px": [ayak]}. "px"
     yazılmazsa ayak yeri lekenin altından alınır; leke yalnız gövdeyse oyuncu metrelerce uzağa düşer.
     Pikseli kontrol.png'nin görüntü koordinatından okuma, o resim büyütülmüştür: kenarındaki cetvel özgün pikseli
     gösterir. En kolayı foto_izgara.py.
  4. parca_*.png'lere bak: sarı ayak çizgisi yerinde değilse "px" yaz; takım, numara, duruş ve yön buradan okunur.
     Sağ üstteki dört sayı "yon" değerleridir: fotoğrafta uzağa, sola, sağa ve kameraya bakan oyuncununki.
  5. "TAHMİN" satırındakiler (ışık, forma rengi, hangi takımın hücum ettiği) ve top gözle doğrulanıp düzeltmeye yazılır.

duzeltme.json (hepsi isteğe bağlı; pikseller özgün karenin pikselidir):
  {"kamera": {"noktalar": [{"px": [812, 431], "saha": "ceza_on_sol"}, {"px": [640, 300], "xyz": [52.5, 0, -20.16]}],
              "cevir": true},
   "yoksay": [[1040, 30, 1180, 70]],
   "oyuncular": [{"id": 3, "takim": "a", "no": 10, "ad": "...", "durus": "sut", "yon": 35}, {"id": 7, "sil": true},
                 {"id": 4, "px": [ayak_x, ayak_y]}, {"ekle": true, "px": [x, y], "takim": "b"},
                 {"ekle": true, "aday": 2, "takim": "b"},
                 {"id": 5, "havada": true, "px": [gövde_x, gövde_y], "duzlem": {"x": 51.5}, "kutu": [x0, y0, x1, y1]},
                 {"id": 9, "x": -30.5, "z": -1.2}],
   "takimlar": {"degistir": true, "a": {"forma": "#c8102e"}},
   "top": {"px": [x, y], "yukseklik": 0.11}, "isik": "gunduz"}
  takim: a (görünen kaleye hücum eden), b, ka, kb (kaleciler), h (hakem), ?. "degistir" a ile b'yi yer değiştirir.
  "cevir" dünyayı 180° döndürür (iki kale de görünüyorsa öteki kale +x olur). "yoksay" skor tabelası ve kanal yazısı
  gibi yerleri hem çizgi hem oyuncu aramasından çıkarır. "kutu" şablona uymayan duruşta (uçan kaleci) oyuncunun
  çevresidir. "top": "yukseklik" yerine "duzlem": {"x": 50} verilebilir; {"sil": true} topu boş bırakır.
  Yanlış alan, tür ya da numara kamera çözülmeden önce hata verir; tanınmayan alan adı UYARI ile geçilir.

İlkeler:
  - Dünya metre, y yukarı, saha merkezi (0,0,0), görünen kale +x'te. Yön (yon): 0 = +x, 90 = +z.
  - --saha verilmezse ve çizgiler yetiyorsa sahanın gerçek ölçüsü de çözülür (saha.olculen). Dünya yine 105x68'dir ve
    görünen kaleye göre kurulur: kale çevresi birebirdir, uzak yarı ölçü farkı kadar (1-2 m) kayabilir.
  - Yer düz sayılır; gerçek saha ortada 20-40 cm yüksektir. 15 m üstü kamerada etkisi 0-30 cm, 5 m'lik kamerada kale
    çevresinde ~10 cm, orta alana doğru 0,5-1 m, uzak yarıda metrelerdir (uzaktakinin yerini "x", "z" ile ver).
  - Ayak yerdedir varsayılır: havadaki oyuncu ve top "havada"/"duzlem"/"yukseklik" verilmezse yanlış yere düşer.
  - Çizgiler tam oturmuyorsa ya da ikinci bir kamera da uyuyorsa güven düşürülür ve ipucu istenir.
  - Yalnız numpy ve Pillow kullanır; internete çıkmaz.
"""

import argparse
import hashlib
import json
import math
import sys
import time
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageOps

CIZGI_K = 0.12       # çizgi kalınlığı (m)
YAY_R = 9.15
KALE_YARI, KALE_YUK, DIREK_K = 3.66, 2.44, 0.12
CEZA_D, CEZA_YARI = 16.5, 20.16
ALTIPAS_D, ALTIPAS_YARI = 5.5, 9.16
PENALTI_D = 11.0
CALISMA_GEN = 1280   # çözüm bu genişliğe küçültülmüş karede yapılır
KONTROL_GEN = 1900   # kontrol.png dar kareyi bu genişliğe büyütür (en çok 3 kat)
BOY = 1.80           # ortalama oyuncu boyu (m)
UZUN = 90            # bundan uzun çizgi zinciri (px, 1280 genişlikte) saha çizgisi sayılır; kısası çim dokusu olabilir


def cik(ileti):
    print(f"HATA: {ileti}", file=sys.stderr)
    sys.exit(1)


# ---------------- saha modeli ----------------

class Saha:
    """Saha çizgileri. Çizgi, çevrelediği alanın içindedir (oyun kuralı), bu yüzden eksenleri 6 cm içeridedir."""

    def __init__(self, uzunluk=105.0, genislik=68.0):
        self.L, self.W = float(uzunluk), float(genislik)
        k = CIZGI_K / 2
        hx, hz = self.L / 2 - k, self.W / 2 - k
        dog, ad = [], []

        def ekle(a, p, q):
            ad.append(a)
            dog.append((p, q))
        ekle("tac_sag", (-hx, hz), (hx, hz))
        ekle("tac_sol", (-hx, -hz), (hx, -hz))
        ekle("orta", (0, -hz), (0, hz))
        for s, e in ((1, ""), (-1, "_uzak")):
            ekle("kale_cizgisi" + e, (s * hx, -hz), (s * hx, hz))
            cx, cz = s * (self.L / 2 - CEZA_D + k), CEZA_YARI - k
            ekle("ceza_on" + e, (cx, -cz), (cx, cz))
            ekle("ceza_yan_sag" + e, (cx, cz), (s * hx, cz))
            ekle("ceza_yan_sol" + e, (cx, -cz), (s * hx, -cz))
            ax, az = s * (self.L / 2 - ALTIPAS_D + k), ALTIPAS_YARI - k
            ekle("altipas_on" + e, (ax, -az), (ax, az))
            ekle("altipas_yan_sag" + e, (ax, az), (s * hx, az))
            ekle("altipas_yan_sol" + e, (ax, -az), (s * hx, -az))
        self.dogru_ad = ad
        d = np.array(dog, float)
        self.p0, self.p1 = d[:, 0], d[:, 1]
        # yaylar: merkez x, merkez z, yarıçap, orta açı, yarı açı
        r = YAY_R - k
        px = self.L / 2 - PENALTI_D
        yari = math.acos((CEZA_D - PENALTI_D) / YAY_R)
        self.yay_ad = ["orta_yuvarlak", "yay", "yay_uzak"]
        self.yay = np.array([(0, 0, r, 0, math.pi), (px, 0, r, math.pi, yari), (-px, 0, r, 0, yari)], float)
        self.adlar = ad + self.yay_ad

    def ornekle(self, adim, yay_adim=None):
        """Çizgiler üstünde örnek noktalar: X (M,3), teğet T (M,3), adım (M), parça no (M)."""
        X, T, A, N = [], [], [], []
        for i, (a, b) in enumerate(zip(self.p0, self.p1)):
            u = b - a
            boy = float(np.hypot(*u))
            n = max(2, int(math.ceil(boy / adim)))
            f = (np.arange(n) + 0.5) / n
            X.append(a + f[:, None] * u)
            T.append(np.repeat((u / boy)[None], n, 0))
            A.append(np.full(n, boy / n))
            N.append(np.full(n, i))
        for j, (cx, cz, r, o, y) in enumerate(self.yay):
            boy = 2 * y * r
            n = max(8, int(math.ceil(boy / (yay_adim or adim))))
            th = o - y + 2 * y * (np.arange(n) + 0.5) / n
            X.append(np.c_[cx + r * np.cos(th), cz + r * np.sin(th)])
            T.append(np.c_[-np.sin(th), np.cos(th)])
            A.append(np.full(n, boy / n))
            N.append(np.full(n, len(self.p0) + j))
        X, T = np.concatenate(X), np.concatenate(T)
        s = np.zeros(len(X))
        return np.c_[X[:, 0], s, X[:, 1]], np.c_[T[:, 0], s, T[:, 1]], np.concatenate(A), np.concatenate(N)

    def en_yakin(self, g):
        """g (...,2) yer noktaları → her parça için en yakın nokta (...,S,2) ve teğet (...,S,2)."""
        u = self.p1 - self.p0
        b2 = (u ** 2).sum(1)
        d = g[..., None, :] - self.p0
        f = np.clip((d * u).sum(-1) / b2, 0, 1)
        q1 = self.p0 + f[..., None] * u
        t1 = np.broadcast_to(u / np.sqrt(b2)[:, None], q1.shape)
        c = self.yay
        e = g[..., None, :] - c[:, :2]
        th = np.arctan2(e[..., 1], e[..., 0])
        dt = np.clip((th - c[:, 3] + math.pi) % (2 * math.pi) - math.pi, -c[:, 4], c[:, 4])
        th = c[:, 3] + dt
        cs, sn = np.cos(th), np.sin(th)
        q2 = np.stack([c[:, 0] + c[:, 2] * cs, c[:, 1] + c[:, 2] * sn], -1)
        t2 = np.stack([-sn, cs], -1)
        return np.concatenate([q1, q2], -2), np.concatenate([t1, t2], -2)

    def noktalar(self):
        """Düzeltme dosyasında kullanılabilen adlandırılmış noktalar (dış kenarlar, yer düzlemi y=0)."""
        L, W = self.L / 2, self.W / 2
        n = {}
        for e, s in (("", 1), ("_uzak", -1)):
            # sol = -z, sağ = +z (yakın, +x kalesine hücum eden oyuncuya göre)
            for y, w in (("sol", -1), ("sag", 1)):
                n[f"korner_{y}{e}"] = (s * L, 0, w * W)
                n[f"ceza_on_{y}{e}"] = (s * (L - CEZA_D), 0, w * CEZA_YARI)
                n[f"ceza_dip_{y}{e}"] = (s * L, 0, w * CEZA_YARI)
                n[f"altipas_on_{y}{e}"] = (s * (L - ALTIPAS_D), 0, w * ALTIPAS_YARI)
                n[f"altipas_dip_{y}{e}"] = (s * L, 0, w * ALTIPAS_YARI)
                yz = math.sqrt(YAY_R ** 2 - (CEZA_D - PENALTI_D) ** 2)
                n[f"yay_{y}{e}"] = (s * (L - CEZA_D), 0, w * yz)
                n[f"direk_dip_{y}{e}"] = (s * L, 0, w * (KALE_YARI + DIREK_K / 2))
                n[f"direk_ust_{y}{e}"] = (s * L, KALE_YUK + DIREK_K / 2, w * (KALE_YARI + DIREK_K / 2))
            n[f"yay_tepe{e}"] = (s * (L - PENALTI_D - YAY_R), 0, 0)
            n[f"penalti{e}"] = (s * (L - PENALTI_D), 0, 0)
            n[f"kale_orta{e}"] = (s * L, 0, 0)
        n["orta_sol"], n["orta_sag"], n["orta_nokta"] = (0, 0, -W), (0, 0, W), (0, 0, 0)
        n["yuvarlak_orta_sol"], n["yuvarlak_orta_sag"] = (0, 0, -YAY_R), (0, 0, YAY_R)
        n["yuvarlak_on"], n["yuvarlak_arka"] = (YAY_R, 0, 0), (-YAY_R, 0, 0)
        return n


# ---------------- görüntü işleme (yalnız numpy) ----------------

def kaydir_topla(a, k, eksen):
    """1B evrişim, kenar tekrarlı."""
    r = len(k) // 2
    g = [(0, 0), (0, 0)]
    g[eksen] = (r, r)
    p = np.pad(a, g, mode="edge")
    n = a.shape[eksen]
    c = np.zeros_like(a)
    for i, w in enumerate(k):
        if w:
            c += np.float32(w) * (p[i:i + n] if eksen == 0 else p[:, i:i + n])
    return c


def cekirdek(s):
    r = max(1, int(math.ceil(3 * s)))
    x = np.arange(-r, r + 1, dtype=float)
    g = np.exp(-x * x / (2 * s * s))
    g /= g.sum()
    g1 = x * g
    g1 /= (x * g1).sum()                  # doğrusal rampada türev 1
    g2 = (x * x - (g * x * x).sum()) * g
    g2 /= (g2 * x * x).sum() / 2          # x² için ikinci türev 2
    return g, g1, g2


def bulanik(a, s):
    g = cekirdek(s)[0]
    return kaydir_topla(kaydir_topla(a, g, 0), g, 1)


def kutu(a, r):
    """(2r+1) kare ortalama, tümlev görüntüsüyle."""
    h, w = a.shape
    s = np.zeros((h + 1, w + 1), np.float64)
    s[1:, 1:] = a.cumsum(0, dtype=np.float64).cumsum(1)
    y0, y1 = np.maximum(np.arange(h) - r, 0), np.minimum(np.arange(h) + r + 1, h)
    x0, x1 = np.maximum(np.arange(w) - r, 0), np.minimum(np.arange(w) + r + 1, w)
    t = s[y1][:, x1] - s[y0][:, x1] - s[y1][:, x0] + s[y0][:, x0]
    return (t / ((y1 - y0)[:, None] * (x1 - x0)[None])).astype(np.float32)


def genislet(m, r):
    """Kare yapı öğesiyle genişletme."""
    return kutu(m.astype(np.float32), r) > 1e-6 if r > 0 else m


def daralt(m, r):
    return ~genislet(~m, r) if r > 0 else m


def etiketle(m, sekiz=True):
    """Bağlı bileşenler: etiket görüntüsü (0 = boş) ve bileşen sayısı. Satır parçaları + birleştir-bul."""
    h, w = m.shape
    p = np.zeros((h, w + 2), np.int8)
    p[:, 1:-1] = m
    d = np.diff(p, axis=1)
    ys, xs = np.nonzero(d == 1)
    _, xe = np.nonzero(d == -1)
    n = len(ys)
    if n == 0:
        return np.zeros((h, w), np.int32), 0
    ata = list(range(n))

    def bul(i):
        while ata[i] != i:
            ata[i] = ata[ata[i]]
            i = ata[i]
        return i
    bas = np.searchsorted(ys, np.arange(h + 1)).tolist()
    xsl, xel = xs.tolist(), xe.tolist()
    e = 1 if sekiz else 0
    for y in range(1, h):
        i, i1 = bas[y - 1], bas[y]
        j, j1 = bas[y], bas[y + 1]
        while i < i1 and j < j1:
            if xsl[i] < xel[j] + e and xsl[j] < xel[i] + e:
                a, b = bul(i), bul(j)
                if a != b:
                    ata[max(a, b)] = min(a, b)
            if xel[i] < xel[j]:
                i += 1
            else:
                j += 1
    kok = np.array([bul(i) for i in range(n)])
    _, no = np.unique(kok, return_inverse=True)
    et = np.zeros(h * w + 1, np.int32)
    # aralık doldurma: başta +no, sonda -no, birikimli toplam (satır taşması yok)
    np.add.at(et, ys * w + xs, no + 1)
    np.add.at(et, ys * w + xe, -(no + 1))
    return et[:-1].cumsum().reshape(h, w).astype(np.int32), int(no.max()) + 1


def delik_doldur(m):
    """Kenara değmeyen boşlukları doldurur."""
    et, n = etiketle(~m, sekiz=False)
    if not n:
        return m
    kenar = np.unique(np.concatenate([et[0], et[-1], et[:, 0], et[:, -1]]))
    dis = np.zeros(n + 1, bool)
    dis[kenar] = True
    dis[0] = False
    return ~dis[et]


def ornek_al(a, x, y):
    """Çift doğrusal örnekleme, kenarda kırpılır."""
    h, w = a.shape[:2]
    x = np.clip(x, 0, w - 1.001)
    y = np.clip(y, 0, h - 1.001)
    x0, y0 = x.astype(np.int32), y.astype(np.int32)
    fx, fy = (x - x0).astype(np.float32), (y - y0).astype(np.float32)
    if a.ndim == 3:
        fx, fy = fx[..., None], fy[..., None]
    return (a[y0, x0] * (1 - fx) + a[y0, x0 + 1] * fx) * (1 - fy) + (a[y0 + 1, x0] * (1 - fx) + a[y0 + 1, x0 + 1] * fx) * fy


def en_yakin_harita(m, R):
    """Her piksel için R içindeki en yakın dolu piksel: uzaklık (float32, R ile kesik) ve düz dizin (-1 yok)."""
    h, w = m.shape
    ys = np.arange(h, dtype=np.int32)[:, None]
    ust = np.where(m, ys, -10 ** 6).astype(np.int32)
    ust = np.maximum.accumulate(ust, 0)
    alt = np.where(m, ys, 10 ** 6).astype(np.int32)
    alt = np.minimum.accumulate(alt[::-1], 0)[::-1]
    du, da = ys - ust, alt - ys
    yk = np.where(du <= da, ust, alt)
    g = np.minimum(np.minimum(du, da), R + 1).astype(np.float32) ** 2
    eniyi = np.full((h, w), float((R + 1) ** 2), np.float32)
    nx = np.zeros((h, w), np.int16)
    for dx in sorted(range(-R, R + 1), key=abs):
        a0, a1 = max(0, -dx), min(w, w - dx)
        if a1 <= a0:
            continue
        v = g[:, a0 + dx:a1 + dx] + np.float32(dx * dx)
        hedef = eniyi[:, a0:a1]
        k = v < hedef
        np.copyto(hedef, v, where=k)
        np.copyto(nx[:, a0:a1], np.int16(dx), where=k)
    var = eniyi <= R * R
    xk = np.arange(w, dtype=np.int32)[None] + nx
    ind = np.where(var, yk[ys, np.clip(xk, 0, w - 1)] * w + xk, -1)
    return np.minimum(np.sqrt(eniyi), R), ind.astype(np.int32)


# ---------------- çim ve çizgi pikselleri ----------------

class Kare:
    """Çalışma boyundaki kare, çim maskesi, saha bölgesi ve çizgi pikselleri."""

    def __init__(self, im, yoksay=()):
        self.gen0, self.yuk0 = im.size
        self.olcek = min(1.0, CALISMA_GEN / self.gen0)
        if self.olcek < 1:
            im = im.resize((round(self.gen0 * self.olcek), round(self.yuk0 * self.olcek)), Image.LANCZOS)
            self.olcek = im.size[0] / self.gen0
        self.w, self.h = im.size
        self.rgb = np.asarray(im, np.float32)
        self.yok = np.zeros((self.h, self.w), bool)              # bakılmayacak yerler: skor tabelası, kanal yazısı
        for x0, y0, x1, y1 in yoksay:
            x0, y0, x1, y1 = (max(0, round(v * self.olcek)) for v in (min(x0, x1), min(y0, y1), max(x0, x1), max(y0, y1)))
            self.yok[y0:y1 + 1, x0:x1 + 1] = True
        self.cim_bul()
        self.cizgi_bul()

    def cim_bul(self):
        """Baskın yeşilin renk dağılımı: aday yeşil piksellerin kroma histogramında tepe ve ona bağlı komşuluk."""
        rgb = np.stack([bulanik(self.rgb[..., i], 0.8) for i in range(3)], -1)
        R, G, B = rgb[..., 0], rgb[..., 1], rgb[..., 2]
        T = R + G + B + 1e-3
        a, b = (R - G) / T, (B - G) / T
        aday = (G > R * 1.01) & (G > B * 1.06) & (T > 45) & (G - np.minimum(R, B) > 0.08 * G)
        if aday.mean() < 0.05:
            cik("karede yeterli çim (yeşil zemin) bulunamadı. Sahanın göründüğü bir maç karesi ver.")
        N = 64
        ia = np.clip(((a + 0.40) / 0.42 * N).astype(int), 0, N - 1)
        ib = np.clip(((b + 0.45) / 0.45 * N).astype(int), 0, N - 1)
        H = np.bincount((ia * N + ib)[aday], minlength=N * N).reshape(N, N).astype(np.float32)
        H = bulanik(H, 1.0)
        # tepeye bağlı, tepenin %1,5'inden yüksek kutular
        et, n = etiketle(H > 0.015 * H.max())
        doruk = np.zeros(n + 1)
        np.maximum.at(doruk, et.ravel(), H.ravel())
        cek = np.isin(et, 1 + np.nonzero(doruk[1:] > 0.2 * H.max())[0])
        self.cim = cek[ia, ib] & aday
        # griye çalan yeşilimsi zemin (pano, koltuk) çim sayılmaz
        yes = self.yesillik = -(a + b)
        self.cim &= (yes > 0.52 * float(np.median(yes[self.cim]))) & ~self.yok
        # saha bölgesi: çeyrek boyda kapama + en büyük bütün + delikler
        k = 4
        h4, w4 = self.h // k, self.w // k
        c4 = self.cim[:h4 * k, :w4 * k].reshape(h4, k, w4, k).mean((1, 3)) > 0.5
        c4 = daralt(genislet(np.pad(c4, 6), 2), 2)[6:-6, 6:-6]
        c4 = genislet(daralt(np.pad(c4, 4, mode="edge"), 2), 2)[4:-4, 4:-4]
        et, n = etiketle(c4)
        if n == 0:
            cik("karede saha bölgesi bulunamadı.")
        boy = np.bincount(et.ravel(), minlength=n + 1)
        boy[0] = 0
        b4 = delik_doldur(np.isin(et, np.nonzero(boy > 0.12 * boy.max())[0]))
        # ince uzantılar (tribün yeşili, pano arkası çim şeridi) kesilir, en büyük bütün yeniden seçilir
        r = max(3, w4 // 60)
        ac = genislet(daralt(np.pad(b4, r + 1, mode="edge"), r), r + 1)[r + 1:-r - 1, r + 1:-r - 1] & b4
        et, n = etiketle(ac)
        if n:
            boy = np.bincount(et.ravel(), minlength=n + 1)
            boy[0] = 0
            et = np.where(boy[et] > 0.12 * boy.max(), et, 0)
            b4 = et > 0
        else:
            et = b4.astype(np.int32)
        self.bolge = np.zeros((self.h, self.w), bool)
        et = self._yesil_ayir(et, a, b, k)
        ic = np.repeat(np.repeat(et, k, 0), k, 1)
        self.bolge_et = np.pad(ic, ((0, self.h - h4 * k), (0, self.w - w4 * k)), mode="edge")
        self.bolge = self.bolge_et > 0

    def _yesil_ayir(self, et, a, b, k):
        """Tonu belirgin ayrı iki yeşil varsa (saha ve çevresindeki suni çim) etiketleri ayırır."""
        h4, w4 = et.shape
        def kucult(v):
            return (v * self.cim)[:h4 * k, :w4 * k].reshape(h4, k, w4, k).sum((1, 3))
        n = kucult(np.ones_like(a))
        ic = (et > 0) & (n > 0.6 * k * k)
        if ic.sum() < 200:
            return et
        q = np.stack([kucult(a) / np.maximum(n, 1), kucult(b) / np.maximum(n, 1)], -1)
        X = q[ic]
        yon = np.linalg.svd(X - X.mean(0), full_matrices=False)[2][0] if len(X) < 40000 else np.array([0.5, 0.86])
        t = X @ yon
        m = np.percentile(t, [10, 90])
        for _ in range(20):
            s = np.abs(t[:, None] - m).argmin(1)
            if s.min() == s.max():
                return et
            m = np.array([t[s == 0].mean(), t[s == 1].mean()])
        ici = max(np.std(t[s == 0]), np.std(t[s == 1]), 0.004)
        if abs(m[1] - m[0]) < 3.2 * ici or min((s == 0).mean(), (s == 1).mean()) < 0.08:
            return et
        g = np.zeros((h4, w4), np.float32)
        g[ic] = np.where(s == 1, 1, -1)
        g = kutu(g, 2)
        return np.where(et > 0, et * 2 - (g > 0), 0)

    def cizgi_bul(self):
        """Sırt (ince parlak çizgi) pikselleri: alt piksel yer, yön, ağırlık."""
        rgb = self.rgb
        I = 0.4 * rgb[..., 0] + 0.25 * rgb[..., 1] + 0.35 * rgb[..., 2]
        cimf = self.cim.astype(np.float32)
        r = max(8, self.w // 80)
        yo = kutu(cimf, r)
        yerel = kutu(I * cimf, r) / np.maximum(yo, 0.02)
        genel = float(np.median(I[self.cim]))
        yerel = np.where(yo > 0.05, yerel, genel)
        self.yerel = yerel
        J = I / (yerel + 8)
        seyrek = kutu(cimf, 1)
        en_iyi = np.zeros_like(J)
        alan = [np.zeros_like(J) for _ in range(5)]   # nx, ny, kayma, sigma, zitlik
        yakin = genislet(self.bolge, 2)
        for s in (0.9, 1.5, 2.5, 4.2):
            g, g1, g2 = cekirdek(s)
            Jy = kaydir_topla(J, g, 0)
            Jx = kaydir_topla(J, g, 1)
            Ix, Iy = kaydir_topla(Jy, g1, 1), kaydir_topla(Jx, g1, 0)
            Ixx, Iyy = kaydir_topla(Jy, g2, 1), kaydir_topla(Jx, g2, 0)
            Ixy = kaydir_topla(kaydir_topla(J, g1, 0), g1, 1)
            fark = np.sqrt((Ixx - Iyy) ** 2 + 4 * Ixy ** 2)
            lam = (Ixx + Iyy - fark) / 2          # en negatif öz değer: çizgiye dik ikinci türev
            obur = (Ixx + Iyy + fark) / 2
            guc = -lam * s ** 1.5
            ys, xs = np.nonzero((guc > en_iyi) & (guc > 0.02) & yakin & (np.abs(obur) < 0.6 * -lam))
            l, xx, yy, xy = lam[ys, xs], Ixx[ys, xs], Iyy[ys, xs], Ixy[ys, xs]
            nx, ny = xy, l - xx
            alt = np.abs(ny) + np.abs(nx) < 1e-9
            nx2, ny2 = l - yy, xy
            sec = nx2 ** 2 + ny2 ** 2 > nx ** 2 + ny ** 2
            nx, ny = np.where(sec, nx2, nx), np.where(sec, ny2, ny)
            b = np.sqrt(nx ** 2 + ny ** 2) + 1e-12
            nx, ny = np.where(alt, 1, nx / b), np.where(alt, 0, ny / b)
            t = -(Ix[ys, xs] * nx + Iy[ys, xs] * ny) / l
            d = 2.0 * s + 1.6
            c0 = J[ys, xs] if s < 1.2 else ornek_al(Jx, xs, ys)
            xa, ya, xb, yb = xs + d * nx, ys + d * ny, xs - d * nx, ys - d * ny
            ja, jb = ornek_al(J, xa, ya), ornek_al(J, xb, yb)
            z = c0 - np.maximum(ja, jb)
            yan = np.minimum(ornek_al(seyrek, xa, ya), ornek_al(seyrek, xb, yb))
            iyi = (yan > 0.5) & (np.abs(t * nx) <= 0.75) & (np.abs(t * ny) <= 0.75) & (z > 0.05)
            ys, xs = ys[iyi], xs[iyi]
            en_iyi[ys, xs] = guc[ys, xs]
            for f, v in zip(alan, (nx, ny, t, np.full(len(t), s), z)):
                f[ys, xs] = v[iyi]
        # gürültü eşiği: çim içindeki ince ölçek değişimi
        ince = J - bulanik(J, 1.0)
        ic = self.cim & (en_iyi == 0)
        self.gurultu = float(np.median(np.abs(ince[ic])) * 1.48) if ic.any() else 0.02
        esik = max(0.07, 2.2 * self.gurultu)
        ys, xs = np.nonzero((en_iyi > 0) & (alan[4] > esik))
        nx, ny, t, s, z = (f[ys, xs] for f in alan)
        # beyazlık: çizgi çimden daha az doygun olmalı (renkli forma, sarı yazı ayıklanır)
        c = rgb[ys, xs]
        mx, mn = c.max(1), c.min(1)
        doy = (mx - mn) / (mx + 1)
        gmed = np.median(rgb[self.cim], 0)
        doycim = (gmed.max() - gmed.min()) / (gmed.max() + 1)
        sicak = c[:, 0] - np.maximum(c[:, 1], c[:, 2])   # kırmızı/turuncu
        iyi = (doy < doycim * 0.98) & (sicak < 0.12 * mx + 6) & ~self.yok[ys, xs]
        ys, xs, nx, ny, t, s, z = (v[iyi] for v in (ys, xs, nx, ny, t, s, z))
        px, py = xs + t * nx, ys + t * ny
        # zincir: 8 komşulu bütünler; kısa olanlar (forma, bacak, gürültü) atılır
        m = np.zeros((self.h, self.w), bool)
        m[ys, xs] = True
        et, n = etiketle(genislet(m, 1))
        e = et[ys, xs]
        x0, x1 = np.full(n + 1, 1e9), np.full(n + 1, -1e9)
        y0, y1 = x0.copy(), x1.copy()
        np.minimum.at(x0, e, px)
        np.maximum.at(x1, e, px)
        np.minimum.at(y0, e, py)
        np.maximum.at(y1, e, py)
        boy = np.hypot(x1 - x0, y1 - y0)[e]
        birim = self.w / 1280
        iyi = boy > 12 * birim
        self.cx, self.cy = px[iyi], py[iyi]                       # alt piksel yer
        self.nx, self.ny = nx[iyi], ny[iyi]
        self.cs, self.cz = s[iyi], z[iyi]
        self.boy = boy[iyi]
        # iki yanda biraz ötede de yoğun çim olmalı: kale ağı, tribün, pano kenarı düşük ağırlık alır
        r = max(3, round(5 * birim))
        yog = kutu(cimf, r)
        o = 2.0 * self.cs + 2 + r
        yan = np.minimum(ornek_al(yog, self.cx + o * self.nx, self.cy + o * self.ny),
                         ornek_al(yog, self.cx - o * self.nx, self.cy - o * self.ny))
        self.temiz = np.clip((yan - 0.55) / 0.35, 0, 1)
        # çizgi iki yanından daha beyaz (daha az yeşil) olmalı: biçme şeridi ve ışık lekesi yalnız parlaktır
        o = np.maximum(2.0 * self.cs + 1.6, 3)
        yan = [ornek_al(self.yesillik, self.cx + v * o * self.nx, self.cy + v * o * self.ny) for v in (-1, 1)]
        self.ak = np.minimum(*yan) - ornek_al(self.yesillik, self.cx, self.cy)
        self.ca = (np.clip(self.boy / (60 * birim), 0.15, 1) * np.clip(self.cz / 0.25, 0.4, 1) * (0.1 + 0.9 * self.temiz)
                   * np.clip((self.ak - 0.012) / 0.045, 0.06, 1))
        self.yon = np.arctan2(self.nx, -self.ny) % math.pi        # çizgi yönü [0, pi)
        self.bolge_sec()

    def bolge_sec(self):
        """Birden çok yeşil bütün varsa (pano önündeki çim, koşu yolu içi) saha, çizgilerin bulunduğu bütündür."""
        n = int(self.bolge_et.max())
        if n < 2 or not len(self.cx):
            return
        e = genislet_et(self.bolge_et, self.cx, self.cy)
        w = self.ca * (self.boy > 60 * self.w / 1280)
        p = np.bincount(e, w, minlength=n + 1)
        p[0] = 0
        alan = np.bincount(self.bolge_et.ravel(), minlength=n + 1) + 1.0
        yogun = np.where(alan > 0.01 * self.w * self.h, p / alan, 0)
        if p.max() <= 0:
            return
        sec = np.nonzero((p > 0.25 * p.max()) | ((yogun > 0.25 * yogun.max()) & (p > 0.03 * p.max())))[0]
        self.bolge = np.isin(self.bolge_et, sec)
        tut = np.isin(e, sec)
        for a in ("cx", "cy", "nx", "ny", "cs", "cz", "boy", "ca", "temiz", "ak", "yon"):
            setattr(self, a, getattr(self, a)[tut])


def genislet_et(et, x, y):
    """Noktanın bölge etiketi; tam sınırdaysa iki piksel çevresine bakar."""
    h, w = et.shape
    xi, yi = np.round(x).astype(int), np.round(y).astype(int)
    e = np.zeros(len(x), int)
    for dx, dy in ((0, 0), (3, 0), (-3, 0), (0, 3), (0, -3)):
        v = et[np.clip(yi + dy, 0, h - 1), np.clip(xi + dx, 0, w - 1)]
        e = np.where(e > 0, e, v)
    return e


def dogru_bul(k, en_cok=24):
    """Uzun doğru parçaları: yönlü Hough + sıralı ayıklama + en küçük kareler. (a,b,c), uçlar, destek."""
    x, y, w, yon = k.cx, k.cy, k.ca, k.yon
    birim = k.w / 1280
    N = 180
    R = math.hypot(k.w, k.h)
    dr = 2.0
    nr = int(2 * R / dr) + 2
    kalan = np.ones(len(x), bool)
    cik_ = []
    th0 = (yon + math.pi / 2) % math.pi                        # normal açısı
    ofs = np.arange(-3, 4)
    b0 = np.round(th0 / math.pi * N).astype(int)
    kutular, oylar = [], []
    for o in ofs:
        b = b0 + o
        th = b * math.pi / N
        rho = x * np.cos(th) + y * np.sin(th)
        sar = (b < 0) | (b >= N)
        rho = np.where(sar, -rho, rho)
        b = b % N
        kutular.append(b * nr + np.round((rho + R) / dr).astype(int))
        oylar.append(w * (1 - abs(o) / 5))
    kutular, oylar = np.array(kutular), np.array(oylar)
    for _ in range(en_cok * 3):
        if kalan.sum() < 20 or len(cik_) >= en_cok:
            break
        A = np.bincount(kutular[:, kalan].ravel(), oylar[:, kalan].ravel(), minlength=N * nr).reshape(N, nr)
        A = A + 0.7 * (np.roll(A, 1, 1) + np.roll(A, -1, 1))
        i, j = np.unravel_index(A.argmax(), A.shape)
        th, rho = i * math.pi / N, j * dr - R
        a, b, c = math.cos(th), math.sin(th), -rho
        ok = False
        for tol, atol in ((5 * birim + 1, 8), (3 * birim + 0.5, 7), (1.6 * birim + 0.6, 6), (1.3 * birim + 0.6, 6)):
            d = a * x + b * y + c
            hizali = np.abs(a * k.nx + b * k.ny) > math.cos(math.radians(atol))
            s = kalan & (np.abs(d) < tol) & hizali
            if s.sum() < 12:
                ok = False
                break
            ww = w[s] / w[s].sum()
            mx, my = (ww * x[s]).sum(), (ww * y[s]).sum()
            X, Y = x[s] - mx, y[s] - my
            sxx, syy, sxy = (ww * X * X).sum(), (ww * Y * Y).sum(), (ww * X * Y).sum()
            t = 0.5 * math.atan2(2 * sxy, sxx - syy)
            a, b = -math.sin(t), math.cos(t)
            c = -(a * mx + b * my)
            ok = True
        if not ok:
            # bu tepe işe yaramaz: komşu pikselleri düş, sürdür
            d = math.cos(th) * x + math.sin(th) * y - rho
            hz = np.abs(math.cos(th) * k.nx + math.sin(th) * k.ny) > 0.99
            bos = kalan & (np.abs(d) < 3) & hz
            if not bos.any():
                break
            kalan &= ~bos
            continue
        u = -b * x[s] + a * y[s]                                # doğru boyunca konum
        us = np.sort(u)
        p0, p1 = np.percentile(us, [1, 99])
        dolu = len(np.unique(np.round(us / 2))) * 2.0            # dolu uzunluk (px)
        d = a * x + b * y + c
        kalan &= ~((np.abs(d) < 3.0 * birim + 0.5) & (np.abs(a * k.nx + b * k.ny) > math.cos(math.radians(12))))
        if dolu < 26 * birim or dolu < 0.25 * (p1 - p0):
            continue
        cik_.append({"l": (a, b, c), "uc": ((-b * p0 - a * c, a * p0 - b * c), (-b * p1 - a * c, a * p1 - b * c)),
                     "destek": float(min(dolu, p1 - p0) * (0.05 + w[s].mean())), "boy": float(p1 - p0)})
    cik_.sort(key=lambda q: -q["destek"])
    return cik_


# ---------------- kamera ----------------
# İç gösterim: P = R (X - C), x sağ, y aşağı, z ileri (metre). u = f·x/z·(1+k1·r²), görüntü ortasından piksel.

def capraz(v):
    z = np.zeros(v.shape[:-1])
    return np.stack([np.stack([z, -v[..., 2], v[..., 1]], -1), np.stack([v[..., 2], z, -v[..., 0]], -1),
                     np.stack([-v[..., 1], v[..., 0], z], -1)], -2)


def donme(w):
    """Rodrigues, (...,3) -> (...,3,3)."""
    a = np.linalg.norm(w, axis=-1)[..., None, None]
    K = capraz(w)
    a = np.maximum(a, 1e-12)
    return np.eye(3) + np.sin(a) / a * K + (1 - np.cos(a)) / a ** 2 * (K @ K)


class Kameralar:
    """N kameralık küme; R (N,3,3), C (N,3), f (N), k1 (N)."""

    def __init__(self, R, C, f, k1=None):
        self.R, self.C, self.f = np.asarray(R, float), np.asarray(C, float), np.asarray(f, float)
        self.k1 = np.zeros(len(self.f)) if k1 is None else np.asarray(k1, float)

    def __len__(self):
        return len(self.f)

    def sec(self, i):
        i = np.atleast_1d(i) if not isinstance(i, slice) else i
        return Kameralar(self.R[i], self.C[i], self.f[i], self.k1[i])

    @staticmethod
    def birlestir(ks):
        ks = [k for k in ks if k is not None and len(k)]
        if not ks:
            return None
        return Kameralar(*(np.concatenate([getattr(k, a) for k in ks]) for a in ("R", "C", "f", "k1")))

    def kamerada(self, X):
        """X (M,3) -> (N,M,3) kamera koordinatı."""
        n = len(self)
        P = (self.R.reshape(-1, 3) @ X.T).reshape(n, 3, -1).transpose(0, 2, 1)
        return P - np.einsum("nij,nj->ni", self.R, self.C)[:, None]

    def yansit(self, X):
        """(N,M,2) merkezli piksel, (N,M) derinlik."""
        P = self.kamerada(X)
        z = P[..., 2]
        g = np.where(z > 0.3, z, 0.3)
        x, y = P[..., 0] / g, P[..., 1] / g
        c = self.f[:, None] * (1 + self.k1[:, None] * (x * x + y * y))
        return np.stack([x * c, y * c], -1), z

    def isin(self, uv):
        """Merkezli piksel (M,2) -> dünya yönü (N,M,3)."""
        x = uv[None, :, 0] / self.f[:, None]
        y = uv[None, :, 1] / self.f[:, None]
        x0, y0 = x, y
        if np.any(self.k1):
            for _ in range(6):
                c = 1 + self.k1[:, None] * (x * x + y * y)
                x, y = x0 / c, y0 / c
        d = np.stack([x, y, np.ones_like(x)], -1)
        return d @ self.R

    def yere(self, uv, yuk=0.0):
        """Merkezli piksel -> y=yuk düzleminde (N,M,2) x,z; ufkun üstü nan."""
        d = self.isin(uv)
        with np.errstate(all="ignore"):
            t = (yuk - self.C[:, None, 1]) / d[..., 1]
        t = np.where((d[..., 1] < -1e-6) & (t > 0), t, np.nan)
        return np.stack([self.C[:, None, 0] + t * d[..., 0], self.C[:, None, 2] + t * d[..., 2]], -1)

    def yuvarlanma(self):
        return np.degrees(np.arctan2(self.R[:, 0, 1], -self.R[:, 1, 1]))

    def ikiz(self):
        """Sahanın 180° bakışığı: aynı görüntüyü veren öteki kamera."""
        D = np.diag([-1.0, 1.0, -1.0])
        return Kameralar(self.R @ D, self.C @ D, self.f, self.k1)


def donme_kur(r1, r3):
    """Dünya x ve z eksenlerinin kameradaki yönlerinden (N,3) geçerli dönmeler; y ekseni görüntüde yukarı bakar."""
    r2 = np.cross(r3, r1)
    ters = r2[:, 1] > 0
    r2 = np.where(ters[:, None], -r2, r2)
    r2 /= np.linalg.norm(r2, axis=1, keepdims=True) + 1e-12
    r3 = np.cross(r1, r2)
    return np.stack([r1, r2, r3], -1)       # sütunlar: dünya eksenleri


class Cozucu:
    """Çizgi piksellerinden kamera: aday üretimi, puanlama, eniyileme."""

    def __init__(self, kare, saha):
        self.k = kare
        self.mrk = np.array([(kare.w - 1) / 2, (kare.h - 1) / 2])
        self.birim = kare.w / 1280
        self.saha_ver(saha)
        self.haritalar()
        self.uv = np.c_[kare.cx, kare.cy] - self.mrk
        n = len(self.uv)
        rs = np.random.default_rng(7)
        w = kare.ca * np.clip(kare.boy / (120 * self.birim), 0.2, 1)
        m = min(700, n)
        self.alt = rs.choice(n, m, replace=False, p=w / w.sum()) if n else np.zeros(0, int)
        ys, xs = np.nonzero(kare.bolge)
        b = rs.choice(len(ys), min(300, len(ys)), replace=False)
        self.bolge_uv = np.c_[xs[b], ys[b]] - self.mrk

    def saha_ver(self, saha):
        self.s = saha
        self.kaba = saha.ornekle(2.2, 1.6)
        self.seyrek = saha.ornekle(5.5, 3.0)
        self.ince = saha.ornekle(0.8, 0.5)

    def haritalar(self):
        """Yön dilimlerine göre en yakın çizgi pikseli haritaları (yarım boyda)."""
        k = self.k
        self.HB = HB = 2
        self.hh, self.hw = k.h // HB + 1, k.w // HB + 1
        self.D = 12                                            # yön dilimi (15°)
        self.RY = max(8, int(round(26 * self.birim / HB)))
        self.uzak = np.empty((self.D, self.hh, self.hw), np.float32)
        self.dizin = np.empty((self.D, self.hh, self.hw), np.int32)
        gx = np.clip(np.round(k.cx / HB).astype(int), 0, self.hw - 1)
        gy = np.clip(np.round(k.cy / HB).astype(int), 0, self.hh - 1)
        for d in range(self.D):
            o = (d + 0.5) * math.pi / self.D
            f = np.abs((k.yon - o + math.pi / 2) % math.pi - math.pi / 2)
            s = np.nonzero(f < math.radians(16))[0]
            s = s[np.argsort(k.ca[s])]                         # güçlü piksel üste yazar
            m = np.zeros((self.hh, self.hw), bool)
            no = np.full(self.hh * self.hw, -1, np.int32)
            m[gy[s], gx[s]] = True
            no[gy[s] * self.hw + gx[s]] = s
            u, i = en_yakin_harita(m, self.RY)
            self.uzak[d] = u * HB
            self.dizin[d] = np.where(i >= 0, no[np.maximum(i, 0)], -1)
        b = k.bolge[::HB, ::HB]
        self.sinif = np.zeros((self.hh, self.hw), np.uint8)    # 1: saha bölgesi
        self.sinif[:b.shape[0], :b.shape[1]] = b
        self.sinif[-1], self.sinif[:, -1] = 0, 0
        # çimin yerel yoğunluğu: oyuncu ya da ağ arkasındaki örnek eksik sayılmaz
        c = kutu(k.cim.astype(np.float32), 1)[::HB, ::HB]
        self.cimli = np.zeros((self.hh, self.hw), bool)
        self.cimli[:c.shape[0], :c.shape[1]] = c > 0.3

    def _izdusum(self, km, X, T, adim):
        """Örneklerin pikseli, görüntüdeki yönü ve aralığı."""
        n = len(km)
        P = km.kamerada(X)
        z = P[..., 2]
        g = np.where(z > 0.5, z, 0.5)
        x, y = P[..., 0] / g, P[..., 1] / g
        d = (km.R.reshape(-1, 3) @ T.T).reshape(n, 3, -1)
        dx = (d[:, 0] - x * d[:, 2]) / g
        dy = (d[:, 1] - y * d[:, 2]) / g
        f = km.f[:, None]
        c = f * (1 + km.k1[:, None] * (x * x + y * y)) if np.any(km.k1) else f
        u, v = x * c + self.mrk[0], y * c + self.mrk[1]
        bx = np.hypot(dx, dy) * f * adim
        yon = np.arctan2(dy, dx) % math.pi
        ic = (z > 0.5) & (u > 1) & (v > 1) & (u < self.k.w - 2) & (v < self.k.h - 2)
        # çizginin görünen kalınlığı (px): yerdeki 12 cm'nin bakış açısıyla basılmış hali
        kal = CIZGI_K * f * f * km.C[:, None, 1] / g ** 3 / np.maximum(np.hypot(dx, dy) * f, 1e-6)
        return u, v, yon, bx, ic, kal

    def _harita_yeri(self, u, v, yon, ic):
        iu = np.where(ic, u, 0).astype(np.int32) // self.HB
        iv = np.where(ic, v, 0).astype(np.int32) // self.HB
        b = np.minimum((yon * (self.D / math.pi)).astype(np.int32), self.D - 1)
        return b, iv, iu

    def ileri_puan(self, km, ornek, tau, parca=6000):
        """Model -> görüntü: görünen çizgi örneklerinin çizgi pikseline yakınlığı."""
        X, T, A, _ = ornek
        F = np.empty(len(km))
        for i in range(0, len(km), parca):
            q = km.sec(slice(i, i + parca))
            u, v, yon, bx, ic, kal = self._izdusum(q, X, T, A)
            b, iv, iu = self._harita_yeri(u, v, yon, ic)
            w = np.minimum(bx, 14 * self.birim) * ic
            w = w * np.clip((kal / self.birim - 0.25) / 0.6, 0.05, 1)      # çok ince görünen çizgi güvenle aranamaz
            bol = self.sinif[iv, iu] > 0
            uz = self.uzak[b, iv, iu]
            es = np.where(bol, 1 - np.minimum(uz, tau) / tau, 0)
            wt = w * np.where(bol, np.where(self.cimli[iv, iu] | (es > 0.5), 1.0, 0.35), 0.3)
            F[i:i + parca] = (wt * es).sum(1) / (wt.sum(1) + 60 * self.birim)
        return F

    def bolge_puan(self, km):
        """Çim bölgesi modelin sahasına (kenar payıyla) düşüyor mu?"""
        g = km.yere(self.bolge_uv)
        ic = (np.abs(g[..., 0]) < self.s.L / 2 + 9) & (np.abs(g[..., 1]) < self.s.W / 2 + 9)
        return (ic & np.isfinite(g[..., 0])).mean(1)

    def geri(self, km, uv):
        """Görüntü -> model: her çizgi pikselinin en yakın model çizgisine piksel uzaklığı ve parça no (N,M)."""
        g = km.yere(uv)
        gg = np.nan_to_num(np.clip(g, -400, 400), nan=400.0)
        q, _ = self.s.en_yakin(gg)                             # (N,M,S,2)
        N, M, S, _ = q.shape
        Q = np.zeros((N, M * S, 3))
        Q[..., 0], Q[..., 2] = q[..., 0].reshape(N, -1), q[..., 1].reshape(N, -1)
        rc = np.einsum("nij,nj->ni", km.R, km.C)[:, None]
        P = Q @ km.R.transpose(0, 2, 1) - rc
        z = np.maximum(P[..., 2], 0.3)
        x, y = P[..., 0] / z, P[..., 1] / z
        c = km.f[:, None] * (1 + km.k1[:, None] * (x * x + y * y))
        u = (x * c).reshape(N, M, S) - uv[None, :, None, 0]
        v = (y * c).reshape(N, M, S) - uv[None, :, None, 1]
        d2 = u * u + v * v
        j = d2.argmin(2)
        return np.sqrt(np.take_along_axis(d2, j[..., None], 2)[..., 0]), j

    def geri_puan(self, km, tau, parca=40):
        """Görünen çizgi piksellerinin modelde karşılığı olan payı."""
        uv = self.uv[self.alt]
        B = np.empty(len(km))
        for i in range(0, len(km), parca):
            d, _ = self.geri(km.sec(slice(i, i + parca)), uv)
            B[i:i + parca] = (1 - np.minimum(d, tau) / tau).mean(1)
        return B

    # ---- aday üretimi ----
    def adaylar(self, dogrular, yuvlar=(0, -1.2, 1.2, -2.6, 2.6)):
        w = self.k.w
        if len(dogrular) < 3:
            return None
        L = np.array([q["l"] for q in dogrular])
        L[:, 2] += L[:, 0] * self.mrk[0] + L[:, 1] * self.mrk[1]          # görüntü ortasına taşı
        des = np.array([q["destek"] for q in dogrular])
        K = len(L)
        s = self.s
        yat = np.abs(s.p0[:, 1] - s.p1[:, 1]) < 1e-6                       # x yönlü çizgiler
        zd = np.unique(np.round(s.p0[yat, 1], 3))
        xd = np.unique(np.round(s.p0[~yat, 0], 3))
        ZP = np.array([(a, b) for a in zd for b in zd if a != b])
        XP = np.array([(a, b) for a in xd for b in xd if a != b])
        ij = np.array([(i, j) for i in range(K) for j in range(i + 1, K)])
        V = np.cross(L[ij[:, 0]], L[ij[:, 1]])
        V /= np.linalg.norm(V[:, :2], axis=1, keepdims=True) + 1e-9
        fa, fu = 0.55 * w, 8.0 * w
        cikan = []

        def egim(R, f):
            """Doğruların geçtiği düzlemlerin dünya normali (N,K,3)."""
            n = np.stack([L[None, :, 0] * f[:, None], L[None, :, 1] * f[:, None],
                          np.broadcast_to(L[None, :, 2], (len(f), K))], -1)
            return n @ R

        def ekle(R, f, Cy, Cx, Cz):
            iyi = (Cy > 1.5) & (Cy < 75) & (np.abs(Cx) < 170) & (np.abs(Cz) < 150)
            if iyi.any():
                cikan.append(Kameralar(R[iyi], np.c_[Cx, Cy, Cz][iyi], f[iyi]))

        def uygun(R):
            up = R[:, :, 1]
            yuv = np.degrees(np.arctan2(up[:, 0], -up[:, 1]))
            return (np.abs(yuv) < 9) & (up[:, 2] < 0.12) & (up[:, 2] > -0.93)

        def yon(v, f):
            r = np.stack([v[:, 0] / f, v[:, 1] / f, v[:, 2]], -1)
            return r / np.linalg.norm(r, axis=1, keepdims=True)

        def coz22(R, f, ab, cd, tol):
            """ab: x yönlü iki doğru, cd: z yönlü iki doğru; iki ayrı yükseklik kestirimi tutmalı."""
            if not len(f):
                return
            m = egim(R, f)
            n = np.arange(len(f))
            with np.errstate(all="ignore"):
                ta, tb = (m[n, ab[:, i], 1] / m[n, ab[:, i], 2] for i in (0, 1))
                tc, td = (m[n, cd[:, i], 1] / m[n, cd[:, i], 0] for i in (0, 1))
                y1 = (ZP[:, 0] - ZP[:, 1])[None] / (ta - tb)[:, None]
                y2 = (XP[:, 0] - XP[:, 1])[None] / (tc - td)[:, None]
                y1 = np.where((y1 > 1.5) & (y1 < 75), y1, np.nan)
                y2 = np.where((y2 > 1.5) & (y2 < 75), y2, np.nan)
                for i in range(0, len(f), 1500):
                    o = np.abs(np.log(y1[i:i + 1500, :, None] / y2[i:i + 1500, None, :])) < tol
                    r, p, q = np.nonzero(o)
                    r = r + i
                    Cy = np.sqrt(y1[r, p] * y2[r, q])
                    Cz = ZP[p].mean(1) - (ta[r] + tb[r]) / 2 * Cy
                    Cx = XP[q].mean(1) - (tc[r] + td[r]) / 2 * Cy
                    ekle(R[r], f[r], Cy, Cx, Cz)

        def coz21(R, f, ab, c, xmi):
            """ab: aynı yönlü iki doğru, c: öteki yönden tek doğru (yükseklik denetimi yok)."""
            if not len(f):
                return
            m = egim(R, f)
            n = np.arange(len(f))
            e, o = (2, 0) if xmi else (0, 2)
            AP, od = (ZP, xd) if xmi else (XP, zd)
            with np.errstate(all="ignore"):
                ta, tb = (m[n, ab[:, i], 1] / m[n, ab[:, i], e] for i in (0, 1))
                tc = m[n, c, 1] / m[n, c, o]
                y = (AP[:, 0] - AP[:, 1])[None] / (ta - tb)[:, None]
                r, p = np.nonzero((y > 2.5) & (y < 60) & np.isfinite(tc)[:, None])
            q = np.tile(np.arange(len(od)), len(r))
            r, p = np.repeat(r, len(od)), np.repeat(p, len(od))
            Cy = y[r, p]
            Ca = AP[p].mean(1) - (ta[r] + tb[r]) / 2 * Cy
            Cb = od[q] - tc[r] * Cy
            ekle(R[r], f[r], Cy, Cb if xmi else Ca, Ca if xmi else Cb)

        # 1) iki kaçış noktası: odak ve yuvarlanma kapalı biçimde
        a, b = (q.ravel() for q in np.meshgrid(np.arange(len(ij)), np.arange(len(ij)), indexing="ij"))
        ayri = (ij[a][:, :, None] != ij[b][:, None, :]).all((1, 2))
        a, b = a[ayri], b[ayri]
        with np.errstate(all="ignore"):
            f2 = -(V[a, 0] * V[b, 0] + V[a, 1] * V[b, 1]) / (V[a, 2] * V[b, 2])
        iyi = np.isfinite(f2) & (f2 > fa ** 2) & (f2 < fu ** 2)
        a, b, f = a[iyi], b[iyi], np.sqrt(f2[iyi])
        if len(a):
            R = donme_kur(yon(V[a], f), yon(V[b], f))
            iyi = uygun(R)
            coz22(R[iyi], f[iyi], ij[a[iyi]], ij[b[iyi]], 0.22)

        # 2) bir kaçış noktası + öteki yönden tek doğru, yuvarlanma 0
        n1 = min(K, 8)
        cift = np.array([i for i, (p, q) in enumerate(ij) if p < n1 and q < n1])
        a, c = (q.ravel() for q in np.meshgrid(cift, np.arange(n1), indexing="ij"))
        ayri = (ij[a] != c[:, None]).all(1)
        a, c = a[ayri], c[ayri]
        a0, c0 = a, c
        for yuv in np.radians(yuvlar):
            cs, sn = math.cos(yuv), math.sin(yuv)                        # yuvarlanma kadar döndürülmüş görüntü
            Ls = np.c_[L[:, 0] * cs + L[:, 1] * sn, -L[:, 0] * sn + L[:, 1] * cs, L[:, 2]]
            Vs = np.c_[V[:, 0] * cs + V[:, 1] * sn, -V[:, 0] * sn + V[:, 1] * cs, V[:, 2]]
            a, c = a0, c0
            with np.errstate(all="ignore"):
                u1, v1 = Vs[a, 0] / Vs[a, 2], Vs[a, 1] / Vs[a, 2]
                u2 = -(Ls[c, 1] * v1 + Ls[c, 2]) / Ls[c, 0]
                f2 = -(u1 * u2 + v1 * v1)
            iyi = np.isfinite(f2) & (f2 > fa ** 2) & (f2 < fu ** 2) & (np.abs(u1) < 60 * w) & (np.abs(u2) < 60 * w)
            a, c, u1, v1, u2, f = a[iyi], c[iyi], u1[iyi], v1[iyi], u2[iyi], np.sqrt(f2[iyi])
            if not len(a):
                continue
            geri_don = np.array([[cs, sn, 0], [-sn, cs, 0], [0, 0, 1.0]])
            r1 = yon(np.c_[u1, v1, np.ones(len(a))], f) @ geri_don
            r3 = yon(np.c_[u2, v1, np.ones(len(a))], f) @ geri_don
            for xmi in (True, False):
                R = donme_kur(r1, r3) if xmi else donme_kur(r3, r1)
                o = uygun(R)
                coz21(R[o], f[o], ij[a[o]], c[o], xmi)

        # 3) bir kaçış noktası + odak taraması (kale arkası, tam yan bakış: ikinci kaçış noktası sonsuzda)
        fg = np.geomspace(0.65 * w, 6.5 * w, 20)
        n3 = min(K, 10)
        cift = np.array([i for i, (p, q) in enumerate(ij) if p < n3 and q < n3 and abs(V[i, 2]) > 1e-9])
        a = np.repeat(cift, len(fg))
        f = np.tile(fg, len(cift))
        u1, v1 = V[a, 0] / V[a, 2], V[a, 1] / V[a, 2]
        r1 = yon(np.c_[u1, v1, np.ones(len(a))], f)
        up = np.c_[np.zeros(len(a)), -f, v1]
        up /= np.linalg.norm(up, axis=1, keepdims=True)
        r3 = np.cross(r1, up)
        mid = np.array([np.mean(q["uc"], 0) for q in dogrular]) - self.mrk
        vv = np.stack([r3[:, 0] * f, r3[:, 1] * f, r3[:, 2]], -1)
        dy = vv[:, None, :2] - vv[:, None, 2:] * mid[None]                   # orta noktadan kaçış noktasına yön
        dy /= np.linalg.norm(dy, axis=-1, keepdims=True) + 1e-12
        sap = np.abs((dy * L[None, :, :2]).sum(-1))
        sap[:, n3:] = 9
        n = np.arange(len(a))
        sap[n, ij[a, 0]] = 9
        sap[n, ij[a, 1]] = 9
        uy = sap < math.sin(math.radians(2.2))
        ciftler, tekler = [], []
        for i in np.nonzero(uy.any(1))[0]:
            c = np.nonzero(uy[i])[0]
            ciftler += [(i, c[p], c[q]) for p in range(len(c)) for q in range(p + 1, len(c))]
            tekler += [(i, p) for p in c if des[p] > 25 * self.birim]
        for xmi in (True, False):
            R = donme_kur(r1, r3) if xmi else donme_kur(r3, r1)
            o = uygun(R)
            if ciftler:
                I = np.array(ciftler)
                I = I[o[I[:, 0]]]
                bir, iki = ij[a[I[:, 0]]], I[:, 1:]
                coz22(R[I[:, 0]], f[I[:, 0]], bir if xmi else iki, iki if xmi else bir, 0.12)
            if K <= 5 and tekler:
                I = np.array(tekler)
                I = I[o[I[:, 0]]]
                coz21(R[I[:, 0]], f[I[:, 0]], ij[a[I[:, 0]]], I[:, 1], xmi)
        return Kameralar.birlestir(cikan)

    def benzersiz(self, km, puan, en_cok, esik):
        """Puan sırasına göre; yerde birbirine çok yakın sonuç veren adayları teke indirir."""
        ref = np.array([(-.35, 0), (.35, 0), (0, .27), (0, -.11), (-.3, .27), (.3, .27)]) * self.k.w
        g = np.nan_to_num(np.clip(km.yere(ref), -300, 300), nan=300.0)
        g = np.where((np.median(g[..., 0], 1) < 0)[:, None, None], -g, g).reshape(len(km), -1)   # ikizler aynı sayılır
        al = []
        G = np.empty((en_cok, g.shape[1]))
        for i in np.argsort(-puan):
            if al and (np.median(np.abs(G[:len(al)] - g[i]), 1) < esik).any():
                continue
            G[len(al)] = g[i]
            al.append(i)
            if len(al) >= en_cok:
                break
        return np.array(al, int)

    # ---- eniyileme ----
    def _adim(self, km, X, hedef, nrm, w, onsel, k1_acik, lam, ek=None):
        """Bir Levenberg-Marquardt adımı. X (N,M,3) dünya, hedef ve nrm (N,M,2) piksel, w (N,M)."""
        rc = np.einsum("nij,nj->ni", km.R, km.C)[:, None]
        P = X @ km.R.transpose(0, 2, 1) - rc
        z = np.maximum(P[..., 2], 0.3)
        x, y = P[..., 0] / z, P[..., 1] / z
        f, k1 = km.f[:, None], km.k1[:, None]
        r2 = x * x + y * y
        c = 1 + k1 * r2
        nx, ny = nrm[..., 0], nrm[..., 1]
        e = nx * (f * x * c - hedef[..., 0]) + ny * (f * y * c - hedef[..., 1])
        s = nx * x + ny * y
        ax = f * (nx * c + 2 * k1 * x * s)
        ay = f * (ny * c + 2 * k1 * y * s)
        gP = np.stack([ax / z, ay / z, -(ax * x + ay * y) / z], -1)       # de/dP
        sut = [np.cross(P, gP), -(gP @ km.R), (f * c * s)[..., None]]     # dönme (P' = P + w×P), konum, log f
        if k1_acik:
            sut.append((f * r2 * s)[..., None])
        if ek is not None:                                                # saha ölçüsü: noktayı kaydıran ek bilinmeyenler
            sut.append(np.einsum("nmi,mqi->nmq", gP @ km.R, ek))
        J = np.concatenate(sut, -1)
        JW = J * w[..., None]
        A = JW.transpose(0, 2, 1) @ J
        b = -(JW * e[..., None]).sum(1)
        m = A.shape[-1]
        # yuvarlanma önseli: görüntü ekseni çevresinde dönme ≈ yuvarlanma
        yuv = np.radians(km.yuvarlanma())
        q = onsel / math.radians(2.5) ** 2
        A[:, 2, 2] += q
        b[:, 2] -= q * yuv
        if k1_acik:
            A[:, 7, 7] += onsel / 0.06 ** 2
            b[:, 7] -= onsel * km.k1 / 0.06 ** 2
        H = A.copy()
        i = np.arange(m)
        A[:, i, i] += lam * A[:, i, i] + 1e-9
        try:
            h = np.linalg.solve(A, b[..., None])[..., 0]
        except np.linalg.LinAlgError:
            h = np.stack([np.linalg.lstsq(A[j], b[j], rcond=None)[0] for j in range(len(A))])
        h = np.nan_to_num(h)
        if ek is not None:
            self.son_ek = np.clip(h[0, -ek.shape[1]:], -1.5, 1.5)
        h[:, :3] = np.clip(h[:, :3], -0.12, 0.12)
        h[:, 3:6] = np.clip(h[:, 3:6], -8, 8)
        h[:, 6] = np.clip(h[:, 6], -0.25, 0.25)
        yk = km.k1 + (np.clip(h[:, 7], -0.05, 0.05) if k1_acik else 0)
        C = km.C + h[:, 3:6]
        C[:, 1] = np.maximum(C[:, 1], 1.0)
        return Kameralar(donme(h[:, :3]) @ km.R, C, km.f * np.exp(h[:, 6]), np.clip(yk, -0.35, 0.35)), e, H

    def toplu_lm(self, km, taular, ornek=None, onsel=6.0):
        """Model örneği -> en yakın (yönü tutan) çizgi pikseli; bütün adaylar birlikte."""
        X, T, A, _ = ornek or self.kaba
        k = self.k
        for tau in taular:
            u, v, yon, bx, ic, kal = self._izdusum(km, X, T, A)
            d = self.dizin[self._harita_yeri(u, v, yon, ic)]
            var = ic & (d >= 0)
            d = np.maximum(d, 0)
            hedef = self.uv[d]
            nr = np.stack([-np.sin(yon), np.cos(yon)], -1)
            e = nr[..., 0] * (u - self.mrk[0] - hedef[..., 0]) + nr[..., 1] * (v - self.mrk[1] - hedef[..., 1])
            w = np.minimum(bx, 10 * self.birim) / 10 * var * k.ca[d] / (1 + (e / (tau / 2)) ** 2) ** 2 * (np.abs(e) < tau)
            km = self._adim(km, np.broadcast_to(X[None], u.shape + (3,)), hedef, nr, w, onsel, False, 1e-3)[0]
        return km

    def ince_lm(self, km, taular, k1_acik=False, onsel=30.0, ipucu=None, en_cok=None, olcu=(), vurgu=None):
        """Çizgi pikseli -> en yakın model çizgisi; tek kamera, tüm piksellerle. ipucu: (X, uv, sigma).
        olcu: serbest bırakılan saha ölçüleri ("L", "W"); çözüm sürerken self.s değişir. vurgu: ağır basan çizginin adı."""
        k = self.k
        w = np.zeros(0)
        H = np.eye(7)
        uv, ca, knx, kny = self.uv, k.ca, k.nx, k.ny
        if en_cok and len(uv) > en_cok:
            i = np.linspace(0, len(uv) - 1, en_cok).astype(int)
            uv, ca, knx, kny = uv[i], ca[i] * len(uv) / en_cok, knx[i], kny[i]
        for tau in taular:
            g = km.yere(uv)[0]
            iyi = np.isfinite(g[:, 0]) & (np.abs(g[:, 0]) < self.s.L / 2 + 15) & (np.abs(g[:, 1]) < self.s.W / 2 + 15)
            d, j = self.geri(km, uv[iyi])
            q, t = self.s.en_yakin(g[iyi])
            n = np.arange(len(q))
            q, t = q[n, j[0]], t[n, j[0]]
            ek = None
            if olcu:
                ek = np.zeros((len(q), len(olcu), 3))
                tac = j[0] < 2
                kale = (j[0] > 2) & (j[0] != len(self.s.p0))
                for i, a in enumerate(olcu):
                    ek[:, i, 0 if a == "L" else 2] = np.where(kale if a == "L" else tac, 0.5 * np.sign(q[:, 0 if a == "L" else 1]), 0)
            X = np.c_[q[:, 0], np.zeros(len(q)), q[:, 1]]
            T = np.c_[t[:, 0], np.zeros(len(q)), t[:, 1]]
            dd = (km.yansit(X + 0.05 * T)[0] - km.yansit(X)[0])[0]
            dd /= np.linalg.norm(dd, axis=1, keepdims=True) + 1e-12
            nr = np.c_[-dd[:, 1], dd[:, 0]]
            hiza = np.abs(nr[:, 0] * knx[iyi] + nr[:, 1] * kny[iyi])
            e = d[0]
            w = ca[iyi] * (e < tau) * (hiza > math.cos(math.radians(14))) / (1 + (e / (0.5 * tau)) ** 2) ** 2
            if vurgu:
                w = np.where(j[0] == self.s.adlar.index(vurgu), 12 * w, w)
            hdf = uv[iyi]
            if ipucu is not None:
                Xi, ui, si = ipucu
                m = len(Xi)
                X, hdf = np.r_[X, Xi, Xi], np.r_[hdf, ui, ui]
                nr = np.r_[nr, np.tile([1.0, 0], (m, 1)), np.tile([0, 1.0], (m, 1))]
                ei = np.linalg.norm(km.yansit(Xi)[0][0] - ui, axis=1)
                wi = 1 / si ** 2 / (1 + (ei / (3 * si)) ** 2)
                w = np.r_[w, wi, wi]
            km, _, H = self._adim(km, X[None], hdf[None], nr[None], w[None], onsel, k1_acik, 1e-4, ek)
            if olcu:
                h = dict(zip(olcu, self.son_ek))
                self.saha_ver(Saha(np.clip(self.s.L + h.get("L", 0), 94, 116), np.clip(self.s.W + h.get("W", 0), 58, 80)))
        self.son_H = H[0]
        self.son_n = float(w.sum())
        return km

    def kale_maskesi(self, km, pay=0.35):
        """Kale + ağ hacminin görüntüdeki dışbükey zarfı (iki kale)."""
        m = Image.new("1", (self.k.w, self.k.h))
        ciz = ImageDraw.Draw(m)
        for s in (1, -1):
            x0, x1 = s * (self.s.L / 2 - pay), s * (self.s.L / 2 + 2.6)
            K = np.array([(x, y, z) for x in (x0, x1) for y in (0, KALE_YUK + pay)
                          for z in (-KALE_YARI - pay, KALE_YARI + pay)])
            p, z = km.yansit(K)
            q = p[0] + self.mrk
            if (z[0] < 1).any() or q[:, 0].max() < 0 or q[:, 0].min() > self.k.w or q[:, 1].max() < 0 or q[:, 1].min() > self.k.h:
                continue
            ciz.polygon([tuple(v) for v in disbukey(q)], fill=1)
        return np.array(m)

    def olc(self, km, tau=3.0):
        """Tek kameranın son ölçüsü: ileri, geri, piksel hatası, görülen çizgi parçaları."""
        t = tau * max(0.75, self.birim)
        k = self.k
        X, T, A, N = self.ince
        u, v, yon, bx, ic, kal = self._izdusum(km, X, T, A)
        yer = self._harita_yeri(u, v, yon, ic)
        kd = self.kale_maskesi(km)
        iv, iu = yer[1][0], yer[2][0]
        gor = ic[0] & (self.sinif[iv, iu] > 0) & ~kd[np.minimum(iv * self.HB, k.h - 1), np.minimum(iu * self.HB, k.w - 1)]
        es = self.uzak[yer][0] < 1.6 * t
        say = gor & (self.cimli[iv, iu] | es)
        w = bx[0] * say * np.clip((kal[0] / self.birim - 0.3) / 0.6, 0, 1)
        ileri = float((w * es).sum() / (w.sum() + 60 * self.birim))
        parca = {}
        for i, ad in enumerate(self.s.adlar):
            m = N == i
            if w[m].sum() > 25 * self.birim:
                parca[ad] = (float((w * es)[m].sum() / w[m].sum()), float(w[m].sum()))
        # geri: uzun çizgi piksellerinin modelde karşılığı olan payı. Modelin sahası dışına düşen de açıklanmamış sayılır
        # (yoksa alçak bir kamera çizgileri saha dışında bırakıp temiz görünür); kale ve ağ hacmi hesaba katılmaz
        disi = ~kd[np.clip(np.round(k.cy).astype(int), 0, k.h - 1), np.clip(np.round(k.cx).astype(int), 0, k.w - 1)]
        uz = disi & (k.boy > UZUN * self.birim)
        if uz.sum() < 200:
            uz = disi & (k.boy > 40 * self.birim)
        geri, hata, ince = 0.0, 9.0, 0.0
        if uz.sum() > 20:
            d, ca = self.geri(km, self.uv[uz])[0][0], k.ca[uz]
            geri = float((ca * (d < 1.6 * t)).sum() / ca.sum())
            ince = float((ca * (d < 0.5 * t)).sum() / ca.sum())
            y = d[d < 1.6 * t]
            hata = float(np.sqrt(np.mean(y ** 2))) if len(y) else 9.0
        B = float(self.bolge_puan(km)[0])
        S = math.sqrt(max(ileri, 0) * max(geri, 0)) * (0.4 + 0.6 * B) * float(fizik(km)[0])
        return {"S": S, "ileri": ileri, "geri": geri, "bolge": B, "hata_px": hata, "parca": parca, "n": int(uz.sum()),
                "ince": ince}

    def parlat(self, km, ipucu=None):
        """Bütün piksellerle son oturtma; mercek bükülmesi (k1) yalnız belirgin iyileştirirse açılır."""
        b = self.birim
        # iki başlangıç: dar (yerinde ince ayar) ve geniş (hafif kaymış bir çizgi de çekime girsin, aykırı sayılmasın)
        eniyi = None
        for tau in ((5, 3.5, 2.5, 2, 2), [20 * 0.88 ** i for i in range(18)] + [2, 2]):
            q = self.ince_lm(km, [t * b + 0.5 for t in tau], ipucu=ipucu, en_cok=4000)
            o = self.olc(q)
            P = oturma(o)
            if eniyi is None or P > eniyi[0]:
                eniyi = (P, q, o, self.son_H, self.son_n)
        _, q, o, H, n = eniyi
        q1 = self.ince_lm(q, [t * b + 0.5 for t in (9, 8, 7, 6, 5, 4, 3, 2.5, 2, 2)], True, ipucu=ipucu, en_cok=4000)
        o1 = self.olc(q1)
        kose = float((self.mrk ** 2).sum()) / q1.f[0] ** 2
        if oturma(o1) > 1.02 * oturma(o) and abs(q1.k1[0]) * kose > 0.0015 and abs(q1.k1[0]) < 0.3:
            q, o, H, n = q1, o1, self.son_H, self.son_n
        else:
            self.son_H, self.son_n = H, n
        return q, o

    def onar(self, km, o, olcu=()):
        """Belirgin bir çizgi tutmadıysa çözüm yan çukura düşmüş olabilir: o çizgi bir süre ağır bastırılıp yeniden oturtulur."""
        b = self.birim
        eniyi = (oturma(o), km, o, self.s, self.son_H, self.son_n)
        kotu = sorted((-w, a) for a, (p, w) in o["parca"].items() if p < 0.5 and w > 60 * b)
        for _, a in kotu[:2] if o["ileri"] > 0.8 else ():
            self.saha_ver(eniyi[3])
            q = self.ince_lm(eniyi[1], [16 * b * 0.85 ** i + 1 for i in range(10)], en_cok=4000, olcu=olcu, vurgu=a)
            q = self.ince_lm(q, [t * b + 0.5 for t in (6, 5, 4, 3, 2.5, 2, 2)], olcu=olcu)
            r = self.olc(q)
            if oturma(r) > eniyi[0] + 0.01:
                eniyi = (oturma(r), q, r, self.s, self.son_H, self.son_n)
        self.saha_ver(eniyi[3])
        self.son_H, self.son_n = eniyi[4:]
        return eniyi[1], eniyi[2]

    def saha_olc(self, km, o):
        """Sahalar 105x68 olmak zorunda değil: yeterli çizgi görünüyorsa uzunluk ve genişlik de çözülür. Tek başlangıç
        yerel çukura düşer (100 m'lik sahada orta çizgi 2,5 m kayık kalır), bu yüzden birkaç ölçüden başlanır.
        Yalnız oturmayı belirgin iyileştirirse kabul edilir; self.s yeni ölçüye geçer."""
        b, p = self.birim, o["parca"]
        g = {a for a, (_, w) in p.items() if w > 60 * b}
        yakin = {a for a in g if a.startswith(("kale", "ceza_on", "altipas_on"))}
        olcu = []
        if (g & {"orta", "orta_yuvarlak"} and yakin) or len({a.endswith("_uzak") for a in yakin}) == 2:
            olcu.append("L")
        if g & {"tac_sag", "tac_sol"}:
            olcu.append("W")
        if not olcu:
            return (*self.onar(km, o), False)
        olcu = tuple(olcu)
        eski, H, n = self.s, self.son_H, self.son_n
        X = gorunen_yer(self, km)
        yan = 1.0 if not len(X) or np.median(X[:, 0]) >= 0 else -1.0             # görünen kale yerinde kalır, uzak yarı kayar
        kaba = []
        for L in (97, 100, 102.5, 105, 108, 111.5) if "L" in olcu else (eski.L,):
            for W in (64, 68, 72) if "W" in olcu else (eski.W,):
                self.saha_ver(Saha(L, W))
                q = Kameralar(km.R, km.C + [yan * (L - eski.L) / 2, 0, 0], km.f, km.k1)
                q = self.ince_lm(q, [16 * b * 0.82 ** i + 1 for i in range(12)], en_cok=1500, olcu=olcu)
                r = self.olc(q)
                kaba.append((oturma(r), len(kaba), q, self.s))
        kaba.sort(key=lambda a: -a[0])
        eniyi = None
        for _, _, q0, s0 in kaba[:2]:
            for k1 in (False, True):                                             # önce mercek kapalı, sonra açık
                self.saha_ver(s0)
                on = 3.0 if k1 else 30.0
                q = self.ince_lm(q0, [6 * b * 0.85 ** i + 0.5 for i in range(9)] + [2 * b + 0.5] * 3, k1, onsel=on, en_cok=4000, olcu=olcu)
                q = self.ince_lm(q, [t * b + 0.5 for t in (3, 2.5, 2, 2)], k1, onsel=on)
                r = self.olc(q)
                P = oturma(r) - (0.01 if k1 else 0)
                if eniyi is None or P > eniyi[0]:
                    eniyi = (P, q, r, self.s, self.son_H, self.son_n)
        P, q, r, s, self.son_H, self.son_n = eniyi
        self.saha_ver(s)
        q, r = self.onar(q, r, olcu)
        P, s, H1, n1 = max(P, oturma(r)), self.s, self.son_H, self.son_n
        if (P > oturma(o) + 0.02 and max(abs(s.L - eski.L), abs(s.W - eski.W)) > 0.25
                and 95 < s.L < 115 and 59 < s.W < 79 and abs(q.k1[0]) < 0.3):
            self.saha_ver(s)
            self.son_H, self.son_n = H1, n1
            return q, r, True
        self.saha_ver(eski)
        self.son_H, self.son_n = H, n
        return (*self.onar(km, o), False)

    def coz(self, sayac=None):
        """Otomatik çözüm: adaylar -> kaba puan -> toplu LM -> ince LM -> puan sıralı liste."""
        z = [time.time()]
        self.dogrular = dogru_bul(self.k)
        km = self.adaylar(self.dogrular[:14])
        if km is None:
            return []
        n0 = len(km)
        z.append(time.time())
        F = self.ileri_puan(km, self.seyrek, 18 * self.birim)
        km = km.sec(np.argsort(-F)[:15000])
        z.append(time.time())
        S = self.ileri_puan(km, self.kaba, 16 * self.birim) * (0.4 + 0.6 * self.bolge_puan(km))
        km = km.sec(self.benzersiz(km, S, 500, 1.2))
        z.append(time.time())
        km = self.toplu_lm(km, [t * self.birim + 1 for t in (22, 18, 14, 11, 9, 7, 6, 5, 5)])
        F = self.ileri_puan(km, self.kaba, 7 * self.birim)
        B = self.geri_puan(km, 8 * self.birim)
        S = np.sqrt(np.maximum(F, 0) * np.maximum(B, 0)) * (0.4 + 0.6 * self.bolge_puan(km)) * fizik(km)
        km = km.sec(self.benzersiz(km, S, 24, 1.0))
        km = self.toplu_lm(km, [t * self.birim + 0.8 for t in (6, 5, 4, 4, 3, 3)], self.ince)
        z.append(time.time())
        liste = []
        for j in range(len(km)):
            q = self.ince_lm(km.sec(j), [t * self.birim + 0.7 for t in (5, 4, 3, 3)], en_cok=1500)
            liste.append((q, self.olc(q)))
        liste.sort(key=lambda a: -a[1]["S"])
        z.append(time.time())
        if sayac is not None:
            sayac.update(aday=n0, sure=[round(b - a, 2) for a, b in zip(z, z[1:])])
        return liste


def fizik(km):
    """Yayın kamerası/tribün için akla yatkınlık çarpanı (yumuşak)."""
    y = km.C[:, 1]
    p = np.clip((y - 1.0) / 1.5, 0.2, 1) * np.clip((85 - y) / 25, 0.2, 1)
    ic = (np.abs(km.C[:, 0]) < 51) & (np.abs(km.C[:, 2]) < 33)
    return p * np.where(ic, 0.8, 1) * np.exp(-0.5 * (km.yuvarlanma() / 7.0) ** 2)


def disbukey(p):
    """Dışbükey zarf (tek zincir)."""
    p = sorted(map(tuple, np.asarray(p, float).tolist()))

    def yari(q):
        z = []
        for a in q:
            while len(z) > 1 and (z[-1][0] - z[-2][0]) * (a[1] - z[-2][1]) - (z[-1][1] - z[-2][1]) * (a[0] - z[-2][0]) <= 0:
                z.pop()
            z.append(a)
        return z[:-1]
    return yari(p) + yari(p[::-1])


def direk_olc(coz, km):
    """Bağımsız sağlama: kalibrasyonda kullanılmayan kale direkleri ve üst direk (2,44 m) görüntüye oturuyor mu?
    Yansıtılan direk ekseninin iki yanında en parlak ince sırt aranır; medyan sapma (px) ve bulunan pay döner."""
    k = coz.k
    J = bulanik(0.4 * k.rgb[..., 0] + 0.25 * k.rgb[..., 1] + 0.35 * k.rgb[..., 2], 0.7)
    x = coz.s.L / 2 - CIZGI_K / 2
    d = KALE_YARI + DIREK_K / 2
    u = KALE_YUK + DIREK_K / 2
    son = {}
    for ad, a, b in (("sol_direk", (x, 0.15, -d), (x, KALE_YUK, -d)), ("sag_direk", (x, 0.15, d), (x, KALE_YUK, d)),
                     ("ust_direk", (x, u, -d), (x, u, d))):
        X = np.array(a) + np.linspace(0, 1, 40)[:, None] * (np.array(b) - np.array(a))
        p, z = km.yansit(X)
        p = p[0] + coz.mrk
        if z[0].min() < 1:
            continue
        ic = (p[:, 0] > 12) & (p[:, 1] > 12) & (p[:, 0] < k.w - 12) & (p[:, 1] < k.h - 12)
        if ic.sum() < 15:
            continue
        t = p[-1] - p[0]
        boy = np.hypot(*t)
        if boy < 14:
            continue
        n = np.array([-t[1], t[0]]) / boy
        kal = max(1.5, DIREK_K * km.f[0] / z[0].mean())                    # direğin beklenen kalınlığı (px)
        R = int(round(max(8, 2.5 * kal)))
        o = np.arange(-R - 4, R + 4.01, 0.5)
        P = np.stack([ornek_al(J, p[:, 0] + s * n[0], p[:, 1] + s * n[1]) for s in o], 1)[ic]
        # sırt: ortası parlak, iki yanı (kalınlık kadar ötede) koyu; tüm boy boyunca ortak kayma aranır
        g = max(2, int(round(kal / 0.5)))
        c = np.apply_along_axis(lambda v: np.convolve(v, np.ones(max(1, g // 2)) / max(1, g // 2), "same"), 1, P)
        r = np.full_like(c, -1e9)
        r[:, g:-g] = c[:, g:-g] - np.maximum(c[:, 2 * g:], c[:, :-2 * g])
        q = np.median(r, 0)
        ara = np.abs(o) <= R
        j = int(np.argmax(np.where(ara, q, -1e9)))
        # yerel: ortak kaymanın çevresinde her örneğin kendi tepesi
        yer = np.abs(o - o[j]) <= max(2.0, kal)
        ky = o[np.argmax(np.where(yer[None], r, -1e9), 1)]
        son[ad] = {"kayma": round(float(np.median(ky)), 2), "boy": round(float(boy), 1),
                   "zitlik": round(float(q[j]), 1), "kal": round(float(kal), 1)}
    return son


# ---------------- oyuncular ----------------

def lab(rgb):
    """sRGB (0-255) -> CIE Lab."""
    c = np.clip(np.asarray(rgb, float) / 255, 0, 1)
    c = np.where(c > 0.04045, ((c + 0.055) / 1.055) ** 2.4, c / 12.92)
    M = np.array([[0.4124, 0.3576, 0.1805], [0.2126, 0.7152, 0.0722], [0.0193, 0.1192, 0.9505]])
    x = c @ M.T / np.array([0.9505, 1.0, 1.089])
    f = np.where(x > 0.008856, np.cbrt(np.maximum(x, 1e-9)), 7.787 * x + 16 / 116)
    return np.stack([116 * f[..., 1] - 16, 500 * (f[..., 0] - f[..., 1]), 200 * (f[..., 1] - f[..., 2])], -1)


def onalti(c):
    return "#%02x%02x%02x" % tuple(int(round(float(np.clip(v, 0, 255)))) for v in c)


AYAK_PAY = 0.03
TOP_ESIK = 0.45       # topun kesin sayılması için en az aday puanı
EN_KISA = 0.90        # ayakta birinin görünen boyu / BOY; daha kısa çıkarsa ayaklar çimde kaybolmuştur, aşağı uzatılır
ORTUK = 0.45


class OyuncuBul:
    """Kalibre edilmiş karede insan boyunda, çim olmayan lekeler -> ayak noktası, kutu, maske."""

    def __init__(self, coz, km):
        self.c, self.k, self.s, self.km = coz, coz.k, coz.s, km
        self.on_alan()
        self.olcek_haritasi()

    def boy_px(self, uv):
        """Merkezli ayak pikselinde duran 1,80 m'lik birinin baş ucu ile ayağı arasındaki piksel vektörü ve yeri."""
        g = self.km.yere(uv)[0]
        g0 = np.nan_to_num(g)
        p, z = self.km.yansit(np.c_[g0[:, 0], np.full(len(g0), BOY), g0[:, 1]])
        d = p[0] - uv
        d[~np.isfinite(g[:, 0]) | (z[0] < 1)] = 0
        return d, g

    def on_alan(self):
        """Çim ve çizgi olmayan pikseller; gölge, ağ ve direkler ayıklanır."""
        k, km = self.k, self.km
        h, w = k.h, k.w
        rgb = np.stack([bulanik(k.rgb[..., i], 0.6) for i in range(3)], -1)
        T = rgb.sum(-1)
        # yerel çim rengi (kanal kanal)
        r = max(10, w // 64)
        cimf = k.cim.astype(np.float32)
        yo = kutu(cimf, r)
        med = np.median(rgb[k.cim], 0)
        yer = np.stack([np.where(yo > 0.06, kutu(rgb[..., i] * cimf, r) / np.maximum(yo, 1e-3), med[i]) for i in range(3)], -1)
        self.yer = yer
        yT = yer.sum(-1)
        # parlaklığı ayrı, renk tonunu ayrı ölç: gölge yalnız parlaklığı düşürür
        oran = T / np.maximum(yT, 1)
        ton = np.abs(rgb / np.maximum(T, 1)[..., None] - yer / np.maximum(yT, 1)[..., None]).sum(-1)
        yes0 = float(np.median(k.yesillik[k.cim]))
        golge = (oran < 0.95) & (oran > 0.42) & (k.yesillik > 0.45 * yes0) & (ton < 0.16)
        # soluk karede (sis, düşük doygunluk) renk farkları da küçülür: eşik çimin kendi dağılımından
        ic = daralt(k.cim, 2)
        self.t0 = t0 = float(np.clip(1.5 * np.percentile(ton[ic], 97), 0.046, 0.055)) if ic.sum() > 500 else 0.055
        fark = (ton > 1.8 * t0) | ((oran > 1.35) & (ton > 0.9 * t0)) | (oran < 0.40)
        on = ((~k.cim & (ton > t0)) | fark) & ~golge
        # model çizgileri: kendi kalınlığı + 1 piksel; altında kalan bacak dikey komşudan tamamlanır
        X, T3, A, N = self.s.ornekle(0.25)
        p, z = km.yansit(X)
        p = p[0] + self.c.mrk
        cz = Image.new("L", (w, h))
        d = ImageDraw.Draw(cz)
        kal = CIZGI_K * km.f[0] / np.maximum(z[0], 1)
        ic = (z[0] > 1) & (p[:, 0] > -20) & (p[:, 0] < w + 20) & (p[:, 1] > -20) & (p[:, 1] < h + 20)
        for i in np.nonzero(ic[:-1] & ic[1:] & (N[:-1] == N[1:]))[0]:
            d.line([tuple(p[i]), tuple(p[i + 1])], fill=255, width=int(math.ceil(kal[i] + 1.6)))
        for nx in (-self.s.L / 2 + PENALTI_D, 0, self.s.L / 2 - PENALTI_D):          # penaltı ve orta nokta
            a = np.linspace(0, 2 * math.pi, 16)
            q, zz = km.yansit(np.c_[nx + 0.2 * np.cos(a), np.zeros(16), 0.2 * np.sin(a)])
            if zz.min() > 1:
                d.polygon([tuple(v) for v in q[0] + self.c.mrk], fill=255, outline=255)
        # gerçek çizgi modelden birkaç piksel kaçabilir (saha bombesi): modelin yanında, ona paralel ve onun kalınlığındaki
        # uzun zincirler de çizgidir (kalınlık ve yön şartı, çizgiye değen oyuncuyu korur)
        u = np.nonzero(k.boy > UZUN * self.c.birim)[0]
        m = np.nonzero(ic[:-1] & ic[1:] & (N[:-1] == N[1:]))[0]
        for i in range(0, len(u) if len(m) else 0, 2000):
            j = u[i:i + 2000]
            q2 = (k.cx[j, None] - p[m, 0]) ** 2 + (k.cy[j, None] - p[m, 1]) ** 2
            n = m[q2.argmin(1)]
            t = p[n + 1] - p[n]
            paralel = np.abs(t[:, 0] * k.nx[j] + t[:, 1] * k.ny[j]) < 0.2 * np.hypot(t[:, 0], t[:, 1])
            r = kal[n] / 2 + 1.3
            o = (q2.min(1) < (7 * self.c.birim) ** 2) & paralel & (k.cs[j] < 0.8 * r + 0.4)
            for x, y, a in zip(k.cx[j[o]].tolist(), k.cy[j[o]].tolist(), r[o].tolist()):
                d.ellipse([x - a, y - a, x + a, y + a], fill=255)
        cz = np.asarray(cz) > 0
        # kale direkleri
        dr = Image.new("L", (w, h))
        d = ImageDraw.Draw(dr)
        for s in (1, -1):
            x = s * (self.s.L / 2 - CIZGI_K / 2)
            y1, u = KALE_YARI + DIREK_K / 2, KALE_YUK + DIREK_K / 2
            for a, b in (((x, 0, -y1), (x, u, -y1)), ((x, 0, y1), (x, u, y1)), ((x, u, -y1), (x, u, y1))):
                q, zz = km.yansit(np.array([a, b], float))
                if zz.min() > 1:
                    d.line([tuple(v) for v in q[0] + self.c.mrk], fill=255, width=int(math.ceil(DIREK_K * km.f[0] / zz.mean() + 3)))
        dr = np.asarray(dr) > 0
        beyaz = (rgb.max(-1) - rgb.min(-1)) < 0.28 * rgb.max(-1)
        sil = (cz & (beyaz | (ton < 0.2) | (oran > 1.1))) | (dr & beyaz & (oran > 0.8))
        # çizginin bulanık kenarı: çim ile beyaz arası ton
        sil |= genislet(cz, 2) & (rgb[..., 1] > 0.94 * rgb.max(-1)) & (ton < 0.16) & (oran > 0.95) & (oran < 2.2)
        self.cizgi_m, self.direk_m = cz, dr
        self.cizgi_g = genislet(cz | dr, 2)
        # ayak ararken kullanılan gevşek maske: çimden biraz bile ayrılan, gölge ve çizgi olmayan piksel
        self.gevsek = ((ton > 1.1 * t0) | (oran > 1.22) | (oran < 0.42)) & ~golge
        self.gevsek &= ~(genislet(cz, 1) & (ton < 0.2) & (rgb[..., 1] > 0.90 * rgb.max(-1)))
        self.kale_m = self.c.kale_maskesi(km)
        yal = on & ~sil
        bos = np.maximum(3, int(np.ceil(np.median(kal[ic]) + 4)) if ic.any() else 4)
        ust, alt = np.zeros_like(yal), np.zeros_like(yal)
        for i in range(1, bos + 1):
            ust[i:] |= yal[:-i]
            alt[:-i] |= yal[i:]
        on = yal | (on & sil & ust & alt)
        # ağ: ince örgü; yerel doluluğu düşük pikseller atılır
        on &= kutu(on.astype(np.float32), 1) > 0.3
        if self.kale_m.any():
            # kale içinde zemin çim değil, çim + ağ karışımıdır: yerel ortalamadan belirgin ayrılan renk aranır
            km_ = self.kale_m.astype(np.float32)
            r = max(12, w // 45)
            p_ = np.maximum(kutu(km_, r), 1e-3)
            gen = np.stack([bulanik(rgb[..., i], 1.6 * self.c.birim) for i in range(3)], -1)
            ort = np.stack([kutu(gen[..., i] * km_, r) / p_ for i in range(3)], -1)
            gT, oT = gen.sum(-1), ort.sum(-1) + 1
            t2 = np.abs(gen / np.maximum(gT, 1)[..., None] - ort / oT[..., None]).sum(-1)
            o2 = gT / oT
            ag = ((t2 > 0.13) & (gen.max(-1) - gen.min(-1) > 0.30 * gen.max(-1))) | (o2 < 0.50) | ((o2 > 1.5) & (gen.min(-1) > 150))
            on = np.where(self.kale_m, ag & on, on)
        self.on = np.asarray(on, bool) & ~self.k.yok
        self.oran, self.ton, self.rgb_y = oran, ton, rgb
        # yerel çimden renk uzaklığı (Lab): oyuncuda yüksek, aşınmış toprakta ve gölgede düşük
        self.lab_y = lab(rgb).astype(np.float32)
        self.uzaklik = np.sqrt((((self.lab_y - lab(yer)) * [0.7, 1, 1]) ** 2).sum(-1))

    def olcek_haritasi(self):
        """Ayak pikseli olabilecek yerler (saha içi) ve orada beklenen boy vektörü."""
        k = self.k
        yy, xx = np.mgrid[0:k.h + 3:4, 0:k.w + 3:4]
        uv = np.c_[xx.ravel(), yy.ravel()] - self.c.mrk
        d, g = self.boy_px(uv)
        sekil = xx.shape
        self.dx, self.dy = d[:, 0].reshape(sekil), -d[:, 1].reshape(sekil)
        self.gx, self.gz = g[:, 0].reshape(sekil), g[:, 1].reshape(sekil)
        # yapı (pano, tribün, reklam örtüsü): insandan geniş, içi dolu alanlar
        Hf = np.asarray(Image.fromarray(np.where(np.isfinite(self.gx), self.dy, 0).astype(np.float32)).resize(
            (self.gx.shape[1] * 4, self.gx.shape[0] * 4), Image.BILINEAR))[:k.h, :k.w]
        # uzun yatay dolu şerit (reklam panosu, alt yazı)
        kos = self._kosu(self.on)
        S = self._tumlev(self.on)
        yy, xx = np.mgrid[0:k.h, 0:k.w]
        r = np.clip(Hf, 6, 400) * 0.36
        dolu = self._dolu(S, xx - r, xx + r, yy - r, yy + r) > 0.93
        dolu |= (Hf < 3) & (self._dolu(S, xx - 9, xx + 9, yy - 9, yy + 9) > 0.8)
        dolu |= kos > np.maximum(1.7 * np.clip(Hf, 8, 400), 26)
        D = self._tumlev(dolu)
        self.yapi = self._dolu(D, xx - r * 1.05, xx + r * 1.05, yy - r * 1.05, yy + r * 1.05) > 0
        # sahanın içindeki ada, yapı değil üst üste binmiş oyunculardır; yapı ya sahanın dışında ya çok geniştir
        et, n = etiketle(self.yapi)
        if n:
            ic = np.asarray(Image.fromarray(self.icte(self.gx, self.gz).astype(np.uint8)).resize(
                (self.gx.shape[1] * 4, self.gx.shape[0] * 4), Image.NEAREST))[:k.h, :k.w] > 0
            ys, xs = np.nonzero(et)
            q = et[ys, xs]
            say = np.maximum(np.bincount(q, minlength=n + 1), 1)
            dis = np.bincount(q, ~ic[ys, xs], n + 1) / say
            hb = np.bincount(q, Hf[ys, xs], n + 1) / say
            x0, x1 = np.full(n + 1, 1e9), np.full(n + 1, -1e9)
            np.minimum.at(x0, q, xs)
            np.maximum.at(x1, q, xs)
            kal = (dis > 0.4) | (x1 - x0 > 3.0 * np.maximum(hb, 8))
            kal[0] = False
            self.yapi = kal[et]
        self.cim_S = self._tumlev(~self.on & k.bolge)
        self.yapi_S = self._tumlev(self.yapi)

    @staticmethod
    def _kosu(m):
        """Her dolu pikselin içinde bulunduğu yatay kesintisiz şeridin uzunluğu."""
        h, w = m.shape
        ix = np.arange(w)[None]
        sol = np.maximum.accumulate(np.where(m, -1, ix), 1)
        sag = np.minimum.accumulate(np.where(m, w, ix)[:, ::-1], 1)[:, ::-1]
        return np.where(m, sag - sol - 1, 0)

    def _al(self, a, x, y):
        return ornek_al(a, np.asarray(x) / 4, np.asarray(y) / 4)

    def icte(self, gx, gz, pay=0.7):
        """Saha içi (küçük payla); kale içi de sahadan sayılır."""
        L, W = self.s.L / 2, self.s.W / 2
        with np.errstate(invalid="ignore"):
            return ((np.abs(gx) < L + pay) & (np.abs(gz) < W + pay)) | ((np.abs(gz) < KALE_YARI) & (np.abs(gx) < L + 1.8))

    @staticmethod
    def _tumlev(m, tur=np.float32):
        s = np.zeros((m.shape[0] + 1, m.shape[1] + 1), tur)
        s[1:, 1:] = m.astype(tur).cumsum(0).cumsum(1)
        return s

    def _dolu(self, S, x0, x1, y0, y1):
        h, w = S.shape[0] - 1, S.shape[1] - 1
        a0, a1 = np.clip(np.round(x0), 0, w).astype(np.int32), np.clip(np.round(x1), 0, w).astype(np.int32)
        b0, b1 = np.clip(np.round(y0), 0, h).astype(np.int32), np.clip(np.round(y1), 0, h).astype(np.int32)
        a1, b1 = np.maximum(a1, np.minimum(a0 + 1, w)), np.maximum(b1, np.minimum(b0 + 1, h))
        t = S[b1, a1] - S[b0, a1] - S[b1, a0] + S[b0, a0]
        return t / np.maximum((x1 - x0) * (y1 - y0), 1)

    @staticmethod
    def _dus(S, x0, y0, m):
        """Tümlev görüntüsünden (x0,y0)'daki m parçasını yerinde düşer; baştan toplamaktan hızlıdır."""
        D = m.astype(S.dtype).cumsum(0).cumsum(1)
        y1, x1 = y0 + m.shape[0], x0 + m.shape[1]
        S[y0 + 1:y1 + 1, x0 + 1:x1 + 1] -= D
        S[y0 + 1:y1 + 1, x1 + 1:] -= D[:, -1:]
        S[y1 + 1:, x0 + 1:x1 + 1] -= D[-1]
        S[y1 + 1:, x1 + 1:] -= D[-1, -1]

    def _renk_katman(self, y=slice(None), x=slice(None)):
        """Lab kanalları ve kareler toplamı (gövdede tek renk mi, iki oyuncu mu ayrımı için)."""
        if not hasattr(self, "lab_g"):
            c = np.stack([bulanik(self.k.rgb[..., i], 0.8 * max(self.c.birim, 0.7)) for i in range(3)], -1)
            self.lab_g = (lab(c) * [0.6, 1, 1]).astype(np.float32)
        q = self.lab_g[y, x]
        return [q[..., 0], q[..., 1], q[..., 2], (q ** 2).sum(-1)]

    def _sapma(self, S, SR, x0, x1, y0, y1):
        a = np.maximum((x1 - x0) * (y1 - y0), 1)
        n = np.maximum(self._dolu(S, x0, x1, y0, y1) * a, 1)
        m = sum((self._dolu(q, x0, x1, y0, y1) * a / n) ** 2 for q in SR[:3])
        return np.sqrt(np.maximum(self._dolu(SR[3], x0, x1, y0, y1) * a / n - m, 0))

    def _puan(self, S, x, y, H, e):
        """Ayak (x,y), boy H, eğim e (baş ayağa göre yatay kayma / boy): gövde şablonunun doluluğu."""
        def kut(a, b, g):
            xo = x + e * (a + b) / 2 * H
            return self._dolu(S, xo - g * H / 2, xo + g * H / 2, y - b * H, y - a * H)
        def gor(a, b, g):
            xo = x + e * (a + b) / 2 * H
            return self._dolu(self.gor_S, xo - g * H / 2, xo + g * H / 2, y - b * H, y - a * H)
        # başka oyuncunun örttüğü pikseller "bilinmiyor": doluluk görünen kısımda ölçülür
        v1, v2, v3 = gor(.50, .82, .22), gor(.06, .48, .17), gor(.86, .98, .10)
        gorunen = 0.45 * v1 + 0.3 * v2 + 0.25 * v3
        gov, bac, bas = kut(.50, .82, .22) / np.maximum(v1, .4), kut(.06, .48, .17) / np.maximum(v2, .4), kut(.86, .98, .10) / np.maximum(v3, .5)
        genis = kut(.05, .95, .42)
        yan = np.minimum(*(self._dolu(S, *q) + 0.5 * self._dolu(self.yapi_S, *q) for q in
                           ((x + v * H, x + (v + .16) * H, y - .42 * H, y - .04 * H) for v in (-.42, .26))))
        cim = self._dolu(self.cim_S, x - .40 * H, x + .40 * H, y - .10 * H, y + .10 * H)
        xg = x + e * .67 * H
        sap = self._sapma(S, self.SR, xg - .16 * H, xg + .16 * H, y - .80 * H, y - .54 * H)
        alt = kut(-.13, -.03, .16)
        ust = kut(1.07, 1.24, .12)
        p = (0.45 * gov + 0.28 * bac + 0.32 * bas + 0.15 * genis - 0.35 * alt - 0.32 * ust - 0.35 * yan - 1.2 * np.clip(yan - 0.5, 0, 1)
             - 0.9 * np.clip(0.55 - cim, 0, 1) - 0.30 * np.clip((sap - 14) / 26, 0, 1)
             - ORTUK * (1 - gorunen) - 2.0 * np.clip(0.35 - gorunen, 0, 1))
        return p, gov, bac, bas

    def _puan_cim(self, x, y, H):
        q = [np.array([v]) for v in (x - .4 * H, x + .4 * H, y - .1 * H, y + .1 * H)]
        return float(self._dolu(self.cim_S, *q)[0])

    def bul(self, esik=0.60):
        """İki tur: ilk turda bu karedeki oyuncu boyunun beklenene oranı (ks) ölçülür, ikinci tur onunla arar."""
        self.ks, self.elenen = 0.93, []
        L = self._tur((0.78, 0.90, 1.0), esik, 0.10)
        self._yerlesik(L)
        q = [o["kutu"] for o in L if o["puan"] > 0.8]
        r = [(o["ayak"][1] - o["kutu"][1]) / o["H0"] for o in L if o["puan"] > 0.8 and o["H0"] > 20]
        if len(r) >= 4:
            self.ks = float(np.clip(np.median(r), 0.80, 1.08))
        L = self._tur(tuple(self.ks * v for v in (0.76, 0.88, 0.97, 1.05)), esik - 0.12, 0.55)
        L = self._birlestir(self.maskele(L))
        for _ in range(2):                                       # elenenlerin pikselleri kalanlara döner
            q = [o for o in L if self.gercek(self.ozellik(o, L))]
            self.elenen += [o for o in L if not any(o is a for a in q)]
            if len(q) == len(L):
                break
            L = self.maskele(q)
        return L

    def adaylar(self, L):
        """Oyuncu sayılmayan ama rengi çimden ayrılan lekeler: kontrol.png'de e1, e2… diye gösterilir, ajan bakıp ekler."""
        son = []
        for o in sorted(self.elenen, key=lambda o: -o["puan"]):
            if any(math.dist(o["ayak"], q["ayak"]) < 0.3 * o["H0"] for q in L + son):
                continue
            z = self.ozellik(o, L + son)
            if z["uzak90"] > 24 and z["alacali"] > 9 and z["kom"] > 0.3 and z["yapi"] < 0.7 and z["cizgi"] < 0.6 and np.isfinite(o["g"]).all():
                son.append(o)
        return sorted(son[:12], key=lambda o: o["ayak"][0])

    @staticmethod
    def gercek(z):
        # tek renk ve çime yakın leke toprak ya da gölgedir; başka oyuncunun dibindeki ise onun parçası
        # (uzak plandaki 15-20 piksellik oyuncunun rengi zaten çime karışır, orada ölçü gevşektir)
        if z["uzak50"] < 24 and (z["alacali"] < (9 if z["H"] > 32 else 6 if z["H"] > 23 else 3)
                                 or (z["alacali"] < 16 and z["kom"] < (0.4 if z["H"] > 23 else 0.27))):
            return False
        if z["H"] < 23 and z["kom"] < 0.4 and z["alan"] < 0.21 and z["uzak50"] < 20 and z["alacali"] > 15 and z["puan"] < 0.9:
            return False                                         # uzak planda yandaki oyuncunun bulanık kenarı ve gölgesi
        if (z["puan"] > 0.85 and z["kom"] > 0.7 and z["uzak90"] > 25 and 0.6 < z["boy"] < 1.25
                and z["cizgi"] < 0.3 and z["yapi"] < 0.2 and z["kale"] < 0.3):
            return True
        if (z["uzak50"] > 25 and z["alacali"] > 15 and z["kom"] > 0.75 and z["puan"] > 0.5 and z["alan"] > 0.09 and 0.45 < z["boy"] < 1.25
                and z["cizgi"] < 0.3 and z["yapi"] < 0.5 and (z["kale"] < 0.3 or z["uzak50"] > 40)):
            return True                                          # yalnız duran, rengi çimden belirgin ayrı ve alacalı: insan
        tek = z["kom"] > 0.9 and z["cizgi"] < 0.3 and z["kale"] < 0.5      # çevresinde kimse yok: parça olamaz
        if (tek and z["puan"] > 0.55 and z["alan"] > 0.12 and 0.55 < z["boy"] < 1.25 and z["ton"] > 3 * z["t0"]
                and z["cizgi"] < 0.15 and z["yapi"] < 0.2 and z["kale"] < 0.2):
            return True                                          # yalnız duran, rengi çimden çok ayrı leke: eğilen ya da koşan oyuncu
        if z["puan"] < 0.60:                                     # zayıf uyum yalnız çevresi boş, belirgin lekede kabul edilir
            return bool(tek and z["alan"] > 0.10 and 0.6 < z["boy"] < 1.25 and z["cizgi"] < 0.15 and z["yapi"] < 0.2 and z["kale"] < 0.2
                        and z["ton"] > 2.5 * z["t0"])
        if z["H"] < 23 and z["alan"] > 0.08 and z["boy"] > 0.5 and z["puan"] > 0.7 and z["cizgi"] < 0.3 and z["yapi"] < 0.3 and z["kale"] < 0.3:
            return True                                          # uzak plan: birkaç piksellik oyuncuda ölçüler gevşek
        if z["alan"] < 0.10 or (z["alan"] < 0.17 and z["boy"] < (0.45 if tek and z["H"] < 30 else 0.75)) or z["cizgi"] > 0.75:
            return False
        if z["ton"] < 1.8 * z["t0"] and z["oran"] < 0.14:
            return False
        if z["kale"] > 0.6 and (z["alan"] < 0.14 or z["boy"] < 0.72 or z["puan"] < 0.75):
            return False
        return z["yapi"] < 0.6 or z["puan"] > 0.9

    def _birlestir(self, L):
        """Aynı kişinin ikiye bölünmüş parçalarını (üst gövde / bacak) birleştirir."""
        L = sorted(L, key=lambda o: -o["ayak"][1])
        sil = set()
        for i, o in enumerate(L):
            if i in sil:
                continue
            for j in range(i + 1, len(L)):
                q = L[j]
                if j in sil or abs(q["govde"][0] - o["govde"][0]) > 0.17 * o["H0"]:
                    continue
                ust = min(o["kutu"][1], q["kutu"][1])
                boy = (o["kutu"][3] - ust) / (o["H0"] * self.ks)
                bin_ = q["kutu"][3] - o["kutu"][1]                          # düşey bindirme
                kisa = min(o["kutu"][3] - o["kutu"][1], q["kutu"][3] - q["kutu"][1])
                if boy < 1.13 and (kisa < 0.62 * o["H0"] * self.ks or bin_ > 0.6 * kisa):
                    x0, y0 = min(o["x0"], q["x0"]), min(o["y0"], q["y0"])
                    x1 = max(o["x0"] + o["m"].shape[1], q["x0"] + q["m"].shape[1])
                    y1 = max(o["y0"] + o["m"].shape[0], q["y0"] + q["m"].shape[0])
                    m = np.zeros((y1 - y0, x1 - x0), bool)
                    for t in (o, q):
                        m[t["y0"] - y0:t["y0"] - y0 + t["m"].shape[0], t["x0"] - x0:t["x0"] - x0 + t["m"].shape[1]] |= t["m"]
                    o.update(m=m, x0=x0, y0=y0, H=max(o["H"], q["H"], min(boy, 1.05) * o["H0"] * self.ks), puan=max(o["puan"], q["puan"]))
                    self.olc(o)
                    sil.add(j)
        return [o for i, o in enumerate(L) if i not in sil]

    def _yerlesik(self, L):
        self.maskele(L)
        L[:] = [o for o in L if "kutu" in o]

    def _enpuan(self, S, x, y, H, e, olcekler, ceza):
        """Ölçekler içinde en iyi puan ve ölçeği."""
        P, G = np.full(len(x), -9.0), np.ones(len(x))
        for s in olcekler:
            p = self._puan(S, x, y, H * s, e)[0] - ceza * np.abs(math.log(s / self.ks))
            m = p > P
            P[m], G[m] = p[m], s
        return P, G

    def _tur(self, olcekler, esik, ceza):
        k = self.k
        # yapının önü bilinmiyor sayılır (yarım dolu): pano önündeki oyuncu bulunur, panonun kendisi bulunmaz
        on = np.where(self.yapi, 0.5, self.on).astype(np.float32)
        gorunur = np.ones(on.shape, bool)
        self.gor_S = self._tumlev(gorunur)
        H4 = self.dy
        ys, xs = np.nonzero(self.icte(self.gx, self.gz) & (H4 > 9))
        aday = np.concatenate([np.c_[xs * 4 + i, ys * 4 + j] for i, j in
                               ((0, 0), (0, 2), (2, 0), (2, 2), (1, 1), (3, 1), (1, 3), (3, 3))])
        aday = aday[(aday[:, 0] < k.w) & (aday[:, 1] < k.h)]
        x, y = aday[:, 0].astype(float), aday[:, 1].astype(float)
        H = self._al(H4, x, y)
        S, self.SR = self._tumlev(on), [self._tumlev(on * q, np.float64) for q in self._renk_katman()]
        # yakınında yeterli ön alan olmayan noktalar baştan elenir
        s = self._dolu(S, x - .2 * H, x + .2 * H, y - .95 * H, y - .1 * H) > 0.22
        x, y, H = x[s], y[s], H[s]
        e = self._al(self.dx, x, y) / np.maximum(H, 1)
        P, G = self._enpuan(S, x, y, H, e, olcekler, ceza)
        s = P > esik * 0.7
        x, y, H, e, P, G = x[s], y[s], H[s], e[s], P[s], G[s]
        bulunan = []
        kalan = np.ones(len(x), bool)
        while len(bulunan) < 45 and len(x):
            i = int(np.argmax(np.where(kalan, P, -9)))
            if not kalan[i] or P[i] < esik:
                break
            # yerel inceltme
            a = np.arange(-3, 3.1, 1)
            gx, gy, gs = (q.ravel() for q in np.meshgrid(a, a, G[i] * np.array([0.94, 1.0, 1.06]), indexing="ij"))
            px, py = x[i] + gx, y[i] + gy
            pp = self._puan(S, px, py, H[i] * gs, np.full(len(px), e[i]))[0] - ceza * np.abs(np.log(gs / self.ks))
            j = int(np.argmax(pp))
            sc, ux, uy, uH, ue = (pp[j], px[j], py[j], H[i] * gs[j], e[i]) if pp[j] > P[i] else (P[i], x[i], y[i], H[i] * G[i], e[i])
            bulunan.append({"x": float(ux), "y": float(uy), "H": float(uH), "H0": float(H[i]), "e": float(ue), "puan": float(sc)})
            # bu oyuncunun pikselleri düşülür
            y0, y1 = int(max(0, uy - 1.06 * uH)), int(min(k.h, uy + 0.07 * uH + 1))
            pay = (0.23 + abs(ue)) * uH + 2
            x0, x1 = int(max(0, ux - pay)), int(min(k.w, ux + pay + 1))
            sat = np.arange(y0, y1)
            orta = ux + ue * (uy - sat)
            g = np.where(sat < uy - 0.84 * uH, 0.13, np.where(sat < uy - 0.45 * uH, 0.23, 0.22)) * uH
            cik_ = np.where(np.abs(np.arange(x0, x1)[None] - orta[:, None]) < g[:, None], on[y0:y1, x0:x1], 0)
            on[y0:y1, x0:x1] -= cik_
            self._dus(S, x0, y0, cik_)
            self._dus(self.gor_S, x0, y0, gorunur[y0:y1, x0:x1] & (cik_ > 0))
            gorunur[y0:y1, x0:x1] &= cik_ == 0
            for q, r in zip(self.SR, self._renk_katman(slice(y0, y1), slice(x0, x1))):
                self._dus(q, x0, y0, cik_ * r)
            yak = (np.abs(x - ux) < 1.0 * uH) & (np.abs(y - uy) < 2.2 * uH)
            P[yak], G[yak] = self._enpuan(S, x[yak], y[yak], H[yak], e[yak], olcekler, ceza)
            kalan &= ~((np.abs(x - ux) < 0.16 * uH) & (np.abs(y - uy) < 0.30 * uH))
        return bulunan

    def maskele(self, L):
        """Ön alan piksellerini oyunculara paylaştırır; kutu, ayak ve gövde ortası maskeden çıkar."""
        k = self.k
        h, w = k.h, k.w
        en = np.full((h, w), 9.0, np.float32)
        sah = np.full((h, w), -1, np.int32)
        for i, o in enumerate(L):
            H = o["H"]
            x0, x1 = int(max(0, o["x"] - 0.65 * H)), int(min(w, o["x"] + 0.65 * H + 1))
            y0, y1 = int(max(0, o["y"] - 1.14 * H)), int(min(h, o["y"] + 0.12 * H + 1))
            if x1 <= x0 or y1 <= y0:
                continue
            yy, xx = np.mgrid[y0:y1, x0:x1]
            f = (o["y"] - yy) / H
            d = np.abs(xx - (o["x"] + o["e"] * (o["y"] - yy))) / H
            u = d / np.interp(f, [-.1, 0, .3, .5, .8, .86, 1.0, 1.1], [.30, .26, .20, .2, .22, .14, .10, .06])
            u = np.where(f < 0, u - f * 5, np.where(f > 1.02, u + (f - 1.02) * 6, u))
            s = (u < en[y0:y1, x0:x1]) & (u < 1.7)
            en[y0:y1, x0:x1][s] = u[s]
            sah[y0:y1, x0:x1][s] = i
        sah[~self.on | (self.yapi & (en > 0.75))] = -1
        son = []
        for i, o in enumerate(L):
            H = o["H"]
            x0, x1 = int(max(0, o["x"] - 0.7 * H)), int(min(w, o["x"] + 0.7 * H + 1))
            y0, y1 = int(max(0, o["y"] - 1.2 * H)), int(min(h, o["y"] + 0.2 * H + 1))
            m = sah[y0:y1, x0:x1] == i
            if m.sum() < 0.03 * H * H:
                continue
            # gövdeye bağlı parçalar: küçük boşluklar köprülenir, en büyük bütün + ona yakınlar
            r = max(1, int(round(0.03 * H)))
            et, n = etiketle(genislet(np.pad(m, r + 1), r))
            et = et[r + 1:-r - 1, r + 1:-r - 1] * m
            b = np.bincount(et.ravel(), minlength=n + 1)
            b[0] = 0
            m = np.isin(et, np.nonzero(b > 0.18 * b.max())[0]) & m
            o["m"], o["x0"], o["y0"] = m, x0, y0
            self.olc(o)
            son.append(o)
        return son

    def olc(self, o):
        """Maskeden kutu, gövde ortası ve ayak pikseli; oradan metre."""
        m, H = o["m"], o["H"]
        ys, xs = np.nonzero(m)
        X, Y = xs + o["x0"], ys + o["y0"]
        o["kutu"] = [int(X.min()), int(Y.min()), int(X.max()) + 1, int(Y.max()) + 1]
        # ayak satırı: en alttaki dolu satırlar (tek tük piksel sayılmaz)
        sat = np.bincount(ys)
        es = max(1.0, 0.025 * H)
        dolu = np.nonzero(sat >= es)[0]
        alt = (dolu.max() if len(dolu) else ys.max()) + o["y0"] + 1.0
        f = (alt - Y) / H
        gov = (f > 0.42) & (f < 0.88)
        gx = X[gov] if gov.sum() > 0.01 * H * H else X
        gy = Y[gov] if gov.sum() > 0.01 * H * H else Y
        o["govde"] = (float(np.median(gx)) + 0.0, float(np.mean(gy)))
        # iki ayak varsa yer, ayakların ortasıdır: bacak bölgesinde sol ve sağ yarının en alt satırları
        bc = f < 0.40
        ux = o["govde"][0] - o["e"] * (o["govde"][1] - alt) * -1.0
        altlar = []
        for yar in (X[bc] < ux, X[bc] >= ux):
            q = Y[bc][yar]
            if len(q) > 0.012 * H * H:
                altlar.append(np.percentile(q, 97) + 1)
        ayak = alt
        if len(altlar) == 2 and abs(altlar[0] - altlar[1]) < 0.16 * H:
            ayak = float(np.mean(altlar))
        # maske ayakkabıyı kaçırmış olabilir (beyaz, küçük): gevşek maskede aşağı doğru sürüyorsa izlenir
        k = self.k
        g0, g1 = int(max(0, ux - 0.17 * H)), int(min(k.w, ux + 0.17 * H + 1))
        s, bos = int(round(ayak)), 0
        es = max(1.0, 0.035 * H)
        while s < min(k.h, ayak + 0.13 * H) and bos < 2 and g1 > g0:
            dol = self.gevsek[s, g0:g1].sum()
            bos = 0 if dol >= es else bos + 1
            s += 1
        o["ek"] = max(0, s - bos - int(round(ayak)))
        ayak = max(ayak, ayak + o["ek"]) - AYAK_PAY * H             # basılan nokta ayakkabının ortasıdır
        # bulanık karede çorap ve ayakkabı çime karışır: boy kısa çıktıysa ayak beklenen boya uzatılır. Altında çimden
        # başka bir şey görünmüyorsa (eğilen, çömelen oyuncu olabilir) yalnız yarısı kadar
        eksik = o["kutu"][1] + EN_KISA * o["H0"] - ayak
        o["uzatildi"] = eksik > 0.02 * H and not o.get("yatik")
        if o["uzatildi"]:
            alti = self.uzaklik[int(ayak + 0.03 * H):int(ayak + eksik) + 1, int(max(0, ux - 0.13 * H)):int(max(0, ux + 0.13 * H)) + 1]
            ayak += eksik * (1.0 if alti.size and np.percentile(alti, 80) > 6.5 else 0.5)
        o["ayak"] = (float(ux), float(ayak))
        self.yerlestir(o)

    def ozellik(self, o, L):
        """Tespitin gerçek bir insan olup olmadığını ayıran ölçüler."""
        m, H = o["m"], o["H0"] * self.ks
        h, w = m.shape
        dl = (slice(o["y0"], o["y0"] + h), slice(o["x0"], o["x0"] + w))
        n = max(int(m.sum()), 1)
        x0, y0, x1, y1 = o["kutu"]
        kom = 9.0
        for q in L:
            if q is not o:
                kom = min(kom, abs(q["ayak"][0] - o["ayak"][0]) / H + 0.5 * abs(q["ayak"][1] - o["ayak"][1]) / H)
        rgb = self.rgb_y[dl][m]
        yT = self.yer[dl][m]
        uz = np.percentile(self.uzaklik[dl][m], [50, 90])
        beyaz = (rgb.max(1) - rgb.min(1) < 0.15 * rgb.max(1)) & (rgb.max(1) > 170)
        return {"alan": n / H ** 2, "cizgi": float(self.cizgi_g[dl][m].mean()), "yapi": float(self.yapi[dl][m].mean()),
                "boy": (y1 - y0) / H, "en": (x1 - x0) / H, "kom": kom, "puan": o["puan"],
                "ton": float(self.ton[dl][m].mean()), "oran": float(np.abs(np.log(np.maximum(rgb.sum(-1), 1) / yT.sum(-1))).mean()),
                "kale": float(self.kale_m[dl][m].mean()), "H": H, "t0": self.t0,
                "uzak50": float(uz[0]), "uzak90": float(uz[1]), "beyaz": float(beyaz.mean()),
                "alacali": float(np.sqrt(self.lab_y[dl][m].var(0).sum()))}

    def kutudan(self, o, k, L):
        """Elle verilen kutu (uçan kaleci gibi şablona uymayan duruş): maske, kutunun içinde zeminden ayrılan pikseller."""
        x0, y0 = int(np.clip(k[0], 0, self.k.w - 3)), int(np.clip(k[1], 0, self.k.h - 3))
        x1, y1 = int(np.clip(math.ceil(k[2]), x0 + 2, self.k.w)), int(np.clip(math.ceil(k[3]), y0 + 2, self.k.h))
        m = self.on | (self.uzaklik > 20)
        for q in L:
            if q is not o:
                m[q["y0"]:q["y0"] + q["m"].shape[0], q["x0"]:q["x0"] + q["m"].shape[1]] &= ~q["m"]
        m = m[y0:y1, x0:x1]
        o.update(m=m if m.mean() > 0.08 else np.ones_like(m), x0=x0, y0=y0, kutu=[x0, y0, x1, y1])

    def yerlestir(self, o):
        g = self.km.yere(np.array([o["ayak"]]) - self.c.mrk)[0][0]
        o["g"] = (float(g[0]), float(g[1]))

    def artik_lekeler(self, L):
        """Şablona uymayan büyük lekeler: yatan, atlayan oyuncu (kaleci). Düşük güvenle döner."""
        k = self.k
        on = self.on.copy()
        for o in L:
            x0, y0 = o["x0"], o["y0"]
            y1, x1 = y0 + o["m"].shape[0], x0 + o["m"].shape[1]
            on[y0:y1, x0:x1] &= ~genislet(o["m"], max(1, int(0.05 * o["H"])))
        et, n = etiketle(genislet(on, 1))
        et = et * on
        son = []
        if not n:
            return son
        boy = np.bincount(et.ravel(), minlength=n + 1)
        for i in np.nonzero(boy > 60 * self.c.birim ** 2)[0]:
            if i == 0:
                continue
            ys, xs = np.nonzero(et == i)
            alt, orta = float(ys.max() + 1), float(xs.mean())
            if alt >= k.h - 1:
                continue
            H = float(self._al(self.dy, orta, alt))
            g = (float(self._al(np.nan_to_num(self.gx, nan=999.0), orta, alt)), float(self._al(np.nan_to_num(self.gz, nan=999.0), orta, alt)))
            en, yk = np.ptp(xs) + 1, np.ptp(ys) + 1
            if H < 9 or not self.icte(*g) or not (0.05 * H * H < len(xs) < 0.8 * H * H) or min(en, yk) < 0.13 * H or max(en, yk) > 2.2 * H:
                continue
            olur = (0.075 * H * H < len(xs) < 0.5 * H * H and 0.4 * H <= max(en, yk) <= 1.35 * H and len(xs) >= 0.30 * en * yk
                    and self.yapi[ys, xs].mean() <= 0.4 and self._puan_cim(orta, alt, H) >= 0.45)
            m = et[ys.min():ys.max() + 1, xs.min():xs.max() + 1] == i
            o = {"x": orta, "y": alt, "H": H, "H0": H, "e": 0.0, "puan": 0.45, "dolu": [0, 0, 0], "m": m,
                 "x0": int(xs.min()), "y0": int(ys.min()), "yatik": True}
            self.olc(o)
            o["ayak"] = (orta, alt - 0.03 * H)
            o["govde"] = (orta, float(ys.mean()))
            self.yerlestir(o)
            z = self.ozellik(o, L)                               # toprak, yazı ve çizgi artığı ayıklanır
            olur = olur and z["uzak90"] > 30 and z["alacali"] > 9 and z["boy"] > 0.33 and z["beyaz"] < 0.55
            (son if olur else self.elenen).append(o)
        return son

    def renkler(self, o):
        """Forma, şort, çorap rengi: yerel çim parlaklığına bölünmüş (gölge/güneş dengeli) ve ham ortancalar."""
        m, H = o["m"], o["H"]
        ys, xs = np.nonzero(m)
        X, Y = xs + o["x0"], ys + o["y0"]
        alt = o["ayak"][1]
        f = (alt - Y) / H
        d = np.abs(X - (o["govde"][0]))
        fx = int(np.clip(round(o["ayak"][0]), 0, self.k.w - 1))
        fy = int(np.clip(round(o["ayak"][1]), 0, self.k.h - 1))
        isik = float(self.yer[fy, fx].sum()) / self.isik_ref
        o["isik"] = isik
        rgb = self.k.rgb[Y, X]
        if o.get("yatik"):
            bol = {"forma": np.ones(len(X), bool), "sort": np.zeros(len(X), bool), "corap": np.zeros(len(X), bool)}
        else:
            bol = {"forma": (f > .54) & (f < .82) & (d < .13 * H), "sort": (f > .34) & (f < .47) & (d < .13 * H),
                   "corap": (f > .06) & (f < .22)}
        for ad, b in bol.items():
            q = rgb[b]
            if len(q) < 3:
                o[ad] = None
                continue
            # kenar pikselleri çimle karışır: çimden en uzak renkli %40 kumaşın kendi rengidir
            u = self.uzaklik[Y[b], X[b]]
            q = q[u >= np.partition(u, int(0.6 * len(u)))[int(0.6 * len(u))]]
            o[ad + "_ham"] = np.median(q, 0)
            o[ad] = np.clip(np.median(q, 0) / np.clip(isik, 0.35, 1.8), 0, 255)

    def takimlar(self, L):
        """Forma rengine göre iki takım + azınlık renkler (kaleci, hakem)."""
        g = self.yer.sum(-1)
        ic = self.k.bolge & self.k.cim
        self.isik_ref = float(np.percentile(g[ic], 75))
        for o in L:
            self.renkler(o)
        v = [o for o in L if o.get("forma") is not None]
        if len(v) < 2:
            for o in L:
                o["takim"] = "?"
                o["t_guven"] = 0.2
            return
        F = np.array([lab(o["forma"]) for o in v]) * np.array([0.75, 1, 1])
        S = np.array([lab(o["sort"]) if o.get("sort") is not None else lab(o["forma"]) for o in v]) * np.array([0.75, 1, 1])
        D = np.sqrt(((F[:, None] - F[None]) ** 2).sum(-1) + 0.10 * ((S[:, None] - S[None]) ** 2).sum(-1))
        guv = np.array([1.0 if not o.get("yatik") else 0.3 for o in v])
        T = 40.0
        n = len(v)
        eniyi = None
        for i in range(n):
            for j in range(i + 1, n):
                if D[i, j] < 22:
                    continue
                d = np.minimum(D[:, i], D[:, j])
                m = (guv * np.minimum(d, T) ** 1.0).sum()
                sy = min((guv * ((D[:, i] < D[:, j]) & (D[:, i] < T))).sum(), (guv * ((D[:, j] <= D[:, i]) & (D[:, j] < T))).sum())
                m -= 8.0 * min(sy, 4)                          # iki takım da kalabalık olmalı
                if eniyi is None or m < eniyi[0]:
                    eniyi = (m, i, j)
        if eniyi is None:
            for o in L:
                o["takim"], o["t_guven"] = "a", 0.3
            return
        _, i, j = eniyi
        for _ in range(4):                                       # merkezleri yumuşat
            d = np.stack([D[:, i], D[:, j]], 1)
            a = d.argmin(1)
            yk = d.min(1) < T
            y = []
            for t, m0 in ((0, i), (1, j)):
                s = np.nonzero((a == t) & yk)[0]
                y.append(int(s[np.argmin(D[np.ix_(s, s)].sum(1))]) if len(s) else m0)
            if y == [i, j]:
                break
            i, j = y
        d = np.stack([D[:, i], D[:, j]], 1)
        a = d.argmin(1)
        aykiri = d.min(1) >= T
        ayr = np.abs(d[:, 0] - d[:, 1]) / (d.sum(1) + 1e-6)
        gx = np.array([o["g"][0] for o in v])
        gz = np.array([o["g"][1] for o in v])
        # hücum eden takım a: savunan takım (b) +x kalesine daha yakındır
        ort = []
        for t in (0, 1):
            s = (a == t) & ~aykiri & (gx > 0)
            ort.append(np.mean(gx[s]) if s.any() else -99)
        ad = {0: "a", 1: "b"} if ort[1] >= ort[0] else {0: "b", 1: "a"}
        for q, o in enumerate(v):
            o["takim"] = ad[int(a[q])]
            o["t_guven"] = float(np.clip(0.35 + 0.9 * ayr[q], 0, 1))
            if aykiri[q]:
                o["takim"] = "h"
                o["t_guven"] = 0.5
        # kaleciler: kaleye en yakın aykırı renk (kale ağzında duran için biraz daha az aykırılık yeter)
        L2 = self.s.L / 2
        for s, t in ((1, "kb"), (-1, "ka")):
            c = [q for q in range(n) if (aykiri[q] and s * gx[q] > L2 - 17 and abs(gz[q]) < 16)
                 or (d[q].min() > 30 and s * gx[q] > L2 - 7 and abs(gz[q]) < 7)]
            if c:
                q = max(c, key=lambda q: s * gx[q] - 0.5 * abs(gz[q]))
                v[q]["takim"], v[q]["t_guven"] = t, 0.8
        # üçten çok "hakem" olmaz: fazlası en yakın takıma, düşük güvenle
        h = [q for q in range(n) if v[q]["takim"] == "h"]
        if len(h) > 3:
            h.sort(key=lambda q: -d[q].min())
            for q in h[3:]:
                v[q]["takim"], v[q]["t_guven"] = ad[int(a[q])], 0.25
        for o in L:
            o.setdefault("takim", "?")
            o.setdefault("t_guven", 0.2)

    def toplar(self, L):
        """Beklenen boyda küçük, parlak, yuvarlak lekeler (çizgi ve oyuncu dışında)."""
        k = self.k
        J = bulanik(0.4 * k.rgb[..., 0] + 0.25 * k.rgb[..., 1] + 0.35 * k.rgb[..., 2], 0.6) / (k.yerel + 8)
        yasak = genislet(self.cizgi_m | self.direk_m, 1)
        dolu = np.zeros_like(yasak)
        for o in L:
            x0, y0 = o["x0"], o["y0"]
            dolu[y0:y0 + o["m"].shape[0], x0:x0 + o["m"].shape[1]] |= o["m"]
        m = (J > 1.45) & genislet(k.bolge, 2) & ~dolu
        et, n = etiketle(m)
        if not n:
            return []
        boy = np.bincount(et.ravel(), minlength=n + 1)
        ys, xs = np.nonzero(et)
        e = et[ys, xs]
        cx, cy = np.bincount(e, xs, n + 1) / np.maximum(boy, 1), np.bincount(e, ys, n + 1) / np.maximum(boy, 1)
        x0, x1 = np.full(n + 1, 1e9), np.full(n + 1, -1e9)
        y0, y1 = x0.copy(), x1.copy()
        np.minimum.at(x0, e, xs)
        np.maximum.at(x1, e, xs)
        np.minimum.at(y0, e, ys)
        np.maximum.at(y1, e, ys)
        g = self.km.yere(np.c_[cx, cy] - self.c.mrk, 0.11)[0]
        P = self.km.yansit(np.c_[np.nan_to_num(g[:, 0]), np.full(n + 1, .11), np.nan_to_num(g[:, 1])])[1][0]
        cap = 0.22 * self.km.f[0] / np.maximum(P, 1)
        son = []
        for i in range(1, n + 1):
            en, yk = x1[i] - x0[i] + 1, y1[i] - y0[i] + 1
            if not np.isfinite(g[i]).all() or not self.icte(g[i, 0], g[i, 1], 1.5) or cap[i] < 1.2:
                continue
            u = max(en, yk)
            if u > 2.0 * cap[i] + 2.5 or u < 0.5 * cap[i] or min(en, yk) < 0.5 * u or boy[i] < 0.5 * en * yk or boy[i] < 3:
                continue
            xi, yi = int(round(cx[i])), int(round(cy[i]))
            r = int(math.ceil(u / 2 + 2.5))
            if xi - r < 0 or yi - r < 0 or xi + r >= k.w or yi + r >= k.h:
                continue
            cev = k.cim[yi - r:yi + r + 1, xi - r:xi + r + 1]
            halka = np.concatenate([cev[0], cev[-1], cev[:, 0], cev[:, -1]]).mean()
            if yasak[yi, xi] or halka < 0.6:
                continue
            c = k.rgb[yi, xi]
            z = float(J[yi, xi])
            sic = 1 - (c.max() - c.min()) / (c.max() + 1)
            boyut = math.exp(-abs(math.log(max(u, 1) / max(cap[i], 1))) * 1.0)
            # beyaz çorap, ayakkabı ve baş da top gibi görünür: oyuncunun dibindeki aday kesin sayılmaz, üst gövdedeki atılır
            ya = 0.0
            for o in L + self.elenen:
                (kx0, ky0, kx1, ky1), pay = o["kutu"], 0.13 * o["H0"]
                if kx0 - pay <= xi <= kx1 + pay and ky0 - 1 <= yi <= max(ky1, o["ayak"][1]) + pay:
                    ya = 1.0 if yi < ky0 + 0.4 * (ky1 - ky0) and kx0 <= xi <= kx1 else max(ya, 0.6)
            if ya == 1.0:
                continue
            p = min(1.0, (z - 1.2) / 1.2) * (0.4 + 0.6 * sic) * boyut * halka * (1 - ya)
            son.append({"px": [float(cx[i]), float(cy[i])], "x": float(g[i, 0]), "z": float(g[i, 1]), "puan": round(float(p), 3),
                        "cap_px": round(float(u), 1), "beklenen_px": round(float(cap[i]), 1)})
        son.sort(key=lambda q: -q["puan"])
        return son[:8]


# ---------------- ipucuyla kamera ----------------

def bakis(C, G, uv, f):
    """C'den bakan, G'yi uv pikselinde gören, yuvarlanması 0 dönmeler (N,3,3)."""
    d = G - C
    d /= np.linalg.norm(d, axis=1, keepdims=True) + 1e-9
    yk = np.array([0.0, 1.0, 0.0])

    def cerceve(F):
        F = F / (np.linalg.norm(F, axis=1, keepdims=True) + 1e-9)
        sag = np.cross(F, yk)
        sag /= np.linalg.norm(sag, axis=1, keepdims=True) + 1e-9
        return np.stack([sag, np.cross(F, sag), F], 1)
    R = cerceve(d)
    n = np.sqrt(1 + (uv ** 2).sum() / f ** 2)
    for _ in range(4):
        R = cerceve(d * n[:, None] - (uv[0] / f)[:, None] * R[:, 0] - (uv[1] / f)[:, None] * R[:, 1])
    return R


def ipucu_baslangic(coz, X, uv, en_cok=30):
    """Yalnız işaretli noktalardan kamera adayları: kaba konum/odak ızgarası, sonra noktalara LM."""
    w = coz.k.w
    G, m = X.mean(0), uv.mean(0)
    ix = np.arange(-110, 111, 14.0)
    a, b, c, f = (q.ravel() for q in np.meshgrid(ix, ix, [4.0, 9.0, 16.0, 26.0, 40.0], np.geomspace(0.65, 6.0, 10) * w, indexing="ij"))
    dis = (np.abs(a) > 42) | (np.abs(b) > 30)
    C, f = np.c_[a, c, b][dis], f[dis]
    km = Kameralar(bakis(C, G[None], m, f), C, f)

    def rms(k):
        p, z = k.yansit(X)
        return np.sqrt(((p - uv) ** 2).sum(-1).mean(1)) + 1e4 * (z.min(1) < 0.5)
    km = km.sec(np.argsort(rms(km))[:900])
    n, M = len(km), len(X)
    Xi = np.broadcast_to(np.r_[X, X], (n, 2 * M, 3))
    hd = np.broadcast_to(np.r_[uv, uv], (n, 2 * M, 2))
    nr = np.broadcast_to(np.r_[np.tile([1.0, 0], (M, 1)), np.tile([0, 1.0], (M, 1))], (n, 2 * M, 2))
    for _ in range(30):
        km = coz._adim(km, Xi, hd, nr, np.full((n, 2 * M), 1 / (3 * coz.birim) ** 2), 1.0, False, 1e-2)[0]
    r = rms(km) + 1e4 * ((km.C[:, 1] < 1.5) | (km.C[:, 1] > 80))
    iyi = r < 60 * coz.birim
    if not iyi.any():
        return None, float(r.min())
    km, r = km.sec(iyi), r[iyi]
    return km.sec(coz.benzersiz(km, -r - 3 * np.abs(km.yuvarlanma()), en_cok, 1.5)), float(r.min())


def ipucu_coz(coz, X, uv, oto):
    """İpucu noktalarına uyan adaylar arasından çizgilere en iyi oturanı seçer."""
    b = coz.birim

    def sap(km):
        return np.linalg.norm(km.yansit(X)[0][0] - uv, axis=1)
    aday = [t for q, _ in oto[:12] for t in (q, q.ikiz()) if np.median(sap(t)) < 22 * b]
    km, en = ipucu_baslangic(coz, X, uv)
    ters = False
    if km is not None:
        aday += [km.sec(i) for i in range(len(km))]
    if len(X) >= 4 and en > 12 * b:
        # sol/sağ karıştırılmış olabilir: z ekseni ters çevrilince noktalar oturuyorsa söylenir
        km2, en2 = ipucu_baslangic(coz, X * [1, 1, -1], uv)
        ters = km2 is not None and en2 < 0.4 * en
    son = []
    for q in aday:
        q = coz.ince_lm(q, [t * b + 1 for t in (26, 18, 12, 8, 6, 5)], ipucu=(X, uv, 5 * b), en_cok=1500)
        o = coz.olc(q)
        son.append((q, oturma(o) - 0.012 * float(np.median(sap(q))) / b))
    son.sort(key=lambda a: -a[1])
    li = []
    for q, _ in son[:5]:
        q, o = coz.parlat(q, ipucu=(X, uv, 15 * b))
        d = sap(q)
        li.append((q, o, d, coz.son_H))
    li.sort(key=lambda a: 0.012 * float(np.median(a[2])) / b - oturma(a[1]))
    return [a for a in li if np.median(a[2]) < 25 * b], ters


# ---------------- güven ----------------

def gorunen_yer(coz, km, adim=3.0):
    """Karede görünen saha noktaları."""
    L, W = coz.s.L / 2, coz.s.W / 2
    a, b = (q.ravel() for q in np.meshgrid(np.arange(-L + 1.5, L, adim), np.arange(-W + 1.5, W, adim), indexing="ij"))
    X = np.c_[a, np.zeros(len(a)), b]
    p, z = km.yansit(X)
    return X[(z[0] > 1) & (np.abs(p[0][:, 0]) < coz.mrk[0]) & (np.abs(p[0][:, 1]) < coz.mrk[1])]


def kare_yeri(coz, km):
    """Kareye eşit yayılmış piksellerin sahadaki karşılıkları."""
    a, b = (q.ravel() for q in np.meshgrid(np.linspace(-0.9, 0.9, 25), np.linspace(-0.9, 0.9, 15)))
    g = np.nan_to_num(km.yere(np.c_[a, b] * coz.mrk)[0], nan=999.0)
    g = g[(np.abs(g[:, 0]) < coz.s.L / 2) & (np.abs(g[:, 1]) < coz.s.W / 2)]
    return np.c_[g[:, 0], np.zeros(len(g)), g[:, 1]]


def yer_hatasi(coz, km, H, hata_px, X):
    """Kalibrasyonun X yer noktalarında bıraktığı belirsizlik (cm, medyan): kovaryans + çizgi artığının yere düşen hali."""
    P = km.kamerada(X)[0]
    x, y = P[:, 0] / P[:, 2], P[:, 1] / P[:, 2]
    f, R = km.f[0], km.R[0]
    s = np.zeros(len(x))
    gu = np.stack([f / P[:, 2], s, -f * x / P[:, 2]], -1)
    gv = np.stack([s, f / P[:, 2], -f * y / P[:, 2]], -1)
    J = np.stack([np.c_[np.cross(P, g), -(g @ R), f * q] for g, q in ((gu, x), (gv, y))], 1)     # d(uv)/d(kamera)
    Y = np.stack([(g @ R)[:, [0, 2]] for g in (gu, gv)], 1)                                      # d(uv)/d(yer)
    try:
        # komşu pikseller bağımsız ölçü değildir: etkin ölçü sayısı ~ n/12
        K = np.linalg.inv(H[:7, :7] + 1e-9 * np.eye(7)) * max(hata_px, 0.3) ** 2 * 12
        Yi = np.linalg.inv(Y)
    except np.linalg.LinAlgError:
        return 999.0
    T = Yi @ J
    V = T @ K @ T.transpose(0, 2, 1)
    kv = np.sqrt(np.clip(V[:, 0, 0] + V[:, 1, 1], 0, None))
    ar = 0.35 * hata_px * np.sqrt((Yi ** 2).sum((1, 2)) / 2)            # artığın bir bölümü sistematik sayılır
    # saha düz değildir: ortası 20-40 cm yüksektir (su akışı). Alçak ve uzak kamerada bu, yerde büyür
    bo = 0.05 * np.hypot(X[:, 0] - km.C[0, 0], X[:, 2] - km.C[0, 2]) / max(float(km.C[0, 1]), 1.0)
    return float(np.median(np.sqrt(kv ** 2 + ar ** 2 + bo ** 2)) * 100)


def ayri_mi(coz, a, b, saha_b=None, esik=1.0):
    """İki çözüm yerde belirgin biçimde farklı mı (180° bakışık olan aynı sayılır)? Saha ölçüleri ayrıysa görünen
    kaleye göre karşılaştırılır."""
    X = gorunen_yer(coz, a)
    if len(X) < 4:
        return True
    p = a.yansit(X)[0][0]
    kay = (coz.s.L - saha_b.L) / 2 * (1 if np.median(X[:, 0]) > 0 else -1) if saha_b else 0.0
    d = []
    for q in (b, b.ikiz()):
        g = np.nan_to_num(q.yere(p)[0], nan=500.0)
        d.append(np.median(np.hypot(g[:, 0] + kay - X[:, 0], g[:, 1] - X[:, 2])))
    return min(d) > esik


def guven_ver(coz, r, hata_cm, direk):
    """Kamera güveni (yuksek / orta / dusuk) ve nedenleri. Üç şeye bakar: modelin çizgileri fotoğrafta bulunuyor mu (ileri),
    ikinci bir kamera da neredeyse aynı kadar uyuyor mu (oran), fotoğraftaki uzun çizgiler modelde var mı (oturma Q)."""
    o, Q, u, b = r["o"], r["Q"], [], coz.birim
    oran = r["Q2"] / max(Q, 1e-6)
    sap = r.get("ipucu_px")
    emin = sap is not None and len(sap) >= 4 and np.median(sap) < 6 * b          # dört nokta tuttu: ikinci kamera ihtimali kalmaz
    iyi = [a for a, (p, _) in o["parca"].items() if p > 0.6]
    xy = [a for a in iyi if a.startswith(("tac", "ceza_yan", "altipas_yan"))]
    zy = [a for a in iyi if a.startswith(("orta", "kale", "ceza_on", "altipas_on")) and a != "orta_yuvarlak"]
    egri = [a for a in iyi if "yay" in a or "yuvarlak" in a]
    kotu = {a: p for a, (p, w) in o["parca"].items() if p < 0.5 and w > 60 * b}
    kayma = [abs(d["kayma"]) - 1.2 * d["kal"] for d in direk.values() if d["zitlik"] > 8]
    direk_kotu = len(kayma) >= 2 and np.median(kayma) > 2.5 * b

    if (o["ileri"] < 0.75 or len(iyi) < 3 or hata_cm > 80 or o["bolge"] < 0.5 or max(kayma, default=0) > 12 * b
            or not (xy and zy or egri) or (not emin and oran > (0.96 if Q >= 1.3 else 0.88))
            or (not emin and Q < 1.3 and o["ileri"] < 0.9) or (direk_kotu and (kotu or oran > 0.92))):
        guven = "dusuk"
    elif (Q < 1.3 or (not emin and oran > 0.92) or len(iyi) < 4 or not (xy and zy) or hata_cm > 30 or o["bolge"] < 0.75
          or o["ileri"] < 0.88 or kotu or direk_kotu):
        guven = "orta"
    else:
        guven = "yuksek"

    if o["ileri"] < 0.88:
        u.append(f"kameranın beklediği çizgilerin yalnız %{100 * o['ileri']:.0f}'i fotoğrafta bulundu")
    if Q < 1.3:
        u.append((f"işaretlediğin noktalar tuttu ama çizgi oturması zayıf (oturma {Q:.2f})" if emin else
                  f"çizgi oturması zayıf (oturma {Q:.2f}; iyi karelerde 1,4 ve üstü)")
                 + ": fotoğrafta sahaya ait olmayan uzun çizgiler (çim dokusu, pano, gölge) var ya da kamera kayık")
    if oran > 0.92 and not emin:
        u.append(f"ikinci bir kamera da neredeyse aynı kadar uyuyor ({r['Q2']:.2f} / {Q:.2f}); en az 4 ipucu noktası ver")
    if len(iyi) < 4 or not xy or not zy:
        u.append("karede az saha çizgisi görünüyor: " + (", ".join(iyi) or "yok"))
    if hata_cm > 30:
        u.append(f"yer belirsizliği yüksek (~{hata_cm:.0f} cm): yakın mesafeler ve ofsayt gibi ince kararlar bu kadar oynar; "
                 "çizgiler tam oturmuyorsa düzeltmeye kamera.noktalar ekle")
    if kotu:
        u.append("şu çizgiler fotoğraftakiyle örtüşmüyor ya da görünmüyor: " + ", ".join(kotu) + "; o bölgedeki yerler kayık olabilir")
    if direk_kotu or max(kayma, default=0) > 12 * b:
        u.append("kale direkleri kameranın dediği yerde görünmüyor; kontrol.png'de mor çizgilere bak")
    return guven, u


def sayi_guveni(guven, n):
    """Oyuncu sayısı olağan dışıysa kamera da şüphelidir: çok azsa ya da çok fazlaysa güven bir basamak iner."""
    u = []
    if n < 3:
        u.append(f"yalnız {n} oyuncu bulundu; kamera yanlışsa oyuncular da bulunamaz, kontrol.png'ye bak")
    elif n > 27:
        u.append(f"{n} kişi bulundu; fazlalar (yazı, çizgi, top toplayıcı) olabilir, kontrol.png'ye bak")
    if n < 3 or n > 34:
        guven = {"yuksek": "orta"}.get(guven, "dusuk")
    return guven, u


def kale_yonu(coz, km):
    """Dünya, karede görünen (ikisi de görünüyorsa büyük görünen) kale +x'te olacak biçimde çevrilmeli mi?"""
    boy = []
    for s in (1, -1):
        X = np.array([(s * coz.s.L / 2, y, z) for y in (0, KALE_YUK) for z in (-KALE_YARI, KALE_YARI)])
        p, z = km.yansit(X)
        ic = z[0].min() > 1 and (np.abs(p[0]) < 1.02 * coz.mrk).all(1).any()
        boy.append(float(np.hypot(*np.ptp(p[0], 0))) if ic else 0.0)
    if max(boy) > 0:
        return boy[1] > boy[0]
    X = gorunen_yer(coz, km)
    return len(X) > 0 and float(np.median(X[:, 0])) < 0


def oturma(o):
    """Tek sayılık oturma puanı: çizgi payı + dar bantta kalan pay (0-2)."""
    return o["S"] * (1 + o["ince"])


def kamera_bul(coz, noktalar, saha_acik=True):
    """Kamerayı ve (saha_acik ise) sahanın gerçek ölçüsünü çözer; sonuç sözlüğü döner ya da None."""
    oto = coz.coz()
    ilk, uy = coz.s, []

    def bitir(q, o, H):
        """Adayın saha ölçüsüyle birlikte son hali: (kamera, ölçü, belirsizlik matrisi, saha)."""
        coz.saha_ver(ilk)
        coz.son_H = H
        if saha_acik:
            q, o, _ = coz.saha_olc(q, o)
        else:
            q, o = coz.onar(q, o)
        return q, o, coz.son_H, coz.s

    def sonuc(li, kaba=()):
        """İlk aday seçilir; ondan yerde belirgin ayrı duran en iyi adayın puanı (Q2) güven için saklanır."""
        km, o, H, saha = li[0]
        coz.saha_ver(saha)
        ayri = [oturma(a[1]) for a in li[1:] if ayri_mi(coz, km, a[0], a[3])]
        ayri += [oturma(b) for a, b in kaba if ayri_mi(coz, km, a, ilk)]
        return {"km": km, "o": o, "Q": oturma(o), "Q2": max(ayri, default=0.0), "H": H, "uyari": uy}
    if noktalar:
        X, uv = noktalar
        li, ters = ipucu_coz(coz, X, uv, oto)
        if ters:
            uy.append("ipucu noktalarında sol ile sağ karışmış görünüyor (sol = -z: +x kalesine hücum eden oyuncunun solu)")
        if li:
            r = sonuc([bitir(q, o, H) if i == 0 else (q, o, H, ilk) for i, (q, o, _, H) in enumerate(li)])
            return {**r, "yontem": "ipucu", "ipucu_px": li[0][2]}
        uy.append("ipucu noktalarına uyan bir kamera bulunamadı; otomatik çözüm kullanıldı")
    if not oto:
        return None
    sec = []                                                     # birbirinden ayrı ilk birkaç aday sonuna kadar çözülür
    for q, o in oto:
        if len(sec) < 4 and all(ayri_mi(coz, a, q) for a in sec):
            sec.append(q)
    li = []
    for q in sec:
        coz.saha_ver(ilk)
        li.append(bitir(*coz.parlat(q), coz.son_H))
    li.sort(key=lambda a: -oturma(a[1]))
    return {**sonuc(li, oto), "yontem": "oto"}


def kamera_sakla(imza, coz, r):
    """Çözülen kameranın kare.json'da saklanan tam duyarlıklı hali."""
    km = r["km"]
    return {"imza": imza, "R": km.R[0].tolist(), "C": km.C[0].tolist(), "f": float(km.f[0]), "k1": float(km.k1[0]),
            "saha": [coz.s.L, coz.s.W], "H": np.asarray(r["H"], float).tolist(), "Q2": r["Q2"], "uyari": r["uyari"], "yontem": r["yontem"],
            **({"ipucu_px": np.asarray(r["ipucu_px"], float).tolist()} if "ipucu_px" in r else {})}


def kamera_oku(yol, imza, coz):
    """Aynı kare ve aynı kamera ipucuyla daha önce çözülmüşse kamerayı kare.json'dan geri kurar; yoksa None."""
    try:
        c = json.loads(yol.read_text(encoding="utf-8"))["cozum"]
        if c["imza"] != imza:
            return None
        km = Kameralar([c["R"]], [c["C"]], [c["f"]], [c["k1"]])
        coz.saha_ver(Saha(*c["saha"]))
        r = {"km": km, "H": np.array(c["H"], float), "Q2": c["Q2"], "uyari": list(c["uyari"]), "yontem": c["yontem"]}
        if "ipucu_px" in c:
            r["ipucu_px"] = np.array(c["ipucu_px"], float)
    except (OSError, ValueError, KeyError, TypeError):
        return None
    r["o"] = coz.olc(km)
    r["Q"] = oturma(r["o"])
    return r


# ---------------- düzeltme dosyası ----------------

TAKIMLAR = ("a", "b", "ka", "kb", "h", "?")
UST_ALAN = {"kamera", "oyuncular", "top", "takimlar", "isik", "yoksay", "not"}
OYUNCU_ALAN = {"id", "takim", "no", "ad", "durus", "yon", "sil", "ekle", "aday", "px", "x", "z", "havada", "duzlem", "kutu", "renk", "not"}


def sayi_mi(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)


def sayilar(v, n, ne, ornek):
    """n sonlu sayılık liste; değilse açık hata."""
    if not (isinstance(v, (list, tuple)) and len(v) == n and all(sayi_mi(q) for q in v)):
        cik(f"{ne}: {n} sayılık liste olmalı, örnek {ornek}")
    return [float(q) for q in v]


def renk_mi(v):
    return isinstance(v, str) and len(v) == 7 and v[0] == "#" and all(c in "0123456789abcdefABCDEF" for c in v[1:])


def duzeltme_oku(yol, gen, yuk):
    """duzeltme.json'u okur ve kamera çözülmeden önce bütün alanlarını denetler (hata 1 dakika sonra çıkmasın)."""
    try:
        d = json.loads(Path(yol).read_text(encoding="utf-8-sig"))
    except OSError as h:
        cik(f"düzeltme dosyası açılamadı: {h}")
    except ValueError as h:
        cik(f"düzeltme dosyası geçerli JSON değil: {h}")

    def nesne(v, ne, alanlar):
        if not isinstance(v, dict):
            cik(f"{ne} bir nesne ({{ … }}) olmalı")
        for a in v:
            if a not in alanlar:
                print(f"UYARI: {ne}: tanınmayan alan \"{a}\" kullanılmadı (geçerli: {', '.join(sorted(alanlar))})")
        return v

    def liste(v, ne):
        if not isinstance(v, list):
            cik(f"{ne} bir liste ([ … ]) olmalı")
        return v

    def piksel(v, ne):
        x, y = sayilar(v, 2, ne, "[812, 431]")
        if not (-0.15 * gen <= x <= 1.15 * gen and -0.15 * yuk <= y <= 1.3 * yuk):       # kadrajdan taşan ayak olabilir
            cik(f"{ne}: [{x:g}, {y:g}] resmin ({gen}x{yuk}) dışında")

    def duzlem(v, ne, alanlar):
        nesne(v, ne, alanlar)
        if len([a for a in alanlar if a in v]) != 1 or not all(sayi_mi(v[a]) for a in alanlar if a in v):
            cik(f"{ne}: tek bir düzlem sayısı olmalı, örnek {{\"x\": 51.5}}")
    nesne(d, "düzeltme dosyası", UST_ALAN)
    kd = nesne(d.get("kamera") or {}, "kamera", {"noktalar", "cevir"})
    ad = Saha().noktalar()
    for i, n in enumerate(liste(kd.get("noktalar") or [], "kamera.noktalar")):
        ne = f"kamera.noktalar[{i}]"
        nesne(n, ne, {"px", "saha", "xyz"})
        piksel(n.get("px"), ne + ".px")
        if "xyz" in n:
            sayilar(n["xyz"], 3, ne + ".xyz", "[52.5, 0, -20.16]")
        elif n.get("saha") not in ad:
            cik(f"{ne}: bilinmeyen nokta adı \"{n.get('saha')}\". Adların listesi: python kare3d.py --noktalar")
    if len(kd.get("noktalar") or []) == 1:
        cik("kamera ipucu için en az 2 nokta gerekir (4 ve üstü iyi olur)")
    for i, q in enumerate(liste(d.get("oyuncular") or [], "oyuncular")):
        ne = f"oyuncular[{i}]"
        nesne(q, ne, OYUNCU_ALAN)
        if q.get("ekle"):
            if "px" not in q and "aday" not in q:
                cik(f"{ne}: eklenen oyuncuya \"px\": [ayak_x, ayak_y] ya da \"aday\": numara gerekir")
        elif not isinstance(q.get("id"), int):
            cik(f"{ne}: \"id\" gerekir (kontrol.png'deki numara); yeni oyuncu için \"ekle\": true yaz")
        if q.get("takim") is not None and q["takim"] not in TAKIMLAR:
            cik(f"{ne}: takim şunlardan biri olmalı: {', '.join(TAKIMLAR)}")
        if "px" in q:
            piksel(q["px"], ne + ".px")
        if "kutu" in q:
            k = sayilar(q["kutu"], 4, ne + ".kutu", "[430, 400, 512, 520]")
            if k[2] - k[0] < 2 or k[3] - k[1] < 2:
                cik(f"{ne}.kutu: [x0, y0, x1, y1] sırasıyla sol, üst, sağ, alt olmalı")
        if ("x" in q) != ("z" in q) or not all(sayi_mi(q[a]) for a in "xz" if a in q):
            cik(f"{ne}: \"x\" ve \"z\" birlikte ve sayı olmalı (metre)")
        if q.get("yon") is not None and not sayi_mi(q["yon"]):
            cik(f"{ne}: \"yon\" derece olmalı (0 = +x, 90 = +z), örnek 35")
        if q.get("havada") and not ("x" in q or q.get("duzlem")):
            cik(f"{ne}: havadaki oyuncu için gövdenin durduğu dik düzlem gerekir, örnek \"duzlem\": {{\"x\": 51.5}}")
        if q.get("duzlem"):
            duzlem(q["duzlem"], ne + ".duzlem", ("x", "z"))
        if q.get("renk") is not None and not renk_mi(q["renk"]):
            cik(f"{ne}: \"renk\" #rrggbb olmalı")
    if d.get("top"):
        t = nesne(d["top"], "top", {"px", "yukseklik", "duzlem", "sil", "not"})
        if not t.get("sil"):
            piksel(t.get("px"), "top.px")
            if not sayi_mi(t.get("yukseklik", 0)):
                cik("top: \"yukseklik\" metre olmalı, örnek 0.11")
            if t.get("duzlem"):
                duzlem(t["duzlem"], "top.duzlem", ("x", "y", "z"))
    for t, r in nesne(d.get("takimlar") or {}, "takimlar", {"degistir", "a", "b", "ka", "kb", "h"}).items():
        if t in TAKIMLAR:
            for p, v in nesne(r, f"takimlar.{t}", {"forma", "sort", "corap"}).items():
                if p in ("forma", "sort", "corap") and not renk_mi(v):
                    cik(f"takimlar.{t}.{p}: #rrggbb olmalı, örnek #c8102e")
    if d.get("isik") not in (None, "gece", "gunduz"):
        cik("isik \"gece\" ya da \"gunduz\" olmalı")
    for i, k in enumerate(liste(d.get("yoksay") or [], "yoksay")):
        sayilar(k, 4, f"yoksay[{i}]", "[1040, 30, 1180, 70]")
    return d


def ipucu_noktalari(duz, saha, kare, mrk):
    """duzeltme.kamera.noktalar -> (dünya, merkezli çalışma pikseli)."""
    li = (duz.get("kamera") or {}).get("noktalar") or []
    if not li:
        return None
    ad = saha.noktalar()
    X = np.array([n["xyz"] if "xyz" in n else ad[n["saha"]] for n in li], float)
    return X, (np.array([n["px"] for n in li], float) + 0.5) * kare.olcek - 0.5 - mrk


def isin_kes(km, uv, duzlem):
    """Pikselden çıkan ışının dik düzlemle (x ya da z sabit) ya da yükseklikle (y) kesişimi."""
    d, C = km.isin(np.array([uv], float))[0, 0], km.C[0]
    for a, i in (("x", 0), ("y", 1), ("z", 2)):
        if a in duzlem:
            if abs(d[i]) < 1e-9:
                return None
            t = (float(duzlem[a]) - C[i]) / d[i]
            return C + t * d if t > 0 else None
    return None


def kontrol_kati(gen):
    """kontrol.png'nin fotoğrafa göre büyütme oranı."""
    return max(1.0, min(3.0, KONTROL_GEN / gen))


def oyuncu_duzelt(bul, L, adaylar, duz, ol):
    """Düzeltmeleri uygular: silme ve ekleme önce (pikseller yeniden paylaştırılır), sonra elle verilen ayak ve kutu."""
    def cal(p):
        return (p[0] + 0.5) * ol - 0.5, (p[1] + 0.5) * ol - 0.5
    no = {o["id"]: o for o in L}
    silinen = {q.get("id") for q in duz.get("oyuncular") or [] if q.get("sil")}
    yerli = [q for q in duz.get("oyuncular") or [] if not q.get("ekle") and "px" in q and q["id"] in no]
    kayan = []
    for q in yerli:                                              # numaralar başka bir çalıştırmadan kalmış olabilir
        p = cal(q["px"])
        H = max(float(bul._al(bul.dy, *p)), 8.0)
        if q.get("havada") or math.dist(no[q["id"]]["ayak"], p) < 1.2 * H:
            continue
        kayan += [f"id {q['id']} için yazılan {q['px']} pikselinde {k} numara duruyor" for k, o in no.items()
                  if k != q["id"] and k not in silinen and math.dist(o["ayak"], p) < 0.5 * H][:1]
    if len(kayan) > 1:
        cik("oyuncu numaraları kaymış: " + "; ".join(kayan[:4]) + ". kontrol.png'ye bakıp düzeltmeyi yeniden numarala")
    kat, uzak, katli = kontrol_kati(bul.k.gen0), [], 0
    for q in yerli:                                              # ayak noktası, bulunan kişiden bir boy uzağa yazılmış
        o, H = no[q["id"]], max(no[q["id"]]["H0"], 8.0)
        d = math.dist(o["ayak"], cal(q["px"]))
        if q.get("havada") or q.get("sil") or d < H:
            continue
        uzak.append((q["id"], d / ol))
        katli += kat > 1.05 and math.dist(o["ayak"], cal([v / kat for v in q["px"]])) < 0.5 * H
    if katli > 1:
        cik(f"düzeltmedeki pikseller kontrol.png'nin görüntü koordinatından okunmuş ({katli} oyuncu); o resim {kat:.2f} kat "
            "büyütülmüştür. Pikseli resmin kenarındaki cetvelden ya da foto_izgara.py ile oku")
    for i, d in uzak:
        print(f"UYARI: {i} numaranın ayak noktası bulunan kişiden {d:.0f} piksel uzağa yazılmış; numara ve piksel doğru mu bak")
    ekli = False
    for i, q in enumerate(duz.get("oyuncular") or []):
        ne = f"oyuncular[{i}]"
        if not q.get("ekle"):
            if q["id"] not in no:
                cik(f"{ne}: id {q['id']} yok. Var olanlar: {', '.join(map(str, no))}")
            no[q["id"]].setdefault("elle", {}).update(q)
            continue
        if "px" in q:
            x, y = cal(q["px"])
        elif q["aday"] in range(1, len(adaylar) + 1):
            e = adaylar[q["aday"] - 1]
            (x, y), pay = e["ayak"], (e["kutu"][3] - e["kutu"][1]) / max(e["H0"], 1.0)
            print(f"UYARI: {ne}: e{q['aday']} için ayak noktası lekenin altından alındı"
                  + (f" (leke bir oyuncu boyunun yalnız %{100 * pay:.0f}'i)" if pay < 0.8 else "")
                  + "; yer metrelerce kayabilir. foto_izgara.py ile bakıp \"px\": [ayak_x, ayak_y] ekle")
        else:
            cik(f"{ne}: aday {q['aday']} yok (e1 … e{len(adaylar)}); kontrol.png'deki numarayı ya da \"px\" yaz")
        H = float(bul._al(bul.dy, x, y))
        if H < 4 and not q.get("havada") and "x" not in q:
            cik(f"{ne}: eklenen ayak noktası sahaya düşmüyor {q.get('px')}")
        H = max(H, 8.0)
        for k, o in no.items():
            if k not in silinen and math.dist(o.get("ayak") or (o["x"], o["y"]), (x, y)) < 0.12 * H:
                print(f"UYARI: {ne}: eklenen oyuncu {k} numaranın üstünde; aynı kişiyse satırı sil, değilse \"kutu\" ver")
                break
        yeni = q.get("id", max(no, default=0) + 1)
        if yeni in no:
            cik(f"{ne}: {yeni} numarası zaten var; eklenen oyuncuya id verme ya da boş bir numara ver")
        no[yeni] = {"id": yeni, "x": x, "y": y, "H0": H, "H": H * bul.ks, "e": float(bul._al(bul.dx, x, y)) / H, "puan": 1.0,
                    "elle": dict(q)}
        ekli = True
    kalan = [o for o in no.values() if not (o.get("elle") or {}).get("sil")]
    if ekli or len(kalan) != len(no):
        bul.maskele([o for o in kalan if not o.get("yatik")])
    for o in kalan:
        if "m" not in o:                                         # altında ayrışan piksel yok: kutu şablondan
            H = o["H"]
            x0, y0 = int(np.clip(o["x"] - 0.18 * H, 0, bul.k.w - 3)), int(np.clip(o["y"] - H, 0, bul.k.h - 3))
            o["m"] = np.ones((max(2, int(o["y"]) - y0), max(2, int(0.36 * H))), bool)
            o["x0"], o["y0"] = x0, y0
            bul.olc(o)
    for o in kalan:
        q = o.get("elle") or {}
        if "kutu" in q:
            bul.kutudan(o, [*cal(q["kutu"][:2]), *cal(q["kutu"][2:])], kalan)
        if "px" in q and not q.get("havada"):
            o["ayak"] = cal(q["px"])
            bul.yerlestir(o)
            if "kutu" not in q:
                o["kutu"][3] = max(o["kutu"][3], int(math.ceil(o["ayak"][1])))
    return kalan


# ---------------- çıktı ----------------

RENK = {"a": (255, 74, 74), "b": (90, 165, 255), "ka": (255, 90, 230), "kb": (40, 220, 170), "h": (255, 220, 40), "?": (240, 240, 240)}


def yazi(boy):
    try:
        return ImageFont.load_default(size=boy)
    except TypeError:                                            # eski Pillow
        return ImageFont.load_default()


def kontur_cikar(m):
    """Maskenin en uzun dış sınırı: piksel köşelerinden sıralı, sadeleştirilmiş çokgen."""
    m = np.pad(m, 1)
    kom = {}
    ys, xs = np.nonzero(m)
    for y, x in zip(ys.tolist(), xs.tolist()):
        if not m[y - 1, x]:
            kom.setdefault((x, y), []).append((x + 1, y))
        if not m[y, x + 1]:
            kom.setdefault((x + 1, y), []).append((x + 1, y + 1))
        if not m[y + 1, x]:
            kom.setdefault((x + 1, y + 1), []).append((x, y + 1))
        if not m[y, x - 1]:
            kom.setdefault((x, y + 1), []).append((x, y))
    en = []
    while kom:
        b = next(iter(kom))
        yol, p = [b], b
        while p in kom:
            q = kom[p].pop()
            if not kom[p]:
                del kom[p]
            yol.append(q)
            p = q
            if p == b:
                break
        if len(yol) > len(en):
            en = yol
    p = np.array(en, float) - 1
    kal = np.zeros(len(p), bool)
    kal[[0, -1]] = True
    yg = [(0, len(p) - 1)]                                       # Douglas-Peucker, yığınla
    while yg:
        a, b = yg.pop()
        if b - a < 2:
            continue
        u, q = p[b] - p[a], p[a + 1:b] - p[a]
        n = np.hypot(*u)
        d = np.abs(q[:, 0] * u[1] - q[:, 1] * u[0]) / n if n > 1e-9 else np.hypot(q[:, 0], q[:, 1])
        j = int(np.argmax(d))
        if d[j] > 0.75:
            j += a + 1
            kal[j] = True
            yg += [(a, j), (j, b)]
    return p[kal]


def cizgiler(coz, km, olcek):
    """Modelin görünen çizgileri, özgün piksel olarak çoklu çizgi parçaları."""
    X, _, _, N = coz.s.ornekle(0.5, 0.4)
    p, z = km.yansit(X)
    p = (p[0] + coz.mrk + 0.5) / olcek - 0.5
    g = np.array([coz.k.gen0, coz.k.yuk0])
    ic = (z[0] > 1) & (p > -0.05 * g).all(1) & (p < 1.05 * g).all(1)
    son = []
    for i in range(N.max() + 1):
        n = np.nonzero(N == i)[0]
        if i == len(coz.s.p0):
            n = np.r_[n, n[:1]]                                  # orta yuvarlak kapanır
        a = []
        for j in n:
            if ic[j]:
                a.append([round(float(p[j, 0]), 1), round(float(p[j, 1]), 1)])
            else:
                son.append(a)
                a = []
        son.append(a)
    return [a for a in son if len(a) > 1]


def kale_telleri(coz, km, olcek):
    """Kale çerçevesi (direkler + üst direk), özgün piksel."""
    son = []
    for s in (1, -1):
        x, d, u = s * (coz.s.L / 2 - CIZGI_K / 2), KALE_YARI + DIREK_K / 2, KALE_YUK + DIREK_K / 2
        p, z = km.yansit(np.array([(x, 0, -d), (x, u, -d), (x, u, d), (x, 0, d)], float))
        if z[0].min() > 1 and (np.abs(p[0]) < 1.6 * coz.mrk).all(1).any():
            son.append([tuple(v) for v in ((p[0] + coz.mrk + 0.5) / olcek - 0.5).tolist()])
    return son


def kontrol_ciz(yol, im, sonuc, teller, ipucu):
    """Fotoğraf üstünde saha çizgileri, kale (mor), oyuncu kutuları ve ayak noktaları."""
    kat, G0, Y0 = kontrol_kati(im.width), im.width, im.height
    im = im.resize((round(im.width * kat), round(im.height * kat)), Image.LANCZOS)
    d = ImageDraw.Draw(im)

    def k(p):
        return p[0] * kat, p[1] * kat
    for c in sonuc["cizgiler_px"]:
        d.line([k(p) for p in c], fill=(0, 240, 255), width=1)
    for t in teller:
        d.line([k(p) for p in t], fill=(255, 0, 255), width=1)
    for p, ad in ipucu:
        x, y = k(p)
        d.line([x - 9, y, x + 9, y], fill=(255, 140, 0), width=2)
        d.line([x, y - 9, x, y + 9], fill=(255, 140, 0), width=2)
        d.text((x + 8, y + 4), ad, fill=(255, 140, 0), font=yazi(13))
    f = yazi(17)
    for o in sonuc["oyuncular"]:
        r = RENK[o["takim"]]
        x0, y0, x1, y1 = (v * kat for v in o["kutu"])
        d.rectangle([x0, y0, x1, y1], outline=r, width=1)
        x, y = k(o["px"])
        d.ellipse([x - 4, y - 4, x + 4, y + 4], fill=r, outline=(0, 0, 0))
        m = f"{o['id']}{o['takim']}"
        d.rectangle([x0, y0 - 20, x0 + d.textlength(m, font=f) + 4, y0 - 1], fill=(0, 0, 0))
        d.text((x0 + 2, y0 - 20), m, fill=r, font=f)
    for a in sonuc["oyuncu_adaylari"]:                           # oyuncu sayılmayan lekeler: turuncu, yalnız altında çizgi
        x0, y0, x1, y1 = (v * kat for v in a["kutu"])
        d.line([x0, y1 - 4, x0, y1, x1, y1, x1, y1 - 4], fill=(255, 150, 40), width=2)
        d.text((x1 + 2, y1 - 16), f"e{a['no']}", fill=(255, 150, 40), font=yazi(15))
    if sonuc["top"]:
        x, y = k(sonuc["top"]["px"])
        d.ellipse([x - 11, y - 11, x + 11, y + 11], outline=(255, 255, 0), width=2)
    for i, t in enumerate(sonuc["top_adaylari"][:5]):
        x, y = k(t["px"])
        d.text((x + 10, y - 18), f"t{i + 1}", fill=(255, 255, 0), font=yazi(14))
    q, c = sonuc["kalite"], sonuc["kamera"]["konum"]
    m = (f"guven: {q['guven']}  yontem: {q['yontem']}  hata: {q['hata_px']} px / ~{q['hata_cm']} cm  "
         f"kamera: x {c[0]:.1f} y {c[1]:.1f} z {c[2]:.1f}  fov {sonuc['kamera']['fov']:.1f}  oyuncu: {len(sonuc['oyuncular'])}")
    d.rectangle([0, 0, d.textlength(m, font=f) + 12, 24], fill=(0, 0, 0))
    d.text((6, 2), m, fill=(255, 255, 255), font=f)
    fc, ad = yazi(13), 50 if G0 < 1500 else 100                  # cetvel: duzeltme.json'a yazılacak özgün pikseller
    d.rectangle([0, im.height - 20, im.width, im.height], fill=(0, 0, 0))
    d.rectangle([im.width - 40, 26, im.width, im.height], fill=(0, 0, 0))
    for v in range(0, G0, ad):
        d.line([v * kat, im.height - 20, v * kat, im.height - 14], fill=(255, 255, 0), width=1)
        if v * kat < im.width - 80:
            d.text((v * kat + 3, im.height - 17), str(v), fill=(255, 255, 0), font=fc)
    for v in range(ad, Y0, ad):
        if 40 < v * kat < im.height - 30:
            d.line([im.width - 40, v * kat, im.width - 34, v * kat], fill=(255, 255, 0), width=1)
            d.text((im.width - 32, v * kat - 8), str(v), fill=(255, 255, 0), font=fc)
    im.save(yol)


def bakis_yonleri(konum, x, z):
    """(x, z)'deki kişinin fotoğrafta uzağa, sağa, kameraya ve sola bakarkenki yon değerleri."""
    u = math.degrees(math.atan2(z - konum[2], x - konum[0]))
    return [round((u + a + 180) % 360 - 180) for a in (0, 90, 180, -90)]


def parca_ciz(klasor, im, oyuncular, konum):
    """Oyuncu parçaları: büyütülmüş, numaralı; sayfa başına 10. Sarı çizgi ayak noktası, sağ üstteki dört sayı yon değerleridir."""
    for e in klasor.glob("parca_*.png"):                         # yalnız bu aracın önceki sayfaları
        e.unlink()
    KG, KY, S = 300, 460, 5
    f, fk = yazi(20), yazi(16)
    for n, i0 in enumerate(range(0, len(oyuncular), 10)):
        li = oyuncular[i0:i0 + 10]
        s = Image.new("RGB", (KG * S, KY * math.ceil(len(li) / S)), (18, 18, 22))
        d = ImageDraw.Draw(s)
        for i, o in enumerate(li):
            x0, y0, x1, y1 = o["kutu"]
            g = max(max(y1 - y0, 12) * 1.30 * (KG - 8) / (KY - 38), (x1 - x0) * 1.15)
            h = g * (KY - 38) / (KG - 8)
            sx, sy = (x0 + x1 - g) / 2, (y0 + y1 - h) / 2
            p = im.crop([round(sx), round(sy), round(sx + g), round(sy + h)]).resize((KG - 8, KY - 38), Image.BICUBIC)
            X, Y = (i % S) * KG + 4, (i // S) * KY + 32
            s.paste(p, (X, Y))
            d.text((X + 2, Y - 28), f"{o['id']}  {o['takim']}  x {o['x']:.1f}  z {o['z']:.1f}", fill=RENK[o["takim"]], font=f)
            ax, ay = X + (o["px"][0] - sx) * (KG - 8) / g, Y + (o["px"][1] - sy) * (KG - 8) / g
            if X < ax < X + KG - 8 and Y < ay < Y + KY - 38:
                d.line([ax - 8, ay, ax + 8, ay], fill=(255, 255, 0), width=2)
            gx, gy = X + KG - 8 - 62, Y + 34                     # yön gülü: yukarı = uzağa, aşağı = kameraya bakıyor
            d.rectangle([gx - 58, gy - 34, gx + 62, gy + 36], fill=(0, 0, 0))
            d.line([gx - 9, gy, gx + 9, gy], fill=(150, 150, 150), width=1)
            d.line([gx, gy - 9, gx, gy + 9], fill=(150, 150, 150), width=1)
            for v, (bx, by) in zip(bakis_yonleri(konum, o["x"], o["z"]), ((0, -22), (34, 0), (0, 22), (-34, 0))):
                m = str(v)
                d.text((gx + bx - d.textlength(m, font=fk) / 2, gy + by - 9), m, fill=(150, 255, 170), font=fk)
        s.save(klasor / f"parca_{n + 1}.png")


def kusbakisi_ciz(yol, sonuc, saha, coz, km):
    """Yukarıdan yerleşim; +x (görünen kale) sağda, z aşağı doğru artar. Açık yeşil: kameranın gördüğü yer."""
    M, P = 15.0, 60
    G, Y = int(saha.L * M + 2 * P), int(saha.W * M + 2 * P)
    im = Image.new("RGB", (G, Y), (24, 74, 40))
    d = ImageDraw.Draw(im)

    def k(x, z):
        return P + (x + saha.L / 2) * M, P + (z + saha.W / 2) * M

    def nokta(x, z, r, renk, **ek):
        x, y = k(x, z)
        d.ellipse([x - r, y - r, x + r, y + r], fill=renk, **ek)
    gx, gz = np.meshgrid(np.arange(-saha.L / 2 - 4, saha.L / 2 + 4, 0.5), np.arange(-saha.W / 2 - 4, saha.W / 2 + 4, 0.5))
    p, z = km.yansit(np.c_[gx.ravel(), np.zeros(gx.size), gz.ravel()])
    ic = (z[0] > 1) & (np.abs(p[0]) < coz.mrk).all(1)
    boya = Image.fromarray((ic.reshape(gx.shape) * 255).astype(np.uint8)).resize((round(gx.shape[1] * M / 2), round(gx.shape[0] * M / 2)))
    im.paste((36, 100, 56), [int(v) for v in k(-saha.L / 2 - 4.25, -saha.W / 2 - 4.25)], boya)
    beyaz = (235, 245, 235)
    for a, b in zip(saha.p0.tolist(), saha.p1.tolist()):
        d.line([k(*a), k(*b)], fill=beyaz, width=2)
    for cx, cz, r, o, y in saha.yay.tolist():
        d.line([k(cx + r * math.cos(q), cz + r * math.sin(q)) for q in np.linspace(o - y, o + y, 80)], fill=beyaz, width=2)
    for s in (1, -1):
        (x0, y0), (x1, y1) = k(s * saha.L / 2, -KALE_YARI), k(s * (saha.L / 2 + 2), KALE_YARI)
        d.rectangle([min(x0, x1), y0, max(x0, x1), y1], outline=(255, 255, 255), width=2)
        nokta(s * (saha.L / 2 - PENALTI_D), 0, 3, beyaz)
    c = sonuc["kamera"]["konum"]
    gx, gy = k(c[0], c[2])
    x, y = min(max(gx, 16), G - 16), min(max(gy, 16), Y - 16)
    f, m = yazi(16), "kamera"
    if (x, y) != (gx, gy):                                       # kamera çizimin dışında: kenarda ok ve uzaklık
        u = np.array([gx - x, gy - y])
        m, u = f"kamera {np.hypot(*u) / M:.0f} m uzakta", u / np.hypot(*u)
        n = np.array([-u[1], u[0]])
        d.polygon([tuple(np.array([x, y]) + p) for p in (u * 12, -u * 8 + n * 8, -u * 8 - n * 8)], fill=(255, 160, 0))
    else:
        d.rectangle([x - 9, y - 7, x + 9, y + 7], fill=(255, 160, 0))
    d.text((min(x + 15, G - 6 - d.textlength(m, font=f)), y - 28 if y > Y / 2 else y + 12), m, fill=(255, 160, 0), font=f)
    for o in sonuc["oyuncular"]:
        nokta(o["x"], o["z"], 11, RENK[o["takim"]], outline=(0, 0, 0), width=2)
        x, y = k(o["x"], o["z"])
        if o["yon"] is not None:
            a = math.radians(o["yon"])
            d.line([x + 11 * math.cos(a), y + 11 * math.sin(a), x + 24 * math.cos(a), y + 24 * math.sin(a)], fill=(255, 255, 255), width=3)
        m = str(o["id"])
        d.text((x - d.textlength(m, font=f) / 2, y - 10), m, fill=(0, 0, 0), font=f)
    if sonuc["top"]:
        nokta(sonuc["top"]["x"], sonuc["top"]["z"], 5, (255, 255, 255), outline=(0, 0, 0))
    px, py = 66, 58                                              # pusula: plan.json'daki yon
    d.rectangle([8, 8, 124, 108], fill=(0, 0, 0))
    for m, (bx, by) in (("yon", (0, 0)), ("0", (40, 0)), ("90", (0, 34)), ("180", (-38, 0)), ("-90", (0, -34))):
        d.text((px + bx - d.textlength(m, font=f) / 2, py + by - 10), m, fill=(150, 255, 170), font=f)
    im.save(yol)


# ---------------- ana akış ----------------

def isik_bul(kare):
    """Gece mi gündüz mü: gündüz tribün ve çevre çime yakın aydınlıktadır; projektör altında karanlık kalır."""
    T = kare.rgb.sum(-1)
    cim = float(np.median(T[kare.cim]))
    dis = ~genislet(kare.bolge, 6)
    if dis.mean() < 0.03:
        return "gunduz" if cim > 330 else "gece"
    return "gunduz" if float(np.median(T[dis])) > 0.62 * cim else "gece"


def oyuncu_yaz(bul, km, q, ol, kay):
    """İç kayıttan kare.json oyuncusu (özgün piksel, metre)."""
    e = q.get("elle") or {}
    x, z = q["g"][0] + kay, q["g"][1]
    guven = np.clip(q["puan"] / 1.05, 0.1, 1) * (0.6 + 0.4 * (1 if e.get("takim") else q.get("t_guven", 0.2)))
    if q.get("uzatildi") and "px" not in e:                      # ayağı görünmedi, boydan kestirildi
        guven *= 0.8
    s = {"id": q["id"], "takim": q["takim"], "x": 0.0, "z": 0.0, "px": ozgun(q["ayak"], ol),
         "kutu": [round(v / ol, 1) for v in q["kutu"]],
         "kontur": [[round((u + q["x0"]) / ol, 1), round((v + q["y0"]) / ol, 1)] for u, v in kontur_cikar(q["m"]).tolist()],
         "renk": e.get("renk") or (onalti(q["forma"]) if q.get("forma") is not None else None),
         "guven": round(float(guven), 2),
         "no": e.get("no"), "ad": e.get("ad"), "durus": e.get("durus"), "yon": e.get("yon"), "havada": bool(e.get("havada", False))}
    if e:
        s["elle"] = sorted(a for a in ("takim", "px", "x", "kutu") if a in e)                # gözle doğrulanan alanlar
    if s["havada"]:
        s["px"] = [float(v) for v in e["px"]] if "px" in e else ozgun(q["govde"], ol)
        uv = np.array([(v + 0.5) * ol - 0.5 for v in s["px"]]) - bul.c.mrk
        if e.get("duzlem"):
            X = isin_kes(km, uv, e["duzlem"])
        else:                                                    # yeri "x", "z" ile verildi: bakış ışınının oradaki yüksekliği
            dx = km.isin(uv[None])[0, 0]
            t = np.hypot(e["x"] - km.C[0, 0], e["z"] - km.C[0, 2]) / max(np.hypot(dx[0], dx[2]), 1e-9)
            X = km.C[0] + t * dx
        if X is None:
            cik(f"oyuncu {q['id']}: verilen düzlem kameranın arkasında kalıyor")
        x, z = X[0], X[2]
        s["y"] = round(float(X[1]), 2)                           # gövde ortasının yerden yüksekliği
    elif q.get("yatik"):
        s["yatik"] = True                                        # şablona uymayan leke: yatan, atlayan, eğilen
    if "x" in e and "z" in e:                                    # yeri elle verilen oyuncu
        x, z = float(e["x"]), float(e["z"])
    s["x"], s["z"] = round(float(x), 2), round(float(z), 2)
    return s


def ozgun(p, ol):
    return [round((p[0] + 0.5) / ol - 0.5, 1), round((p[1] + 0.5) / ol - 0.5, 1)]


def top_bul(bul, km, L, duz, ol, uy, kay):
    adaylar = [{"px": ozgun(q["px"], ol), "x": round(q["x"] + kay, 2), "z": round(q["z"], 2), "puan": q["puan"]} for q in bul.toplar(L)]
    q = duz.get("top")
    if q and q.get("sil"):
        return None, adaylar
    if q:
        px = [float(v) for v in q["px"]]
        uv = np.array([(v + 0.5) * ol - 0.5 for v in px]) - bul.c.mrk
        X = isin_kes(km, uv, q.get("duzlem") or {"y": float(q.get("yukseklik", 0.11))})
        if X is None:
            cik("top: verilen piksel bu düzlemle kesişmiyor")
        if X[1] < 0:
            uy.append(f"top yerin altında çıktı (y {X[1]:.2f}); düzlemi ya da pikseli düzelt")
        return {"px": px, "x": round(float(X[0]), 2), "y": round(float(X[1]), 2), "z": round(float(X[2]), 2)}, adaylar
    if adaylar and adaylar[0]["puan"] >= TOP_ESIK and (len(adaylar) < 2 or adaylar[0]["puan"] > 1.25 * adaylar[1]["puan"]):
        a = adaylar[0]
        return {"px": a["px"], "x": a["x"], "y": 0.11, "z": a["z"]}, adaylar
    uy.append("top kesin bulunamadı; kontrol.png'deki t1, t2… adaylarına bak, duzeltme.json'a \"top\" yaz")
    return None, adaylar


def ana():
    for a in (sys.stdout, sys.stderr):
        if hasattr(a, "reconfigure"):
            a.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description="Tek maç karesinden kamerayı ve oyuncuların sahadaki yerlerini (metre) bulur.",
                                 epilog="Çıkış kodu: 0 tamam; 1 dosya ya da düzeltme hatası; 2 kamera bulunamadı; 3 kamera güveni "
                                        "düşük (dosyalar yazıldı ama ipucu noktası verilmeli).")
    ap.add_argument("kare", nargs="?", help="maç karesi (png, jpg)")
    ap.add_argument("--duzeltme", help="duzeltme.json: kamera ipucu, oyuncu ve top düzeltmeleri")
    ap.add_argument("--cikti", help="çıktı klasörü (varsayılan: <kare adı>_kare3d)")
    ap.add_argument("--saha", help="saha ölçüsü biliniyorsa, metre (varsayılan 105x68; çizgiler yetiyorsa araç kendisi ölçer)")
    ap.add_argument("--noktalar", action="store_true", help="ipucunda kullanılabilen nokta adlarını yazar ve çıkar")
    a = ap.parse_args()
    try:
        boy, en = (float(v) for v in (a.saha or "105x68").lower().replace("×", "x").split("x"))
    except ValueError:
        cik("--saha 105x68 biçiminde olmalı")
    if not (85 <= boy <= 125 and 40 <= en <= 95):
        cik("saha ölçüsü olağan dışı (uzunluk 85-125, genişlik 40-95 m)")
    saha = Saha(boy, en)
    if a.noktalar:
        print("Ad -> x, y, z (metre). +x görünen kale; sol = -z, sağ = +z (o kaleye hücum eden oyuncuya göre).\n"
              "Ana tribün karesinde kale sağdaysa uzak kenar sol, yakın kenar sağdır; kale soldaysa tersi.\n"
              "Kale arkasından bakılıyorsa karenin solu sağ (+z), sağı sol (-z) olur.\n"
              "yuvarlak_* çemberin orta çizgiyle ve sahanın boyuna ekseniyle kesiştiği yerdir; karedeki en sol/en sağ ucu değildir.")
        for ad, p in saha.noktalar().items():
            print(f"  {ad:22s} {p[0]:8.2f} {p[1]:6.2f} {p[2]:8.2f}")
        return 0
    if not a.kare:
        cik("maç karesi gerekli: python kare3d.py mac.png (yardım: --help)")
    t0, yol = time.time(), Path(a.kare)
    try:
        im = Image.open(yol)
        yan = im.getexif().get(0x0112, 1) not in (0, 1)          # telefon fotoğrafı: dönüklük EXIF'te yazılı
        im = ImageOps.exif_transpose(im).convert("RGB")
    except (OSError, ValueError) as h:
        cik(f"görüntü açılamadı: {h}")
    if im.width < 480 or im.height < 270:
        cik(f"görüntü çok küçük ({im.width}x{im.height}); en az 480x270, iyi sonuç için 1280 ve üstü gerekir")
    duz = duzeltme_oku(a.duzeltme, *im.size) if a.duzeltme else {}
    kd = duz.get("kamera") or {}

    kare = Kare(im, duz.get("yoksay") or ())
    if kare.cim.mean() < 0.08:
        cik("karede yeterince çim bulunamadı; geniş açılı bir maç karesi ver (yakın plan olmaz)")
    klasor = Path(a.cikti) if a.cikti else yol.with_name(yol.stem + "_kare3d")
    klasor.mkdir(parents=True, exist_ok=True)
    coz = Cozucu(kare, saha)
    imza = hashlib.sha256(b"|".join([Path(__file__).read_bytes(), yol.read_bytes(), json.dumps(
        [boy, en, bool(a.saha), kd.get("noktalar") or [], duz.get("yoksay") or []], sort_keys=True).encode()])).hexdigest()
    r, eski = kamera_oku(klasor / "kare.json", imza, coz), True
    if r is None:
        eski = False
        r = kamera_bul(coz, ipucu_noktalari(duz, saha, kare, coz.mrk), not a.saha) if len(coz.uv) > 30 else None
    if r is None:
        m = np.asarray(im.resize((kare.w, kare.h))).copy()
        m[np.clip(np.round(kare.cy).astype(int), 0, kare.h - 1), np.clip(np.round(kare.cx).astype(int), 0, kare.w - 1)] = [255, 0, 0]
        Image.fromarray(m).save(klasor / "kontrol.png")
        print("KAMERA BULUNAMADI: yeterli saha çizgisi yok. kontrol.png bulunan çizgi piksellerini kırmızı gösterir.\n"
              "duzeltme.json'a kamera.noktalar yaz (en az 4 nokta; adlar: --noktalar) ve yeniden çalıştır.", file=sys.stderr)
        return 2
    # ölçülen saha 105 m değilse dünya görünen kaleye göre kurulur: kale çizgisi hep x = 52,5'te kalır
    kay = (boy - coz.s.L) / 2
    km0 = r["km"]
    cozum = kamera_sakla(imza, coz, r)
    km, o, ol, ipucu = r["km"], r["o"], kare.olcek, r["yontem"] == "ipucu"
    if bool(kd.get("cevir")) != (not ipucu and kale_yonu(coz, km)):
        km = km.ikiz()
    bul = OyuncuBul(coz, km)
    li = bul.bul()
    li += bul.artik_lekeler(li)
    # belirsizlik oyuncuların durduğu yerde ölçülür; oyuncu azsa kareye eşit yayılmış yer noktalarında
    X = np.array([(q["g"][0], 0, q["g"][1]) for q in li if np.isfinite(q["g"]).all()], float).reshape(-1, 3)
    if len(X) < 5:
        X = kare_yeri(coz, km)
    X = X if np.allclose(km.C, km0.C) else X * [-1, 1, -1]
    hata_cm = yer_hatasi(coz, km0, r["H"], o["hata_px"], X) if len(X) else 999.0
    direk = direk_olc(coz, km)
    guven, uy = guven_ver(coz, r, hata_cm, direk)
    guven, uy2 = sayi_guveni(guven, len(li))
    uy = r["uyari"] + uy + uy2
    if km.C[0, 1] < 8:
        uy.append(f"kamera alçak ({km.C[0, 1]:.1f} m): yakın kalenin çevresi güvenilir, uzak yarıdaki yerler metrelerce kayabilir; "
                  "uzaktaki biri bir çizginin üstünde ya da yanındaysa yerini kusbakisi.png'den okuyup \"x\", \"z\" ile ver")
    if ipucu:
        for n, d in zip(kd["noktalar"], r["ipucu_px"]):
            if d > 14 * coz.birim:
                uy.append(f"ipucu noktası çizgilere uymuyor: {n.get('saha', n.get('xyz'))} {d / ol:.0f} px uzakta")

    li.sort(key=lambda q: q["ayak"][0])
    for i, q in enumerate(li):
        q["id"] = i + 1
    aday = bul.adaylar(li)
    li = sorted(oyuncu_duzelt(bul, li, aday, duz, ol), key=lambda q: q["id"])
    bul.takimlar(li)
    td = duz.get("takimlar") or {}
    ters = {"a": "b", "b": "a", "ka": "kb", "kb": "ka"} if td.get("degistir") else {}
    for q in li:
        q["takim"] = (q.get("elle") or {}).get("takim") or ters.get(q["takim"], q["takim"])
    kmd = Kameralar(km.R, km.C + [kay, 0, 0], km.f, km.k1)         # çıktı dünyasındaki kamera
    oyuncular = [oyuncu_yaz(bul, kmd, q, ol, kay) for q in li]
    takim = {}
    for t in ("a", "b", "ka", "kb", "h"):
        takim[t] = {}
        for p in ("forma", "sort", "corap"):
            v = [q[p] for q in li if q["takim"] == t and q.get(p) is not None]
            if v:
                takim[t][p] = onalti(np.median(v, 0))
        takim[t].update(td.get(t) or {})
    top, adaylar = top_bul(bul, kmd, li, duz, ol, uy, kay)
    alinan = {q.get("aday") for q in duz.get("oyuncular") or [] if q.get("ekle")}
    aday = [{"no": i + 1, "px": ozgun(q["ayak"], ol), "kutu": [round(v / ol, 1) for v in q["kutu"]],
             "x": round(float(q["g"][0] + kay), 2), "z": round(float(q["g"][1]), 2)} for i, q in enumerate(aday)
            if i + 1 not in alinan and all(math.dist(q["ayak"], p["ayak"]) > 0.3 * q["H0"] for p in li)]
    for q in oyuncular + ([{**top, "id": 0}] if top else []):    # yanlış okunan piksel çoğu kez saha dışına düşer
        if abs(q["x"]) > boy / 2 + 3 or abs(q["z"]) > en / 2 + 3:
            uy.append((f"{q['id']} numara" if q["id"] else "top") + f" sahanın dışında (x {q['x']:.1f}, z {q['z']:.1f}): piksel yanlış okunmuş "
                      "olabilir; yedek, görevli ya da fotoğrafçıysa sil")
    # fotoğraftan kestirilen, ajanın gözle doğrulaması gereken bilgiler
    tahmin = [] if duz.get("isik") else ["isik"]
    if any(v and "forma" not in (td.get(t) or {}) for t, v in takim.items()):
        tahmin.append("forma")
    if "degistir" not in td and any(q["takim"] in ("a", "b") and not (q.get("elle") or {}).get("takim") for q in li):
        tahmin.append("hucum")

    R, C, f = kmd.R[0], kmd.C[0], float(kmd.f[0])
    sonuc = {
        "surum": 1, "kaynak": {"dosya": yol.stem + "_duz.png" if yan else yol.name, "gen": im.width, "yuk": im.height},
        "saha": {"uzunluk": boy, "genislik": en, "olculen": {"uzunluk": round(coz.s.L, 1), "genislik": round(coz.s.W, 1)}},
        "kamera": {"konum": [round(float(v), 3) for v in C], "ileri": [round(float(v), 6) for v in R[2]],
                   "yukari": [round(float(-v), 6) for v in R[1]],
                   "fov": round(math.degrees(2 * math.atan(im.height * ol / 2 / f)), 3), "odak_px": round(f / ol, 1),
                   "yuvarlanma": round(float(km.yuvarlanma()[0]), 2), "k1": round(float(km.k1[0]), 4)},
        "kalite": {"hata_px": round(o["hata_px"] / ol, 2), "hata_cm": int(round(min(hata_cm, 999))),
                   "cizgi": round(math.sqrt(max(o["ileri"], 0) * max(o["geri"], 0)), 2), "guven": guven, "yontem": r["yontem"],
                   "oturma": round(r["Q"], 2), "ikinci": round(r["Q2"], 2),
                   "direk_px": {k: round(v["kayma"] / ol, 1) for k, v in direk.items()}, "tahmin": tahmin, "uyarilar": uy},
        "cizgiler_px": cizgiler(coz, km, ol), "takimlar": takim, "oyuncular": oyuncular, "top": top, "top_adaylari": adaylar,
        "oyuncu_adaylari": aday, "isik": duz.get("isik") or isik_bul(kare), "cozum": cozum}
    if yan:                                                      # sonraki araçlar EXIF'e bakmaz: düzeltilmiş kare yanına yazılır
        im.save(klasor / sonuc["kaynak"]["dosya"])
    (klasor / "kare.json").write_text(json.dumps(sonuc, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
    kontrol_ciz(klasor / "kontrol.png", im, sonuc, kale_telleri(coz, km, ol),
                [(n["px"], n.get("saha", "xyz")) for n in kd.get("noktalar") or []])
    parca_ciz(klasor, im, oyuncular, sonuc["kamera"]["konum"])
    kusbakisi_ciz(klasor / "kusbakisi.png", sonuc, saha, coz, kmd)

    q = sonuc["kalite"]
    print(f"Kamera: x {C[0]:.1f}, yükseklik {C[1]:.1f}, z {C[2]:.1f} m · fov {sonuc['kamera']['fov']:.1f}° · yöntem {r['yontem']}"
          + (" · önceki çözüm kullanıldı" if eski else ""))
    print(f"Güven: {guven} · çizgi hatası {q['hata_px']} px · yer belirsizliği ~{q['hata_cm']} cm"
          + (" · direk sapması " + ", ".join(f"{k} {v} px" for k, v in q["direk_px"].items()) if direk else ""))
    if kay or coz.s.W != en:
        print(f"Saha: çizgilerden {coz.s.L:.1f} x {coz.s.W:.1f} m ölçüldü; yerler görünen kaleye göre {boy:g}x{en:g} dünyasına yazıldı")
    say = {t: sum(p["takim"] == t for p in oyuncular) for t in TAKIMLAR}
    print(f"Oyuncu: {len(oyuncular)} (" + ", ".join(f"{t} {n}" for t, n in say.items() if n) + ")"
          + (f" · top x {top['x']}, y {top['y']}, z {top['z']}" if top else "") + f" · ışık {sonuc['isik']}")
    if aday:
        print("Oyuncu sayılmayan lekeler (" + ", ".join(f"e{p['no']}" for p in aday) + "): kontrol.png'de turuncu; oyuncuysa "
              f"{{\"ekle\": true, \"aday\": {aday[0]['no']}, \"takim\": \"a\", \"px\": [ayak_x, ayak_y]}} yaz, değilse bırak")
    if oyuncular:
        v = bakis_yonleri(sonuc["kamera"]["konum"], *(float(np.median([p[a] for p in oyuncular])) for a in "xz"))
        print(f"Yön (plan.json \"yon\"): bu karenin ortasında uzağa bakan {v[0]}, sağa {v[1]}, kameraya {v[2]}, sola {v[3]}; "
              "her oyuncununki parca_*.png'de sağ üstte")
    if tahmin:
        ad = {"isik": f"ışık ({sonuc['isik']}) → \"isik\"", "forma": "forma renkleri → \"takimlar\"",
              "hucum": "a = görünen kaleye hücum eden takım → \"takimlar\": {\"degistir\": true ya da false}"}
        print("TAHMİN, gözle doğrula ve düzeltmeye yaz: " + "; ".join(ad[t] for t in tahmin))
    for u in uy:
        print(f"UYARI: {u}")
    print(f"Yazıldı: {klasor} ({time.time() - t0:.0f} sn). Önce kontrol.png'ye bak: çizgiler, kutular, takımlar.")
    if guven == "dusuk":
        print("GÜVEN DÜŞÜK: bu yerleşimi kullanma. duzeltme.json'a kamera.noktalar yaz (en az 4 nokta; adlar: --noktalar).",
              file=sys.stderr)
        return 3
    return 0


if __name__ == "__main__":
    sys.exit(ana())
