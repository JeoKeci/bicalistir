"""Enlem/boylam ile Transversal Merkator koordinatları arasında dönüşüm.

Desteklenen sistemler:
  - WGS84 UTM dilimleri (WebODM'in çıktıları bu sistemde): "UTM36N", "EPSG:32636"
  - Türkiye'nin 3 derecelik TM dilimleri, TUREF/ITRF96 (haritacıların kullandığı): "TM33", "EPSG:5255"

Hesap Krüger serisiyle yapılır (C. F. F. Karney, "Transverse Mercator with an accuracy of a few
nanometers", Journal of Geodesy 85 (2011), 6. derece katsayılar). Dilim içinde hata milimetrenin çok altında.

Datum dönüşümü YAPILMAZ: TUREF (ITRF96) ile WGS84 aynı kabul edilir. WebODM de (pyproj ile) böyle yapıyor:
TM33 koordinatlı YKN'lerle kurulan bir modelin UTM 36N koordinatları, bu modülle geri TM33'e çevrilince
YKN'lerin kendi değerleri çıkar.

Kullanım:
    from koordinat import sistem, donustur
    utm, tm = sistem("UTM36N"), sistem("TM33")
    y, x = donustur(utm, tm, doğu, kuzey)       # UTM 36N -> TM33 (Sağa Y, Yukarı X)
    enlem, boylam = tm.geri(y, x)
"""
import math
import re

WGS84 = (6378137.0, 1 / 298.257223563)
GRS80 = (6378137.0, 1 / 298.257222101)   # TUREF / ITRF96

# Karney (2011), denklem 35 (alfa: ileri) ve 36 (beta: geri). Her satır n^1..n^6 katsayıları.
_ALFA = [
    (1 / 2, -2 / 3, 5 / 16, 41 / 180, -127 / 288, 7891 / 37800),
    (0, 13 / 48, -3 / 5, 557 / 1440, 281 / 630, -1983433 / 1935360),
    (0, 0, 61 / 240, -103 / 140, 15061 / 26880, 167603 / 181440),
    (0, 0, 0, 49561 / 161280, -179 / 168, 6601661 / 7257600),
    (0, 0, 0, 0, 34729 / 80640, -3418889 / 1995840),
    (0, 0, 0, 0, 0, 212378941 / 319334400),
]
_BETA = [
    (1 / 2, -2 / 3, 37 / 96, -1 / 360, -81 / 512, 96199 / 604800),
    (0, 1 / 48, 1 / 15, -437 / 1440, 46 / 105, -1118711 / 3870720),
    (0, 0, 17 / 480, -37 / 840, -209 / 4480, 5569 / 90720),
    (0, 0, 0, 4397 / 161280, -11 / 504, -830251 / 7257600),
    (0, 0, 0, 0, 4583 / 161280, -108847 / 3991680),
    (0, 0, 0, 0, 0, 20648693 / 638668800),
]
TM_DILIMLERI = (27, 30, 33, 36, 39, 42, 45)   # Türkiye'nin 3 derecelik TM orta meridyenleri


class TM:
    """Bir Transversal Merkator sistemi. ileri(enlem, boylam) -> (doğu, kuzey); geri(doğu, kuzey) -> (enlem, boylam).
    Türk haritacılığında doğu = Sağa (Y), kuzey = Yukarı (X)."""

    def __init__(self, ad, epsg, orta_meridyen, k0, sabit_dogu=500000.0, sabit_kuzey=0.0, elipsoit=WGS84,
                 baslangic_enlemi=0.0):
        self.ad, self.epsg, self.lon0, self.k0 = ad, epsg, orta_meridyen, k0
        self.fe, self.fn = sabit_dogu, sabit_kuzey
        a, f = elipsoit
        n = f / (2 - f)
        self.e = math.sqrt(f * (2 - f))
        self.A = a / (1 + n) * (1 + n ** 2 / 4 + n ** 4 / 64 + n ** 6 / 256)
        ns = [n ** i for i in range(1, 7)]
        self.alfa = [sum(c * p for c, p in zip(satir, ns)) for satir in _ALFA]
        self.beta = [sum(c * p for c, p in zip(satir, ns)) for satir in _BETA]
        self.xi0 = self._xi_eta(baslangic_enlemi, 0.0)[0]

    def __repr__(self):
        return f"TM({self.ad})"

    def _taup(self, tau):
        sig = math.sinh(self.e * math.atanh(self.e * tau / math.hypot(1, tau)))
        return tau * math.hypot(1, sig) - sig * math.hypot(1, tau)

    def _tau(self, taup):
        # Karney (2011) denklem 19-21: Newton yinelemesi
        e2m = 1 - self.e ** 2
        tau = taup / e2m
        for _ in range(10):
            tp = self._taup(tau)
            d = (taup - tp) / math.hypot(1, tp) * (1 + e2m * tau * tau) / (e2m * math.hypot(1, tau))
            tau += d
            if abs(d) <= 1e-15 * max(1.0, abs(tau)):
                break
        return tau

    def _xi_eta(self, enlem, dboylam):
        phi, lam = math.radians(enlem), math.radians(dboylam)
        taup = self._taup(math.tan(phi))
        xip = math.atan2(taup, math.cos(lam))
        etap = math.asinh(math.sin(lam) / math.hypot(taup, math.cos(lam)))
        xi, eta = xip, etap
        for j, a in enumerate(self.alfa, 1):
            xi += a * math.sin(2 * j * xip) * math.cosh(2 * j * etap)
            eta += a * math.cos(2 * j * xip) * math.sinh(2 * j * etap)
        return xi, eta

    def ileri(self, enlem, boylam):
        xi, eta = self._xi_eta(enlem, boylam - self.lon0)
        return self.fe + self.k0 * self.A * eta, self.fn + self.k0 * self.A * (xi - self.xi0)

    def geri(self, dogu, kuzey):
        xi = (kuzey - self.fn) / (self.k0 * self.A) + self.xi0
        eta = (dogu - self.fe) / (self.k0 * self.A)
        xip, etap = xi, eta
        for j, b in enumerate(self.beta, 1):
            xip -= b * math.sin(2 * j * xi) * math.cosh(2 * j * eta)
            etap -= b * math.cos(2 * j * xi) * math.sinh(2 * j * eta)
        taup = math.sin(xip) / math.hypot(math.sinh(etap), math.cos(xip))
        lam = math.atan2(math.sinh(etap), math.cos(xip))
        return math.degrees(math.atan(self._tau(taup))), self.lon0 + math.degrees(lam)


def utm(dilim, kuzey=True):
    if not 1 <= dilim <= 60:
        raise ValueError(f"UTM dilimi 1-60 arası olmalı: {dilim}")
    return TM(f"WGS84 UTM {dilim}{'N' if kuzey else 'S'}", (32600 if kuzey else 32700) + dilim,
              6 * dilim - 183, 0.9996, 500000.0, 0.0 if kuzey else 10000000.0, WGS84)


def tm3(orta_meridyen):
    if orta_meridyen not in TM_DILIMLERI:
        raise ValueError(f"Türkiye TM dilimleri {TM_DILIMLERI}; verilen: {orta_meridyen}")
    return TM(f"TUREF TM{orta_meridyen}", 5253 + (orta_meridyen - 27) // 3, orta_meridyen, 1.0, 500000.0, 0.0, GRS80)


def sistem(metin):
    """'TM33', 'UTM36N', 'UTM 36S', 'EPSG:5255', 'EPSG:32636', 'WGS84 UTM 36N' gibi yazımlardan sistem kurar."""
    s = str(metin).strip().upper().replace(" ", "")
    m = re.fullmatch(r"(?:TUREF)?(?:/)?TM(\d{2})", s)
    if m:
        return tm3(int(m.group(1)))
    m = re.fullmatch(r"(?:WGS84)?(?:/)?UTM(?:ZONE)?(\d{1,2})([NS]?)", s)
    if m:
        return utm(int(m.group(1)), m.group(2) != "S")
    m = re.fullmatch(r"EPSG:(\d+)", s)
    if m:
        kod = int(m.group(1))
        if 5253 <= kod <= 5259:
            return tm3(27 + 3 * (kod - 5253))
        if 32601 <= kod <= 32660:
            return utm(kod - 32600, True)
        if 32701 <= kod <= 32760:
            return utm(kod - 32700, False)
    raise ValueError(f"Tanınmayan koordinat sistemi: {metin!r}. Örnek: TM33, UTM36N, EPSG:5255, EPSG:32636")


def donustur(kaynak, hedef, dogu, kuzey):
    """Bir sistemden ötekine (enlem/boylam üzerinden). Aynı sistemse olduğu gibi döner."""
    if kaynak.epsg == hedef.epsg:
        return dogu, kuzey
    return hedef.ileri(*kaynak.geri(dogu, kuzey))


def dilim_disi_derece(sistem_, enlem, boylam):
    """Noktanın orta meridyenden kaç derece uzakta olduğu (TM dilimi 1,5 derece, UTM 3 derece yarı genişlikte)."""
    return abs((boylam - sistem_.lon0 + 180) % 360 - 180)
