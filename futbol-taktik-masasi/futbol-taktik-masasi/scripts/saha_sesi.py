"""3D filmin sesi: tribün uğultusu, vuruş, file, gol patlaması, kamera geçişleri. Hepsi hesapla üretilir; kayıt, indirme, servis yok.

Kullanım:
  python saha_sesi.py film/sahne.json -o film/ses.wav                 # sahne3d.py ya da tekrar3d.py çıktısı
  python saha_sesi.py film/sahne.json -o film/ses.wav --konusma ses.wav   # konuşma öne alınır, tribün onun altında kısılır

Olaylar sahne dosyasından okunur: şutun, pasın, kurtarışın, golün film saniyesi çekimlerin zaman akışından bulunur.
Zaman donunca tribün boğuklaşır, film yavaşladıkça vuruşlar uzar ve kalınlaşır. Yalnız numpy ister.
"""

import argparse
import json
import sys
import wave
from pathlib import Path

import numpy as np

sys.stdout.reconfigure(encoding="utf-8")
SR = 48000


# ------------------------------------------------------------------ temel araçlar
def bant(x, alt, ust, egim=0.35):
    """Yumuşak kenarlı bant geçiren süzgeç (FFT). alt / ust Hz; None = sınırsız."""
    n = len(x)
    F = np.fft.rfft(x, axis=0)
    f = np.maximum(np.fft.rfftfreq(n, 1 / SR), 1e-3)
    H = np.ones_like(f)
    if alt:
        H *= 1 / (1 + (alt / f) ** (2 / egim))
    if ust:
        H *= 1 / (1 + (f / ust) ** (2 / egim))
    return np.fft.irfft(F * (H if x.ndim == 1 else H[:, None]), n, axis=0)


def katla(x, ir):
    """FFT ile katlama; x (n,) ya da (n,2), ir (m,2)."""
    if x.ndim == 1:
        x = np.stack([x, x], 1)
    n = len(x) + len(ir) - 1
    N = 1 << int(np.ceil(np.log2(n)))
    return np.fft.irfft(np.fft.rfft(x, N, axis=0) * np.fft.rfft(ir, N, axis=0), N, axis=0)[:n]


def yanki_izi(rng, sure=2.2, parlak=3800):
    """Stadyum yankısı: üstel sönen, tizleri önce ölen stereo gürültü."""
    n = int(sure * SR)
    t = np.arange(n) / SR
    g = rng.standard_normal((n, 2))
    iz = bant(g, 160, parlak) * np.exp(-t * 3.0 / sure)[:, None] + bant(g, 140, 1100) * 0.8 * np.exp(-t * 2.2 / sure)[:, None]
    iz *= np.minimum(1, t / 0.035)[:, None]                                 # ilk yansıma 10–40 ms sonra
    return iz / np.sqrt((iz ** 2).sum(0))


def egri(t, noktalar):
    """[(sn, değer), …] doğrusal ara değer."""
    a = np.array(sorted(noktalar), float)
    return np.interp(t, a[:, 0], a[:, 1])


# ------------------------------------------------------------------ tribün
UNLU = {"a": ((760, 1), (1250, 0.6), (2650, 0.25), (3500, 0.1)), "o": ((480, 1), (880, 0.65), (2500, 0.12), (3300, 0.06)),
        "e": ((520, 1), (1850, 0.4), (2550, 0.25), (3500, 0.1)), "u": ((340, 1), (800, 0.4), (2300, 0.06), (3300, 0.03))}


def ses_tablosu(f0, unlu, rng, n=2048):
    """Tek dönemlik insan sesi: gırtlak darbesi + ünlünün biçimlendiricileri."""
    k = np.arange(1, max(2, int(5200 / f0)))
    f = k * f0
    g = k ** -0.9
    H = sum(a / (1 + ((f - m) / (70 + m * 0.07)) ** 2) for m, a in UNLU[unlu]) + 0.02
    faz = rng.uniform(0, 2 * np.pi, len(k))
    th = np.arange(n) / n * 2 * np.pi
    w = (g * H)[:, None] * np.sin(k[:, None] * th[None] + faz[:, None])
    w = w.sum(0)
    return w / np.sqrt((w ** 2).mean())


def sesler(n, rng, adet, bas, sure, f0, unluler, yukselis=0.0):
    """Çok sayıda insan sesi üst üste. bas(rng) → başlangıç (sn), sure(rng) → uzunluk (sn), f0 = (alt, üst) Hz."""
    out = np.zeros((n, 2))
    tablo = {}
    for _ in range(adet):
        b, s = int(bas(rng) * SR), int(sure(rng) * SR)
        if b >= n or b + s <= 0 or s < 400:
            continue
        if b < 0:
            s += b
            b = 0
        s = min(s, n - b)
        p0 = np.exp(rng.uniform(np.log(f0[0]), np.log(f0[1])))
        u = unluler[rng.integers(len(unluler))]
        kutu = (u, int(np.log2(p0 / 60) * 3))
        if kutu not in tablo:
            tablo[kutu] = ses_tablosu(60 * 2 ** ((kutu[1] + 0.5) / 3), u, rng)
        x = np.linspace(0, 1, s)
        titre = 1 + 0.012 * np.sin(np.arange(s) / SR * 2 * np.pi * rng.uniform(4.2, 6.5) + rng.uniform(0, 6)) + 0.02 * np.interp(x * 12, np.arange(14), rng.standard_normal(14))
        perde = p0 * titre * (1 + yukselis * np.sin(np.pi * np.minimum(1, x * 1.3)) - 0.10 * x)
        i = (np.cumsum(perde) / SR * 2048).astype(np.int64) & 2047
        z = np.minimum(1, x * s / SR / rng.uniform(0.04, 0.12)) * np.clip((1 - x) / rng.uniform(0.15, 0.4), 0, 1)
        v = tablo[kutu][i] * z * rng.uniform(0.3, 1) ** 1.5
        pan = rng.uniform(0.15, 0.85)
        out[b:b + s, 0] += v * np.sqrt(1 - pan)
        out[b:b + s, 1] += v * np.sqrt(pan)
    return out


def ugultu(n, rng):
    """Dolu tribünün sürekli uğultusu: konuşma bandında dalgalanan gürültü + uzak sesler."""
    t = np.arange(n) / SR
    g = rng.standard_normal((n, 2)) + 0.7 * rng.standard_normal((n, 1))
    out = np.zeros((n, 2))
    for alt, ust, k in ((90, 260, 0.35), (260, 620, 1.0), (620, 1250, 0.72), (1250, 2600, 0.30), (2600, 6000, 0.09)):
        m = max(4, int(n / SR * 2.6) + 3)                                  # her bant kendi hızında dalgalanır
        dalga = np.stack([np.interp(t * 2.6, np.arange(m), 1 + 0.34 * rng.standard_normal(m)) for _ in range(2)], 1)
        b = bant(g, alt, ust, 0.25)
        out += b / b.std() * k * np.clip(dalga, 0.25, 2)
    s = n / SR
    v = sesler(n, rng, int(s * 26), lambda r: r.uniform(-1, s), lambda r: r.uniform(0.25, 1.5), (110, 330), "aoeu")
    v = bant(v, 180, 2600)
    return out / out.std() * 0.8 + v / (v.std() + 1e-9) * 0.42


def patlama(n, rng, t0, uzun=6.5):
    """Gol: binlerce kişinin bağırışı. Yarım saniyede dolar, birkaç saniye sürer, alkışa döner."""
    t = np.arange(n) / SR - t0
    v = sesler(n, rng, 420, lambda r: t0 + 0.03 + abs(r.normal(0, 0.28)), lambda r: r.uniform(1.4, uzun), (190, 470), "aooae", 0.10)
    v += 0.8 * sesler(n, rng, 260, lambda r: t0 + 0.5 + r.uniform(0, uzun * 0.8), lambda r: r.uniform(0.4, 1.6), (210, 520), "aoe", 0.06)
    g = rng.standard_normal((n, 2))
    z = np.clip(t / 0.45, 0, 1) ** 1.5 * np.exp(-np.clip(t - 2.2, 0, None) / 3.4)
    h = (bant(g, 330, 1500, 0.3) * 1.5 + bant(g, 1500, 5000, 0.3) * 0.55) * z[:, None]
    alkis = np.zeros(n)
    for b in rng.uniform(t0 + 0.8, t0 + uzun + 2.5, 2600):                  # tek tek avuç sesleri
        i, m = int(b * SR), 380
        if 0 <= i < n - m:
            alkis[i:i + m] += rng.standard_normal(m) * np.exp(-np.arange(m) / 70) * rng.uniform(0.2, 1)
    alkis = bant(alkis, 700, 5200)
    return v / (np.abs(v).max() + 1e-9) * 1.0 + h / (np.abs(h).max() + 1e-9) * 0.85 + np.stack([alkis, np.roll(alkis, 190)], 1) / (np.abs(alkis).max() + 1e-9) * 0.22


def off(n, rng, t0):
    """Kaçan ya da kurtarılan top: kısa 'ooo'."""
    v = sesler(n, rng, 320, lambda r: t0 + 0.05 + abs(r.normal(0, 0.16)), lambda r: r.uniform(0.7, 1.9), (170, 400), "oou", -0.12)
    return v / (np.abs(v).max() + 1e-9)


# ------------------------------------------------------------------ tek sesler
def vurus(rng, yavas=1.0, sert=1.0):
    """Topa vuruş: alçalan gümbürtü + deri şaklaması. yavas > 1: ağır çekim."""
    s = 0.30 * yavas ** 0.7
    t = np.arange(int(s * SR)) / SR
    k = yavas ** 0.55
    f = (62 + 150 * np.exp(-t * 34 / k)) / k ** 0.6
    x = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 17 / k) * 1.0
    g = rng.standard_normal(len(t))
    x += bant(g, 700 / k ** 0.5, 3600 / k ** 0.5) * np.exp(-t * 150 / k) * 1.5 * sert
    x += bant(g, 200, 900) * np.exp(-t * 55 / k) * 0.8
    x *= np.minimum(1, t / 0.0012)
    return x / np.abs(x).max()


def file_sesi(rng, yavas=1.0):
    """Topun ağa girişi: hışırtı + ipin gerilmesi."""
    s = 0.75 * yavas ** 0.5
    t = np.arange(int(s * SR)) / SR
    g = rng.standard_normal(len(t))
    x = bant(g, 1700, 7500) * np.minimum(1, t / 0.02) * np.exp(-t * 7.5 / yavas ** 0.5) + 0.5 * bant(g, 5000, 12000) * np.exp(-t * 14)
    x += 0.6 * bant(g, 120, 420) * np.exp(-t * 22)
    return x / np.abs(x).max()


def eldiven(rng):
    t = np.arange(int(0.16 * SR)) / SR
    x = bant(rng.standard_normal(len(t)), 350, 2600) * np.exp(-t * 42) + 0.8 * np.sin(2 * np.pi * 105 * t) * np.exp(-t * 30)
    return x / np.abs(x).max()


def ruzgar(rng, sure, tepe=0.55, ust=2400, alt=180):
    """Kamera uçuşu: hızlandıkça açılan hava sesi (stereo, soldan sağa)."""
    n = int(sure * SR)
    x = np.arange(n) / n
    z = np.where(x < tepe, (x / tepe) ** 2.2, np.clip((1 - x) / (1 - tepe), 0, 1) ** 1.6)
    g = rng.standard_normal(n)
    out = np.zeros(n)
    kat = 7
    for i in range(kat):                                                    # süzgeç frekansı zarfla birlikte gezer
        m = alt * (ust / alt) ** (i / (kat - 1))
        w = np.exp(-((z * (kat - 1) * 0.95 - i) / 1.15) ** 2)
        b = bant(g, m * 0.72, m * 1.4, 0.3)
        out += b / b.std() * w
    out *= z
    pan = 0.25 + 0.5 * x
    out = np.stack([out * np.sqrt(1 - pan), out * np.sqrt(pan)], 1)
    return out / np.abs(out).max()


def donma(rng):
    """Zaman durur: kısa ters rüzgâr + derin, uzayan vuruş."""
    n1, t2 = int(0.32 * SR), np.arange(int(1.9 * SR)) / SR
    x = np.arange(n1) / n1
    a = bant(rng.standard_normal(n1), 500, 5000) * x ** 3
    b = np.sin(2 * np.pi * np.cumsum(38 + 46 * np.exp(-t2 * 9)) / SR) * np.exp(-t2 * 2.3) + 0.25 * bant(rng.standard_normal(len(t2)), 60, 260) * np.exp(-t2 * 4)
    return np.concatenate([a / np.abs(a).max() * 0.45, b / np.abs(b).max()]), n1 / SR


# ------------------------------------------------------------------ zaman çizelgesi
class Akis:
    """Film saniyesi ↔ oyun anı (yonetmen.js ile aynı kural)."""

    def __init__(self, S):
        self.C, t = [], 0.0
        for c in S["cekimler"]:
            self.C.append((t, t + c["sure"], c))
            t += c["sure"]
        self.sure = S.get("sure") or t

    @staticmethod
    def an(c, f):
        g = c.get("g", 0)
        if not isinstance(g, list):
            return float(g)
        if not isinstance(g[0], list):
            return g[0] + (g[1] - g[0]) * f
        a = np.array(g, float)
        return float(np.interp(f, a[:, 0], a[:, 1]))

    def gecisler(self, g0):
        """Oyunun g0 anından ileri doğru geçilen film saniyeleri: [(t, hız, çekim adı)] (hız 1 = gerçek zaman)."""
        out = []
        for t0, t1, c in self.C:
            f = np.linspace(0, 1, max(2, int((t1 - t0) * 240)))
            g = np.array([self.an(c, x) for x in f])
            i = np.nonzero((g[:-1] < g0 - 0.005) & (g[1:] >= g0 - 0.005))[0]
            if len(i):
                k = i[0]
                h = (g[k + 1] - g[k]) / ((f[1] - f[0]) * (t1 - t0))
                out.append((t0 + (t1 - t0) * float(f[k] + (f[1] - f[0]) * (g0 - g[k]) / max(1e-9, g[k + 1] - g[k])), float(h), c["ad"]))
        return out

    def donuk(self, adim=0.05):
        """Zamanın durduğu film aralığı eğrisi: 1 = donuk."""
        t = np.arange(0, self.sure + adim, adim)
        v = np.zeros(len(t))
        for t0, t1, c in self.C:
            m = (t >= t0) & (t <= t1)
            v[m] = [1.0 if abs(self.an(c, min(1, (x - t0) / (t1 - t0) + 0.01)) - self.an(c, max(0, (x - t0) / (t1 - t0) - 0.01))) < 1e-4 else 0.0 for x in t[m]]
        return t, v


def olaylar_bul(S):
    """Sahneden ses olayları: [(tür, oyun anı, şiddet)]."""
    L, P = [], S.get("top") or []
    for i, q in enumerate(P):
        if q["tur"] == "ucus" or q["tur"] == "yer":
            hz = np.linalg.norm(np.array(q["p1"], float) - np.array(q.get("p0") or P[i - 1].get("p0") or P[i - 1].get("p1"), float)) / max(0.05, q["g1"] - q["g0"])
            L.append(("vurus", q["g0"], float(np.clip(hz / 26, 0.25, 1))))
    for o in S["oyuncular"]:
        for e in o.get("eylem") or []:
            if e["tur"] == "ucus" and any(q["tur"] == "ucus" and abs(q["g1"] - e["g"]) < 0.02 for q in P):
                L.append(("eldiven", e["g"], 1.0))
    if S.get("gol"):
        L += [("file", S["gol"]["g"], S["gol"].get("guc", 0.8)), ("gol", S["gol"]["g"] + 0.05, 1.0)]
    elif any(a == "eldiven" for a, _, _ in L):
        L.append(("off", next(g for a, g, _ in L if a == "eldiven"), 1.0))
    return L


def uret(S, tohum=11):
    """Sahne → (n, 2) ses dizisi, -1…1. İkinci dönüş: (saniye, olay) listesi."""
    A, rng = Akis(S), np.random.default_rng(tohum)
    n = int(round(A.sure * SR))
    t = np.arange(n) / SR
    iz = yanki_izi(rng)
    kuru, islak = np.zeros((n, 2)), np.zeros((n, 2))
    not_ = []

    def koy(x, an, k, yanki=0.3, pan=0.5):
        i = int(an * SR)
        if x.ndim == 1:
            x = np.stack([x * np.sqrt(2 * (1 - pan)), x * np.sqrt(2 * pan)], 1)
        if i < 0:
            x, i = x[-i:], 0
        x = x[:n - i]
        if len(x):
            kuru[i:i + len(x)] += x * k
            islak[i:i + len(x)] += x * k * yanki
    olay = olaylar_bul(S)
    # --- tribün: donunca boğuk ve kısık
    td, vd = A.donuk()
    foto = [(t0, t1) for t0, t1, c in A.C if c["ad"] in ("foto", "tara", "acil", "don")]
    donuk = np.interp(t, td, np.convolve(np.pad(vd, 6, "edge"), np.ones(13) / 13, "valid"))
    u = ugultu(n, rng)
    u = katla(u, iz)[:n]
    u /= u.std()
    bogu = bant(u, None, 420, 0.4)
    bogu /= bogu.std()
    gerilim = np.zeros(n)
    for tur, g, _ in olay:                                                  # şuta doğru uğultu yükselir
        if tur == "vurus" and g == max(o[1] for o in olay if o[0] == "vurus"):
            for an, hiz, _ in A.gecisler(g):
                gerilim = np.maximum(gerilim, np.clip(1 - np.abs(t - an) / 1.6, 0, 1) * (t < an + 0.4))
    tribun = u * ((0.072 + 0.05 * gerilim) * (1 - donuk))[:, None] + bogu * (0.05 * donuk)[:, None]
    # --- olaylar
    gol_t = []
    for tur, g, siddet in olay:
        for an, hiz, ad in A.gecisler(g):
            yavas = float(np.clip(1 / max(hiz, 0.05), 1, 9))
            if tur == "vurus":
                koy(vurus(rng, yavas, siddet), an, (0.62 if ad in ("top", "omuz") else 0.42 if ad != "yayin" else 0.26) * (0.55 + 0.45 * siddet), 0.22)
            elif tur == "eldiven":
                koy(eldiven(rng), an, 0.5, 0.25)
            elif tur == "file":
                koy(file_sesi(rng, min(yavas, 3)), an, 0.40 if ad == "kale" else 0.22, 0.25)
            elif tur == "gol":
                gol_t.append(an)
            elif tur == "off":
                tribun += katla(off(n, rng, an), iz)[:n] * 0.05
            not_.append((round(an, 2), tur, ad, round(hiz, 2)))
    for t0, t1, c in A.C:
        if c["ad"] == "sevinc":
            gol_t.append(t0 - 0.05)
    son = -9
    konuk = any(o.get("takim") == "b" for o in S.get("olaylar") or [])      # görüntüdeki gibi: konuk takım atınca ev sahibi susar
    for an in sorted(gol_t):                                                # golün ilk görünüşü tam patlama; sonraki tekrarlar ona karışır
        if an - son < 2.0:
            continue
        p = patlama(n, rng, an)
        if konuk:                                                           # kısa bir "ooo", sessizleşen tribün, uzak köşeden deplasman sesi
            if son < 0:
                tribun *= (1 - 0.55 * np.clip((t - an - 0.5) / 0.9, 0, 1))[:, None]
                tribun += katla(off(n, rng, an + 0.05), iz)[:n] * 0.05
            p = bant(p, 260, 3000) * np.array([0.45, 1.0])
            tribun += (0.22 * p + 0.9 * katla(p, iz)[:n] * 0.32) * (0.5 if son < 0 else 0.42)
        else:
            tribun += (0.55 * p + 0.75 * katla(p, iz)[:n] * 0.32) * (0.62 if son < 0 else 0.5)
        son = an
        not_.append((round(an, 2), "PATLAMA", "", 1))
    # --- kamera geçişleri, donma
    for i, (t0, t1, c) in enumerate(A.C):
        if c.get("gecis") and i:
            s = float(c["gecis"]) + 0.5
            koy(ruzgar(rng, s), t0 - 0.2, 0.17 if c["gecis"] < 1.2 else 0.22, 0.15)
            not_.append((round(t0, 2), "gecis", c["ad"], round(s, 1)))
        if c["ad"] == "yorunge" and not isinstance(c.get("g", 0), list) and i and not any(abs(t0 - b) < 0.2 for _, b in foto):
            x, on = donma(rng)
            koy(x, t0 - on, 0.62, 0.3)
            not_.append((round(t0, 2), "donma", "", 0))
        if c["ad"] == "acil":
            koy(ruzgar(rng, c["sure"] + 0.4, 0.7, 1500, 90), t0, 0.16, 0.2)
        if c["ad"] == "tara":
            s = c["sure"] * 0.62
            x = np.arange(int(s * SR)) / SR
            koy(np.sin(2 * np.pi * np.cumsum(520 + 700 * x / s) / SR) * 0.35 * np.sin(np.pi * x / s) ** 0.6 * (0.6 + 0.4 * np.sin(2 * np.pi * 17 * x)), t0 + 0.05, 0.07, 0.4)
    out = tribun + kuru + katla(islak, iz)[:n] * 0.9
    out *= np.minimum(np.minimum(1, t / 0.25), np.clip((A.sure - t) / 0.6, 0, 1))[:, None]
    return out, sorted(not_), A.sure


def sinirla(x, tavan=0.89):
    """Tepeleri yumuşak bastırır (tanh), böylece vuruş patlamaz."""
    e = np.abs(x) / tavan
    return np.sign(x) * tavan * np.where(e < 0.7, e, 0.7 + 0.3 * np.tanh((e - 0.7) / 0.3))


def wav_oku(yol):
    with wave.open(str(yol)) as w:
        k, b, sr = w.getnchannels(), w.getsampwidth(), w.getframerate()
        ham = w.readframes(w.getnframes())
    if b == 2:
        x = np.frombuffer(ham, "<i2").astype(float) / 32768
    elif b == 3:
        q = np.frombuffer(ham, np.uint8).reshape(-1, 3).astype(np.int32)
        x = ((q[:, 0] | q[:, 1] << 8 | q[:, 2] << 16) << 8 >> 8) / 8388608
    elif b == 4:
        x = np.frombuffer(ham, "<i4").astype(float) / 2147483648
    else:
        sys.exit("HATA: konuşma dosyası 16, 24 ya da 32 bit PCM WAV olmalı.")
    x = x.reshape(-1, k)
    x = x[:, :2] if k >= 2 else np.repeat(x, 2, 1)
    if sr != SR:
        m = int(round(len(x) * SR / sr))
        x = np.stack([np.interp(np.arange(m) * sr / SR, np.arange(len(x)), x[:, i]) for i in (0, 1)], 1)
    return x


def duzey(x):
    """Bütün filmin ses yüksekliği, LUFS (ITU-R BS.1770: K ağırlığı, 400 ms pencere, iki eşik)."""
    z = np.exp(-2j * np.pi * np.fft.rfftfreq(len(x)))
    H = ((1.53512485958697 - 2.69169618940638 * z + 1.19839281085285 * z ** 2) / (1 - 1.69065929318241 * z + 0.73248077421585 * z ** 2)
         * (1 - 2 * z + z ** 2) / (1 - 1.99004745483398 * z + 0.99007225036621 * z ** 2))
    y = np.fft.irfft(np.fft.rfft(x, axis=0) * H[:, None], len(x), axis=0)
    m = len(y) // (SR // 10)
    p = np.convolve((y[:m * (SR // 10)] ** 2).sum(1).reshape(m, -1).mean(1), np.ones(4) / 4, "valid")
    L = lambda v: -0.691 + 10 * np.log10(v + 1e-12)
    p = p[L(p) > -70]
    return float(L(p[L(p) > L(p.mean()) - 10].mean())) if len(p) else -70.0


def soz_bandi(x, alt=300, ust=4000):
    """Konuşmanın anlaşıldığı bant."""
    F, f = np.fft.rfft(x.mean(1)), np.fft.rfftfreq(len(x), 1 / SR)
    F[(f < alt) | (f > ust)] = 0
    return np.fft.irfft(F, len(x))


def cumleler(k):
    """Kayıttaki cümleler: (baş, son) örnek olarak. 0,45 sn'den kısa susma cümleyi bölmez."""
    adim = SR // 100
    m = len(k) // adim
    z = np.convolve(np.sqrt((k[:m * adim].mean(1).reshape(m, adim) ** 2).mean(1)), np.ones(5) / 5, "same")
    L = []
    for i in np.flatnonzero(z > 0.12 * np.sort(z)[-min(m, 30)] + 1e-6):
        if L and i - L[-1][1] <= 45:
            L[-1][1] = i
        else:
            L.append([i, i])
    return [(p * adim, (q + 1) * adim) for p, q in L if q - p >= 12]


def konusma_kat(x, k, hedef=-19.0, pay=15.0, en_cok=0.42, en_az=0.1):
    """Konuşmayı ekler: cümleler aynı yüksekliğe gelir, konuşurken tribün söz bandında `pay` dB altta kalır."""
    n = len(x)
    k = np.pad(k, ((0, max(0, n - len(k))), (0, 0)))[:n]
    C = cumleler(k)
    if not C:
        return x
    kb, xb = soz_bandi(k), soz_bandi(x)
    rms = lambda v, p, q: float(np.sqrt((v[p:q] ** 2).mean())) + 1e-9
    kg = [10 ** (hedef / 20) / rms(k, p, q) for p, q in C]
    ort = float(np.median(kg))
    kg = [min(ort * 2.2, max(ort / 2.2, g)) for g in kg]                       # tek cümle ötekilerden 7 dB'den çok oynatılmaz
    t = np.arange(n) / SR
    s = np.interp(t, [u / SR for c in C for u in c], [g for g in kg for _ in (0, 1)])
    a = np.ones(n)
    for g, (p, q) in zip(kg, C):
        kis = min(en_cok, max(en_az, g * rms(kb, p, q) / rms(xb, p, q) / 10 ** (pay / 20)))
        a = np.minimum(a, np.interp(t, [p / SR - 0.3, p / SR, q / SR, q / SR + 0.55], [1, kis, kis, 1]))
    return x * a[:, None] + k * s[:, None]


def yaz(yol, x):
    q = np.int16(np.clip(sinirla(x), -1, 1) * 32767)
    with wave.open(str(yol), "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(q.tobytes())


def main():
    ap = argparse.ArgumentParser(description="3D filmin sesini hesapla üretir")
    ap.add_argument("sahne", help="sahne.json (sahne3d.py) ya da tekrar3d_sahne.json (tekrar3d.py)")
    ap.add_argument("-o", "--cikti", required=True, help="WAV dosyası")
    ap.add_argument("--konusma", help="konuşma kaydı (WAV); tribün onun altında kısılır")
    ap.add_argument("--tohum", type=int, default=11)
    args = ap.parse_args()
    S = json.loads(Path(args.sahne).read_text(encoding="utf-8"))
    S = S.get("sahne", S)
    if "cekimler" not in S:
        sys.exit("HATA: bu dosyada çekim listesi yok (eski 3D motorunun sahnesi olabilir).")
    x, olay, sure = uret(S, args.tohum)
    if args.konusma:
        x = konusma_kat(x, wav_oku(args.konusma))
    if args.konusma or S.get("foto"):                                       # tek başına izlenen film; gol tekrarlarında ev sahibi ve deplasman farkı korunur
        x *= 10 ** (min(8.0, max(-8.0, -16.0 - duzey(x))) / 20)
    yaz(args.cikti, x)
    print(f"Ses: {args.cikti} ({sure:g} sn)")
    for an, tur, ad, hiz in olay:
        print(f"  {an:6.2f} sn  {tur:8s} {ad}")


if __name__ == "__main__":
    main()
