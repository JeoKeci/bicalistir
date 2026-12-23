"""Maç karesinden 3D film: kare.json (kare3d.py çıktısı) + isteğe bağlı plan.json → HyperFrames projesi.

Kullanım:
  python sahne3d.py kare_cikti/kare.json -o film
  python sahne3d.py kare_cikti/kare.json -o film --plan plan.json --cekim "foto tara acil yorunge:kaleci goz:kaleci top tepe don"
  python sahne3d.py kare_cikti/kare.json -o film --dikey
  python sahne3d.py kare_cikti/kare.json -o film --konusma transkript.json      # kamera sözle yönetilir (soz_kamera.py)

Ne yapar: fotoğraftaki oyuncular ölçülen yerlerine dizilir, 3D kamera fotoğrafın çekildiği noktadan aynı
kadrajla bakar, sonra oradan kopar. Fotoğraf anından öncesi ve sonrası temsilidir; ekranda öyle yazar.
Kontrol karesi ve render render_al.py ile alınır (derleme klasörü yapısı aynıdır).
"""

import argparse
import html
import json
import math
import re
import shutil
import sys
from pathlib import Path

from kaynak_bzzoiro import ayar  # noqa: E402  (yalnız ayarlar.json okur; anahtar gerekmez)

sys.stdout.reconfigure(encoding="utf-8")

SKILL_DIR = Path(__file__).resolve().parent.parent
TPL_DIR = SKILL_DIR / "templates"
MOTOR = TPL_DIR / "stadyum3d"
JS = ["film.js", "kurgu.js", "sahne.js", "oyuncu.js", "hareket.js", "yonetmen.js", "stadyum.js", "isleme.js", "isaret.js", "ofsayt.js", "pozbul.js"]
VURGU = "#FFD542"
HARF_SETI = ("ABCÇDEFGĞHIİJKLMNOÖPQRSŞTUÜVWXYZabcçdefgğhıijklmnoöpqrsştuüvwxyz0123456789"
             " .,:;·'’\"!?()%+-±–—/≈°@&#ÀÁÂÃÄÅÆÈÉÊËÌÍÎÏÑÒÓÔÕØÙÚÛÝàáâãäåæèéêëìíîïñòóôõøùúûýÿĆćČčĐđŁłŃńŠšŹźŻżŽžșțŘřĚěŮůÐðÞþ")
HIZ = {"yuru": 1.3, "hafif": 2.9, "kos": 4.8, "depar": 7.4}
DURUSLAR = {"dur", "bekle", "hazir", "egik", "kaleci", "baraj", "eller_basta", "el_kaldir", "isaret", "kollar_acik"}
EYLEMLER = {"sut", "pas", "kafa", "ucus", "kayma"}
ES_DURUS = {"ayakta": "dur", "duruyor": "dur", "yuruyor": "yuru", "yürüyor": "yuru", "kosu": "kos", "koşu": "kos", "koş": "kos", "kosuyor": "kos", "koşuyor": "kos", "şut": "sut",
            "uçuş": "ucus", "hazır": "hazir", "işaret": "isaret", "eğik": "egik", "yürü": "yuru"}
KALE_X, YC = 52.5, 9.81
SPOT = (41.5, 0.11, 0.0)
ELLE_PX, OTO_PX = 2.5, 6.5          # ofsayt payı: elle bakılan ve otomatik bulunan ayak noktasının piksel hatası (1280 piksel genişlikte)


# ------------------------------------------------------------------ küçük yardımcılar
def lerp(a, b, f):
    return a + (b - a) * f


def sik(x, a, b):
    return max(a, min(b, x))


def birim(v):
    n = math.sqrt(sum(x * x for x in v)) or 1.0
    return [x / n for x in v]


def capraz(a, b):
    return [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]]


def hex_rgb(h):
    h = h.lstrip("#")
    return [int(h[i:i + 2], 16) for i in (0, 2, 4)]


def parlaklik(h):
    r, g, b = hex_rgb(h)
    return (0.2126 * r + 0.7152 * g + 0.0722 * b) / 255


def script_json(v):
    return json.dumps(v, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/").replace("<!--", "<\\!--")


class Kamera:
    """Fotoğrafın kamerası: piksel ↔ dünya."""

    def __init__(self, kare):
        k, s = kare["kamera"], kare["kaynak"]
        self.gen, self.yuk = s["gen"], s["yuk"]
        self.p = k["konum"]
        self.f = birim(k["ileri"])
        self.r = birim(capraz(self.f, k["yukari"]))
        self.u = capraz(self.r, self.f)
        self.odak = self.yuk / 2 / math.tan(math.radians(k["fov"]) / 2)
        self.k1 = k.get("k1", 0.0) or 0.0

    def isin(self, px, py):
        a, b = (px - self.gen / 2) / self.odak, -(py - self.yuk / 2) / self.odak
        ad, bd = a, b
        for _ in range(8):
            q = 1 + self.k1 * (a * a + b * b)
            a, b = ad / q, bd / q
        return [self.f[i] + a * self.r[i] + b * self.u[i] for i in range(3)]

    def duz(self, px, py):
        """Mercek bükülmesi giderilmiş piksel (3D kamera iğne deliği gibidir)."""
        if abs(self.k1) < 1e-5:
            return [px, py]
        a, b = (px - self.gen / 2) / self.odak, (py - self.yuk / 2) / self.odak
        ad, bd = a, b
        for _ in range(8):
            q = 1 + self.k1 * (a * a + b * b)
            a, b = ad / q, bd / q
        return [round(self.gen / 2 + self.odak * a, 2), round(self.yuk / 2 + self.odak * b, 2)]

    def duzlem(self, px, py, eksen, deger):
        """Piksel ışınının x=deger / y=deger / z=deger düzlemini kestiği nokta."""
        d, i = self.isin(px, py), "xyz".index(eksen)
        if abs(d[i]) < 1e-9:
            return None
        t = (deger - self.p[i]) / d[i]
        return [self.p[j] + t * d[j] for j in range(3)] if t > 0 else None

    def piksel(self, q):
        d = [q[i] - self.p[i] for i in range(3)]
        z = sum(d[i] * self.f[i] for i in range(3))
        if z <= 0.05:
            return None
        a, b = sum(d[i] * self.r[i] for i in range(3)) / z, sum(d[i] * self.u[i] for i in range(3)) / z
        q = 1 + self.k1 * (a * a + b * b)
        return [self.gen / 2 + self.odak * a * q, self.yuk / 2 - self.odak * b * q, z]


# ------------------------------------------------------------------ oyuncular
def durus_coz(s):
    """'kos:0.35' → ('kos', 0.35). Bilinmeyen duruş hata verir; ajan yazım yanlışını hemen görsün."""
    if not s:
        return "dur", None
    ad, _, ek = str(s).partition(":")
    ad = ad.strip().lower()
    ad = ES_DURUS.get(ad, ad)
    if ad not in DURUSLAR | EYLEMLER | set(HIZ):
        sys.exit(f"HATA: bilinmeyen duruş '{ad}'. Olabilecekler: {', '.join(sorted(DURUSLAR | EYLEMLER | set(HIZ)))}")
    return ad, (float(ek) if ek else None)


def takim_renkleri(kare, plan):
    varsayilan = {"a": ("#C8102E", "#FFFFFF"), "b": ("#F4F4F4", "#1D2A4D"), "ka": ("#E8C51D", "#222222"),
                  "kb": ("#23B26B", "#0B3D24"), "h": ("#14171A", "#D9FF3B")}
    out = {}
    for t, (r1, r2) in varsayilan.items():
        k = dict((kare.get("takimlar") or {}).get(t) or {})
        k.update((plan.get("takimlar") or {}).get(t) or {})
        renk = k.get("forma") or k.get("renk") or r1
        renk2 = k.get("renk2")
        if not renk2:
            if parlaklik(renk) < 0.55:
                renk2 = "#FFFFFF"
            elif k.get("sort") and parlaklik(k["sort"]) < 0.4:
                renk2 = k["sort"]
            else:
                renk2 = "#1B2230" if k.get("forma") else r2
        out[t] = {"renk": renk, "renk2": renk2, "sort": k.get("sort") or renk, "corap": k.get("corap") or renk}
        for a in ("desen", "sort2", "corap2", "yazi", "yaka", "kol", "kolAgzi", "eldiven", "krampon", "omuz", "kisaKol"):
            if a in k:
                out[t][a] = k[a]
    return out


def eklemden_yon(kam, o, top=None):
    """Eklemleri okunan kişinin baktığı yön (kare.json açısı): omuzların, kalçaların ve ayak uçlarının fotoğraftaki dizilişine en iyi uyan açı.
    Omuz genişliği iki açıya birden uyar (öne ve geriye dönük aynası); ayak uçları, onlar da yetmezse topun yönü seçer."""
    e, x, z, L = o["eklem"], float(o["x"]), float(o["z"]), []
    for a, y, w in (("omuz", 1.42, 0.36), ("kalca", 0.93, 0.2)):
        if e.get(a + "R") and e.get(a + "L"):
            L.append((e[a + "R"], e[a + "L"], y, w, 0.0))                  # soldan sağa omuz genişliği
    for s in "RL":
        if e.get("burun" + s) and e.get("ayak" + s):
            L.append((e["burun" + s], e["ayak" + s], 0.06, 0.0, 0.17))     # bilekten ayak ucuna
    en, t = None, math.degrees(math.atan2(top["z"] - z, top["x"] - x)) if top else None
    for d in range(-180, 180, 5) if L else ():
        c, s, h = math.cos(math.radians(d)), math.sin(math.radians(d)), 1.5 * (1 - math.cos(math.radians(d - t))) if t is not None else 0.0
        for a, b, y, sag, on in L:
            p, q = kam.piksel([x, y, z]), kam.piksel([x + on * c - sag * s, y, z + on * s + sag * c])
            if p is None or q is None:
                return None
            m = 0.06 * kam.odak / p[2]                                  # 6 cm'lik okuma hatası, piksel
            h += ((q[0] - p[0] - a[0] + b[0]) ** 2 + (0.3 * (q[1] - p[1] - a[1] + b[1]) ** 2 if on else 0)) / m ** 2
        if en is None or h < en[0]:
            en = (h, d)
    return en and en[1]


def oyuncu_yap(o, g0, g1, kalkis, top=None):
    """kare.json oyuncusu → sahne oyuncusu. Fotoğraf anı g=0'dır; o anda yer, yön ve duruş fotoğraftaki gibidir."""
    tur, ek = durus_coz(o.get("durus"))
    x, z = float(o["x"]), float(o["z"])
    kaleci = o["takim"] in ("ka", "kb")
    s = {"id": str(o["id"]), "takim": o["takim"] if o["takim"] in ("a", "b", "ka", "kb", "h") else "a", "yol": [[0, x, z]]}
    if kaleci:
        s["kaleci"] = True
    for a in ("no", "ad", "gorunum", "yakin", "kadin"):
        if o.get(a) is not None:
            s[a] = o[a]
    yon = o.get("yon")
    if yon is not None:
        s["yon"] = round(90 - float(yon), 2)
    if tur in HIZ:
        v = float(o.get("hiz") or HIZ[tur])
        if yon is not None:
            d = math.radians(float(yon))
        else:                                                           # yön yazılmamış: topa doğru
            d = math.atan2(top["z"] - z, top["x"] - x) if top and math.dist((top["x"], top["z"]), (x, z)) > 1.5 else 0.0
        dx, dz = math.cos(d), math.sin(d)
        ivme = 5.2

        def ilerleme(g):
            if kalkis is None:                                          # açık oyun: fotoğraf anında zaten koşuyor
                return v * g
            q = g - (kalkis - 0.12)                                     # penaltı: vuruşla birlikte yerinden kalkar
            if q <= 0:
                return 0.0
            return 0.5 * ivme * q * q if q < v / ivme else v * q - v * v / (2 * ivme)
        adim, i0 = 0.2, ilerleme(0)
        s["yol"] = []
        for i in range(int(round((g1 - g0) / adim)) + 1):
            g = g0 + i * adim
            m = ilerleme(g) - i0
            s["yol"].append([round(g, 3), round(x + dx * m, 3), round(z + dz * m, 3)])
        faz = ek if ek is not None else 0.35
        s.update(yumusak=3, kilit=[0], sabitPoz={"dongu": tur, "faz": faz, "g": 0, "sure": 0.03, "gecis": 0.28}, kare={"g": 0, "faz": faz})
    elif tur in EYLEMLER:
        s["_eylem"] = (tur, ek or 0.0)
        s["durus"] = "kaleci" if kaleci else "hazir"
    else:
        s["durus"] = tur
    if o.get("eklem"):                                                  # fotoğrafta okunan eklem noktaları: duruş bunlardan çözülür (pozbul.js)
        s["eklem"] = o["eklem"]
        if o.get("yerde") is not None:
            s["yerde"] = o["yerde"]
    elif o.get("poz"):                                                  # ajanın fotoğraftan okuduğu eklem açıları (hareket.js kanalları)
        s["sabitPoz"] = {"poz": o["poz"], "taban": o.get("taban") or (tur if tur in DURUSLAR else "dur"), "g": 0, "sure": 0.04, "gecis": 0.22}
    return s


# ------------------------------------------------------------------ olay: şut / penaltı
def vurustan_once(kare, plan):
    """Top hâlâ vuruş yerinde ve vuran oyuncu uzağındaysa fotoğraf vuruştan öncedir."""
    ol, top = plan.get("olay") or {}, kare.get("top") or {}
    if ol.get("tur") not in ("penalti", "sut") or ol.get("vuran") is None:
        return False
    p0 = ol.get("vurusYeri") or SPOT
    v = next((o for o in kare["oyuncular"] if str(o["id"]) == str(ol["vuran"])), None)
    topta = ol.get("topYerde") or top.get("x") is None or math.dist((top["x"], top["z"]), (p0[0], p0[2])) < 0.6 and not top.get("havada")
    return bool(v and topta and math.dist((v["x"], v["z"]), (p0[0], p0[2])) > 1.6)


def top_ucusu(p0, q, hiz):
    """p0'dan çıkıp q'dan geçen balistik uçuş: süre ve başlangıç hızları."""
    tau = max(0.05, math.dist(q, p0) / hiz)
    return tau, (q[0] - p0[0]) / tau, (q[1] - p0[1] + YC / 2 * tau * tau) / tau, (q[2] - p0[2]) / tau


def olay_kur(kare, plan, S, kam):
    """Topun fotoğraftaki yerinden uçuşu, vuran oyuncunun ve kalecinin hareketini kurar."""
    ol = plan.get("olay") or {}
    tur = ol.get("tur")
    top = kare.get("top") or {}
    kisi = {o["id"]: o for o in S["oyuncular"]}
    if tur not in ("penalti", "sut"):
        yer = [top["x"], top.get("y", 0.11), top["z"]] if top.get("x") is not None else None
        if yer is None:
            yakin = min(S["oyuncular"], key=lambda o: abs(o["yol"][0][1] - 30) + abs(o["yol"][0][2]), default=None)
            yer = [yakin["yol"][0][1] + 0.6, 0.11, yakin["yol"][0][2]] if yakin else [0, 0.11, 0]
            S["_uyari"].append("top bulunamadı; en yakın oyuncunun önüne kondu")
        S["top"] = [{"tur": "dur", "g0": S["g0"], "g1": S["g1"], "p0": yer}]
        return
    p0 = [float(v) for v in (ol.get("vurusYeri") or SPOT)]
    hiz = float(ol.get("topHizi", 20.5))
    v = kisi.get(str(ol.get("vuran")))
    once = vurustan_once(kare, plan)                                    # fotoğraf vuruştan önce: koşu ve vuruş temsili
    kal = kisi.get(str(ol.get("kaleci"))) if ol.get("kaleci") is not None else None
    el_x = (min(kal["yol"][0][1], KALE_X - 0.3) if kal else KALE_X) - 0.1
    if once:                                                            # top hâlâ vuruş yerinde
        q = p0
    elif top.get("px") and not ol.get("topYerde"):                      # havadaki topun derinliği: uçuş kalecinin eline gitsin
        el = ol.get("elPx")
        hedef_el = kam.duzlem(el[0], el[1], "x", el_x) if el else None
        adaylar = [float(ol["topX"])] if ol.get("topX") is not None else [p0[0] + 0.25 * i for i in range(4, int((KALE_X - p0[0]) * 4) + 1)]
        en = None
        for x in adaylar:
            q = kam.duzlem(top["px"][0], top["px"][1], "x", x)
            if not q or q[1] < 0.05:
                continue
            tau, vx, vy, vz = top_ucusu(p0, q, hiz)
            t2 = (el_x - p0[0]) / vx
            y2, z2 = p0[1] + vy * t2 - YC / 2 * t2 * t2, p0[2] + vz * t2
            ceza = math.dist((y2, z2), hedef_el[1:]) if hedef_el else abs(vy - 3.5) * 0.2
            if en is None or ceza < en[0]:
                en = (ceza, q)
        if en is None:
            sys.exit("HATA: topun ışını kale ile vuruş noktası arasında bir yere düşmüyor; plan.json olay.topX verin.")
        q = en[1]
    elif top.get("x") is not None:
        q = [top["x"], top.get("y", 0.11), top["z"]]
    else:
        q = p0
    if math.dist(q, p0) > 0.5:                                          # fotoğrafta top yola çıkmış
        tau, vx, vy, vz = top_ucusu(p0, q, hiz)
        gv = -tau
    else:                                                               # vuruş henüz olmamış ya da o an oluyor
        gv = float(ol.get("vurusG", 1.3 if once else 0.0))
        _, vx, vy, vz = top_ucusu(p0, ol.get("hedef") or [KALE_X, 1.2, 2.4], hiz)

    def yer(t):
        return [p0[0] + vx * t, max(0.11, p0[1] + vy * t - YC / 2 * t * t), p0[2] + vz * t]
    tk, tg = (el_x - p0[0]) / vx, (KALE_X - p0[0]) / vx
    temas, gol = yer(tk), yer(tg)
    S["_olay"] = {"vurusG": round(gv, 3), "temasG": round(gv + tk, 3), "temas": [round(v, 3) for v in temas],
                  "top0": [round(v, 3) for v in q], "hiz": round(math.hypot(vx, vz), 1)}
    if once and not ol.get("sonuc"):                                    # sonuç bilinmiyor: film ayağın topa değdiği anda durur
        S["_olay"]["temasG"] = round(gv + 0.1, 3)
    S["_olay"]["once"] = once
    kurtaris = ol.get("sonuc", "kurtaris") == "kurtaris" and kal is not None
    S["top"] = [{"tur": "dur", "g0": S["g0"], "g1": gv, "p0": p0}]
    if kurtaris:
        S["top"] += [{"tur": "ucus", "g0": gv, "g1": gv + tk, "p1": temas},
                     {"tur": "fizik", "g0": gv + tk, "g1": S["g1"], "v0": ol.get("sekme") or [-2.5, 2.2, math.copysign(5.0, temas[2] or 1)]}]
    else:
        S["top"] += [{"tur": "ucus", "g0": gv, "g1": gv + tg, "p1": gol},
                     {"tur": "fizik", "g0": gv + tg, "g1": S["g1"], "v0": [vx * 0.8, vy - YC * tg, vz * 0.8]}]
        if abs(gol[2]) < 3.66 and gol[1] < 2.44:
            S["gol"] = {"g": gv + tg + 0.1, "y": gol[1], "z": gol[2], "guc": 0.8}
            S["olaylar"] = [{"g": gv + tg + 0.15, "takim": kisi.get(str(ol.get("vuran")), {}).get("takim", "a")}]
    if v:
        x, z = v["yol"][0][1], v["yol"][0][2]
        sol = str(ol.get("ayak") or ("sol" if once and z - p0[2] > 0.4 else "sag")).lower().startswith("sol")
        yan = 1 if sol else -1                                          # solak topa +z tarafından gelir
        yon = 90 + (18 if sol else -18)
        bas = [p0[0] - (3.4 if tur == "penalti" else 2.6), p0[2] + yan * 2.3]
        for a in ("yon", "_eylem", "durus", "kare", "kilit") + (() if "poz" in (v.get("sabitPoz") or {}) else ("sabitPoz",)):
            v.pop(a, None)
        v["eylem"] = [{"tur": "sut", "g": round(gv, 4), "hedef": p0, "yon": yon}]
        if sol:
            v["eylem"][0]["ters"] = True
        v["yol"] = [[S["g0"], *bas], [round(gv - 1.05, 3), *bas], [round(gv, 3), p0[0] - 0.3, p0[2] + yan * 0.3]]
        if once:                                                        # koşu, fotoğrafta durduğu yerden başlar
            sr = min(gv - 0.05, 0.35 + math.dist((x, z), (p0[0], p0[2])) / 4.2)
            v["yol"] = [[S["g0"], x, z], [round(gv - sr, 3), x, z], [round(gv, 3), p0[0] - 0.3, p0[2] + yan * 0.3], [S["g1"], p0[0] + 1.2, p0[2]]]
        elif gv < -0.15:
            v["yol"] += [[0, x, z], [S["g1"], x + 0.9, z + 0.2]]
            v["kilit"] = [0]
        else:
            v["yol"] += [[S["g1"], p0[0] + 1.2, p0[2]]]
    if kal:
        x = kal["yol"][0][1]
        for a in ("_eylem", "sabitPoz", "kare", "kilit"):
            kal.pop(a, None)
        kal["yol"] = [[S["g0"], min(KALE_X - 0.25, max(x, KALE_X - 1.2)), float(ol.get("kaleciZ", 0.0))]]
        kal["yon"] = -90
        kal["durus"] = [[S["g0"], "dur"], [round(gv - 0.85, 3), "kaleci", 0.45]] if once else "kaleci"
        if (tur == "penalti" or kurtaris) and not (once and not ol.get("sonuc")):
            hedef = temas if kurtaris else [temas[0], temas[1] * 0.9, temas[2] - math.copysign(0.5, temas[2] or 1)]
            kal["eylem"] = [{"tur": "ucus", "g": round(gv + tk + (0.0 if kurtaris else 0.05), 4), "hedef": hedef}]
            if kal.get("eklem"):                                        # fotoğraftaki duruş, el topa değmeden bitsin
                kal["eklemGecis"] = [0.25, round(sik(gv + tk - 0.05, 0.06, 0.3), 3)]


# ------------------------------------------------------------------ çekimler
def buyuk(s):
    return s.replace("i", "İ").replace("ı", "I").upper()


def tamlayan(ad):
    """'Kaleci' → 'Kalecinin', '10 numara' → '10 numaranın', 'Putellas' → 'Putellas'ın'."""
    unlu = [c for c in ad.replace("I", "ı").replace("İ", "i").lower() if c in "aeıioöuü"]
    ek = {"a": "ın", "ı": "ın", "e": "in", "i": "in", "o": "un", "u": "un", "ö": "ün", "ü": "ün"}[unlu[-1] if unlu else "i"]
    ozel = not re.search(r"(kaleci|numara|hakem)$", ad.lower())
    return ad + ("'" if ozel else "") + ("n" if ad[-1].lower() in "aeıioöuü" else "") + ek


def kisi_adi(o):
    if o.get("ad"):
        return o["ad"]
    if o.get("kaleci"):
        return "Kaleci"
    if o["takim"] == "h":
        return "Hakem"
    return f"{o['no']} numara" if o.get("no") else None


def cekim_coz(metin):
    """'goz:kaleci@-1>0.1=3.2' → {'ad':'goz','kim':'kaleci','g':[-1,0.1],'sure':3.2}"""
    out = []
    for p in metin.replace(",", " ").split():
        m = re.fullmatch(r"([a-z]+)(?::([^@=]+))?(?:@(-?[\d.]+)(?:>(-?[\d.]+))?)?(?:=([\d.]+))?", p)
        if not m:
            sys.exit(f"HATA: çekim anlaşılmadı: '{p}'. Örnek: goz:kaleci@-1>0.1=3")
        ad, kim, ga, gb, sure = m.groups()
        q = {"ad": ad}
        if kim:
            q["kim"] = kim
        if ga is not None:
            q["g"] = float(ga) if gb is None else [float(ga), float(gb)]
        if sure:
            q["sure"] = float(sure)
        out.append(q)
    return out


class Kurgu:
    """Kısa çekim listesi → yönetmenin çekimleri, yazı katmanları, fotoğraf zamanları."""

    def __init__(self, S, kare, plan, oran):
        self.S, self.kare, self.plan, self.oran = S, kare, plan, oran
        self.C, self.K, self.F, self.t = [], [], {"foto": [], "cerceve": [], "flas": [], "karart": []}, 0.0
        self.I, self.serli = [], False
        kay = kare["kaynak"]
        self.s0 = max(1.0, (kay["gen"] / kay["yuk"]) / oran) * (S.get("foto") or {}).get("kirp", 1)            # fotoğraf kadraja sığsın
        self.olay, ol = S.get("_olay"), plan.get("olay") or {}
        self.kisi = {o["id"]: o for o in S["oyuncular"]}
        self.es = {k: str(ol[k]) for k in ("kaleci", "vuran") if ol.get(k) is not None}
        tp = S["top"][0].get("p0") or S["top"][0].get("p1") or [40, 0, 0]
        yer = {o["id"]: math.dist(self.anda(o), (tp[0], tp[2])) for o in S["oyuncular"] if o["takim"] != "h"}
        yakin = sorted((o for o in S["oyuncular"] if o["id"] in yer), key=lambda o: yer[o["id"]])
        self.odak = self.es.get("kaleci") or (yakin[0]["id"] if yakin else None)
        if "kaleci" not in self.es:                                     # olay yazılmadıysa topa yakın kaleci
            kal = next((o["id"] for o in yakin if o["takim"] in ("ka", "kb")), None)
            if kal:
                self.es["kaleci"] = kal
        # olaysız karede kimin gözünden bakılsın: kaleci; görünmüyorsa topa 6 metreden yakın durmayan en yakın kişi (topun başındaki yalnız çimi görür)
        k = self.es.get("kaleci")
        self.bakan = k if k and yer.get(k, 99) < 45 else next((o["id"] for o in yakin if yer[o["id"]] > 6), self.odak)

    def katman(self, tur, metin, t0, t1, **ek):
        self.K.append({"id": f"k{len(self.K) + 1}", "tur": tur, "t0": round(t0, 3), "t1": round(t1, 3), "metin": metin, **ek})

    def isaret(self, tur, t0, t1, **ek):
        self.I.append({"tur": tur, "t0": round(t0, 3), "t1": round(t1, 3), **ek})

    def baslik(self, metin, sure, bas=0.15, son=0.25):
        if self.S.get("altyazi"):                                       # sözle yönetilen filmde çekimin adını altyazı söyler
            return
        self.katman("baslik", metin, self.t + bas, self.t + sure - son)

    def ekle(self, q):
        ad, t, s0, olay = q["ad"], self.t, self.s0, self.olay
        kim = self.es.get(q.get("kim"), q.get("kim"))
        kim = str(kim if kim is not None else self.odak)
        if ad == "goz" and not q.get("kim") and not olay:
            kim = self.bakan
        if q.get("kim") and kim not in self.kisi:
            neden = {"kaleci": " (karede kaleci yok; varsa duzeltme.json'da takımını \"ka\" ya da \"kb\" yap)", "vuran": " (plan.json'a olay.vuran yaz)"}.get(q["kim"], "")
            sys.exit(f"HATA: çekimdeki kişi yok: {q['kim']}{neden}. Kimlikler: {', '.join(self.kisi)}")
        onceki = self.C[-1]["ad"] if self.C else None
        c = {"ad": ad, "g": q.get("g", 0)}
        yap = getattr(self, "c_" + ad, None)
        if yap is None:
            sys.exit(f"HATA: bilinmeyen çekim '{ad}'. Olabilecekler: {' '.join(sorted(a[2:] for a in dir(self) if a.startswith('c_')))}")
        yap(c, q, kim, onceki, t, s0, olay)
        c.update({k: v for k, v in q.items() if k in ("kam", "gecis", "yay", "diyafram", "egri", "enstantane", "altKare", "pozlama")})
        if isinstance(c["g"], list) and ad != "don":
            self.katman("temsili", "TEMSİLİ HAREKET", t + 0.1, t + c["sure"])
        if q.get("gecis") and self.K and onceki:                        # uçarak gelen çekimde yazı kamera yerine varınca çıksın
            for k in self.K:
                if k["tur"] == "baslik" and abs(k["t0"] - t - 0.15) < 0.01:
                    k["t0"] = round(t + min(q["gecis"] * 0.6, c["sure"] * 0.5), 3)
        self.t = round(t + c["sure"], 4)
        self.C.append(c)

    # --- çekim türleri
    def c_foto(self, c, q, kim, onceki, t, s0, olay):
        c.update(sure=q.get("sure", 1.5), kam={"tur": "foto", "olcek": [s0 * 0.965, s0]})
        self.katman("cip", self.plan.get("ilkYazi") or "TEK FOTOĞRAF", t + 0.15, t + c["sure"] - 0.05)

    def c_tara(self, c, q, kim, onceki, t, s0, olay):
        c.update(sure=q.get("sure", 2.7), kam={"tur": "foto", "olcek": [s0, s0 * 1.02]})
        self.F["tara"] = {"t0": round(t + 0.05, 3), "sure": round(c["sure"] * 0.62, 3)}
        n = sum(1 for o in self.S["oyuncular"] if o["takim"] != "h")
        self.katman("cip", f"KAMERA BULUNDU: {round(self.kare['kamera']['konum'][1])} METRE YÜKSEKTE", t + c["sure"] * 0.62, t + c["sure"] + (1.2 if self.serli else -0.1))      # tarama bitince
        if not self.serli:                                              # serilen fotoğrafta bu yazı oyuncular belirince çıkar
            self.katman("cip", f"{n} OYUNCU YERİNE KONDU", t + c["sure"] - 0.05, t + c["sure"] + 1.6)

    def c_acil(self, c, q, kim, onceki, t, s0, olay):
        c.update(sure=q.get("sure", 3.0), kam={"tur": "foto", "olcek": [s0 * 1.02, s0 * (1.85 if self.oran >= 1 else 1.4)]})

    def anda(self, o, g=0.0):
        """Oyuncunun g anındaki yeri (0 = fotoğraf anı)."""
        y = o["yol"]
        for a, b in zip(y, y[1:]):
            if a[0] <= g <= b[0]:
                f = (g - a[0]) / max(1e-9, b[0] - a[0])
                return lerp(a[1], b[1], f), lerp(a[2], b[2], f)
        return tuple(y[0][1:3]) if g < y[0][0] else tuple(y[-1][1:3])

    def c_ser(self, c, q, kim, onceki, t, s0, olay):
        """Fotoğraf yere yatar: her piksel sahadaki yerine gider, kamera tepeye çıkar; fotoğraf silinince altından 3D oyuncular çıkar."""
        P = [self.anda(o) for o in self.S["oyuncular"]]
        mx, mz = (sorted(v)[len(v) // 2] for v in zip(*P))
        P = [p for p in P if math.dist(p, (mx, mz)) < 34] or [(mx, mz)]
        for k in (KALE_X, -KALE_X):
            if abs(k - mx) < 34:
                P += [(k, -4), (k, 4)]
        f = self.S["foto"]["ileri"]
        don = math.atan2(-f[0], -f[2])                                  # ekranın yukarısı fotoğrafın baktığı yön olsun
        dz = round(math.degrees(don) / 90) * 90                         # sonunda çizgiler ekrana paralel olsun
        sn, cs = math.sin(math.radians(dz)), math.cos(math.radians(dz))
        U, R = [-p[0] * sn - p[1] * cs for p in P], [p[0] * cs - p[1] * sn for p in P]
        u, r, fov = (max(U) + min(U)) / 2, (max(R) + min(R)) / 2, 48 if self.oran > 1 else 66
        tn = math.tan(math.radians(fov / 2))
        yuk = max((max(U) - min(U) + 11) / 2 / tn, (max(R) - min(R) + 9) / 2 / tn / self.oran, 24)
        sure, ge = q.get("sure", 5.0), q.get("gecis", 2.6)
        c.update(sure=sure, gecis=ge, yay=0, kam={"tur": "tepe", "merkez": [round(r * cs - u * sn, 2), 0, round(-r * sn - u * cs, 2)], "yuk": [round(yuk * 1.04, 2), round(yuk * 0.88, 2)], "don": [round(math.degrees(don), 2), dz], "fov": fov})
        sil = t + ge + 0.15                                             # fotoğraf bu andan sonra silinir: tepeden bakınca yatmış oyuncular uzun görünür, oyalanma
        self.F["ser"] = {"t0": round(t - 0.9 if onceki in ("foto", "tara", "acil") else t + ge * 0.35, 3), "t1": round(sil + 0.8, 3), "gir": 0.3, "cik": 0.8}
        self.isaret("halka", sil + 0.3, t + sure + 0.4)
        if not self.S.get("altyazi"):
            self.katman("baslik", "FOTOĞRAF SAHAYA SERİLDİ", t + ge * 0.45, sil + 0.45, sinif="ust")
            self.katman("cip", f"{sum(1 for o in self.S['oyuncular'] if o['takim'] != 'h')} OYUNCU YERLİ YERİNDE", sil + 0.55, t + sure + 0.5)

    def c_don(self, c, q, kim, onceki, t, s0, olay):
        c.update(sure=q.get("sure", 3.4), yay=3, kam={"tur": "foto", "olcek": s0})
        u = c["gecis"] = q.get("gecis") or round(min(1.9, c["sure"] * 0.56), 3)
        if onceki == "goz":                                             # önce döner, sonra uzaklaşır: başın ve ağın içinden geçmez
            c["onDon"] = 0.35
        bas = self.C[-1]["g"] if self.C else 0
        bas = bas if not isinstance(bas, list) else bas[-1][1] if isinstance(bas[-1], list) else bas[-1]
        if "g" not in q and bas:                                        # uçarken zaman da fotoğraf anına sarar
            c["g"] = [[0, bas], [round(u / c["sure"], 4), 0], [1, 0]]
        self.F["foto"].append({"t0": round(t + u + 0.05, 3), "t1": 1e6, "gir": 0.55})
        self.S["karsi"] = {"t": round(t + u + 0.03, 2), "olcek": round(s0, 4)}       # kamera yerine vardı, fotoğraf henüz görünmüyor: 3D aynı açıdan
        self.F["cerceve"].append({"t0": round(t + u - 0.2, 3), "t1": 1e6, "gir": 0.3})
        self.katman("baslik", self.plan.get("sonYazi") or "HEPSİ BU TEK KAREDEN", t + u + 0.2, 1e6)
        if self.plan.get("kunye"):
            self.katman("kunye", self.plan["kunye"], t + u + 0.2, 1e6)

    def c_yorunge(self, c, q, kim, onceki, t, s0, olay):
        yan = 1 if (self.kisi[kim]["yol"][0][2] if kim in self.kisi else 0) >= 0 else -1
        aci = [150 * yan, 25 * yan] if olay and olay.get("once") and kim == self.es.get("vuran") else [58 * yan, 215 * yan]       # vuruşu bekleyen oyuncunun arkasından önüne; öbüründe önden arkaya
        c.update(sure=q.get("sure", 6.0), diyafram=[0.012, 0.03], odak=f"oyuncu:{kim}",
                 kam={"tur": "yorunge", "merkez": f"oyuncu:{kim}", "yaricap": [6.2, 4.4], "yuk": [2.6, 1.15], "aci": q.get("aci") or aci, "bakYuk": [0.9, 0.95], "fov": 40})
        if onceki in ("acil", "tara", "foto", "ser"):
            c.update(gecis=2.7, yay=0 if onceki == "ser" else 2.5)
        self.baslik("ZAMAN DURDU", c["sure"], 2.0 if c.get("gecis") else 0.3)

    def c_goz(self, c, q, kim, onceki, t, s0, olay):
        g, once = q.get("g"), bool((olay or {}).get("once"))
        if g is None:                                                   # vuruşa doğru yavaşlar; topun yolunu ağır çekim gösterir, sonunda donmaz
            v, son = (olay["vurusG"], olay["temasG"]) if olay else (0, 0)
            g = 0 if not olay else [[0, 0.0], [0.5, round(v - 0.3, 3)], [1, round(son, 3)]] if once else [[0, round(v - 0.55, 3)], [0.26, round(v, 3)], [0.84, round(son, 3)], [1, round(son + 0.05, 3)]]
        elif isinstance(g, list) and not isinstance(g[0], list):
            g = [[0, g[0]], [0.82, round(lerp(g[0], g[1], 0.96), 3)], [1, g[1]]]
        c["g"] = g
        c.update(sure=q.get("sure", 4.0 if isinstance(g, list) else 3.4), kam={"tur": "goz", "kim": kim, "fov": [50, 38] if not isinstance(g, list) else [42, 28] if once else [36, 60]})
        if self.kisi[kim].get("eylem") and self.kisi[kim].get("kaleci"):  # uçan kaleci: göz başın biraz gerisinde, kolları kadraja girer
            c["kam"]["geri"] = 0.26
        if once and isinstance(g, list) and not self.S.get("altyazi"):
            self.katman("cip", "SONUCU BU FOTOĞRAF SÖYLEMİYOR", t + c["sure"] - 1.5, t + c["sure"] + 0.9)
        ad = kisi_adi(self.kisi[kim])
        self.baslik(buyuk(tamlayan(ad) + " gözünden") if ad else "OYUNCUNUN GÖZÜNDEN", c["sure"])

    def c_omuz(self, c, q, kim, onceki, t, s0, olay):
        c["g"] = q.get("g", [round(olay["vurusG"] - 0.9, 2), round(olay["temasG"], 3)] if olay else 0)
        c.update(sure=q.get("sure", 3.0), diyafram=0.015,
                 kam={"tur": "omuz", "kim": kim, "bak": [KALE_X, 1.1, 0], "uzak": 3.0, "yan": 1.0, "yuk": 1.95, "fov": 44})
        ad = kisi_adi(self.kisi[kim])
        self.baslik(buyuk(tamlayan(ad) + " arkasından") if ad else "OMUZ KAMERASI", c["sure"])

    def c_top(self, c, q, kim, onceki, t, s0, olay):
        c["g"] = q.get("g", [[0, round(olay["vurusG"] - 0.22, 3)], [0.3, round(olay["vurusG"], 3)], [0.94, round(olay["temasG"] - 0.003, 3)], [1, round(olay["temasG"] - 0.003, 3)]] if olay else 0)
        c.update(sure=q.get("sure", 3.0), enstantane=round(1 / 90, 5), kam={"tur": "top", "uzak": [2.4, 1.9], "yuk": [0.3, 0.42], "fov": 58, "kes": 1.0})
        if olay:
            if self.es.get("vuran"):                                    # kamera vuranın içinden geçer: vuruştan sonra çizilmez
                c["kam"]["sil"] = [self.es["vuran"], round(olay["vurusG"] + 0.03, 3)]
            self.isaret("iz", t, t + c["sure"], geri=0.5, g0=olay["vurusG"], kalin=0.032)
        self.baslik("TOPUN ARKASINDAN", c["sure"])

    def c_tepe(self, c, q, kim, onceki, t, s0, olay):
        tp = (olay or {}).get("top0") or self.S["top"][0]["p0"]
        c.update(sure=q.get("sure", 3.2), kam={"tur": "tepe", "merkez": [round(lerp(tp[0], 38, 0.7), 2), 0, round(tp[2] * 0.4, 2)], "yuk": [40, 33], "don": [0, 6], "fov": 48 if self.oran > 1 else 74})
        self.baslik("KUŞBAKIŞI", c["sure"])
        son = t + c["sure"]
        self.isaret("halka", t + 0.1, son)
        # ölçü: topun (penaltıda vuruş noktasının) kaleye uzaklığı ve kaleyi gördüğü açı; ikisi de fotoğraftan
        n = list((self.plan.get("olay") or {}).get("vurusYeri") or SPOT)[::2] if olay else [tp[0], tp[2]]
        u = math.hypot(KALE_X - n[0], n[1])
        if 3 < u < 45:
            aci = abs(math.degrees(math.atan2(3.66 - n[1], KALE_X - n[0]) - math.atan2(-3.66 - n[1], KALE_X - n[0])))
            self.isaret("alan", t + 0.5, son, p=[n, [KALE_X, -3.66], [KALE_X, 3.66]], opak=0.34)
            self.isaret("cizgi", t + 0.5, son, a=n, b=[KALE_X, -3.66])
            self.isaret("cizgi", t + 0.5, son, a=n, b=[KALE_X, 3.66])
            self.katman("nokta", f"{u:.0f} m · {aci:.0f}°", t + 0.9, son, yer3=[round((n[0] * 0.45 + KALE_X * 0.55), 2), 0, round(n[1] * 0.45, 2)])

    def c_ofsayt(self, c, q, kim, onceki, t, s0, olay):
        """Kamera sondan ikinci savunmacının tam hizasına iner. Çizginin yerini, kimin ne kadar ileride olduğunu ve payı ofsayt.js hesaplar."""
        if not self.S.get("ofsayt"):
            sys.exit("HATA: 'ofsayt' çekimi için karede en az iki savunmacı (kaleci görünmüyorsa bir) ve bir hücumcu gerekir; yalnız fotoğraftan kurulan sahnede çalışır.")
        c.update(sure=q.get("sure", 7.0), kam={"tur": "ofsayt", "kes": 8})
        ge = q.get("gecis", 1.9) if onceki else 0
        if ge:
            c.update(gecis=ge)
        bas, son = t + ge * 0.6, t + c["sure"]
        self.isaret("ofsayt", bas, son + 0.3)
        for i in (-1, 0, 1, 2):
            self.katman("nokta", "", bas + 1.5 + 0.25 * max(i, 0), son, ofsayt=i)
        self.katman("karar", "", bas + 2.3, son, html="<b></b><small></small>")
        self.baslik("OFSAYT ÇİZGİSİ", c["sure"], ge * 0.6 + 0.2)

    def c_yayin(self, c, q, kim, onceki, t, s0, olay):
        c["g"] = q.get("g", [round(self.S["g0"] + 0.4, 2), min(self.S["g1"], 1.0)] if olay else 0)
        c.update(sure=q.get("sure", 3.0), kam={"tur": "yayin", "x": 38, "taraf": 1, "fov": 16})
        self.baslik("YAYIN KAMERASI", c["sure"])

    def c_kale(self, c, q, kim, onceki, t, s0, olay):
        c["g"] = q.get("g", [round(olay["vurusG"] - 0.1, 2), round(olay["temasG"], 3)] if olay else 0)
        c.update(sure=q.get("sure", 2.6), kam={"tur": "kale", "geri": 3.6, "yan": -1.2, "yuk": 1.0, "bak": "top", "fov": 56})
        self.baslik("KALENİN ARKASINDAN", c["sure"])

    def bitir(self):
        """Fotoğrafın ekranda kaldığı aralık: baştaki foto / tara / acil çekimleri."""
        ilk = []
        for c in self.C:
            if c["ad"] not in ("foto", "tara", "acil"):
                break
            ilk.append(c)
        if ilk:
            son, ac = sum(c["sure"] for c in ilk), sum(c["sure"] for c in ilk if c["ad"] == "acil")
            self.F["foto"].insert(0, {"t0": -1, "t1": round(son - (0.15 if ac else 0), 3), "cik": 1.0 if ac else 0.5})
            self.F["arka"] = {"t0": -1, "t1": round(son - ac + (1.1 if ac else 0), 3), "cik": 1.1}
            self.F["cerceve"].insert(0, {"t0": round(son - ac, 3), "t1": round(son, 3), "gir": 0.4, "cik": 0.25})
            if "tara" in self.F:
                self.F["tara"].update(cizgiSon=round(son - (0.2 if ac else 0), 3), kutuSon=round(son - ac + 0.9, 3))
            if self.plan.get("kunye"):
                self.katman("kunye", self.plan["kunye"], 0.1, son)
        for k in self.plan.get("katman") or []:
            k = dict(k)
            self.katman(k.pop("tur"), k.pop("metin", ""), k.pop("t0"), k.pop("t1"), **k)
        self.I += self.plan.get("isaret") or []
        return self.C, self.K, self.F, self.t


def altyazi_yap(W, komut, en_cok=6, bosluk=0.6):
    """Kelimelerden altyazı blokları; komut olan kelimeler işaretli."""
    sari = {i for k in komut for i in range(k["kelime"][0], k["kelime"][1] + 1)}
    B, cur = [], []
    for i, w in enumerate(W):
        if cur and (w["s"] - W[cur[-1]]["e"] > bosluk or len(cur) >= en_cok or W[cur[-1]]["w"][-1:] in ".?!…"):
            B.append(cur)
            cur = []
        cur.append(i)
    if cur:
        B.append(cur)
    out = []
    for j, b in enumerate(B):
        t1 = W[b[-1]]["e"] + 0.7
        if j + 1 < len(B):
            t1 = min(t1, W[B[j + 1][0]]["s"] - 0.03)
        L = [[W[i]["w"], round(W[i]["s"], 2), i in sari] for i in b]
        if b[0] == 0 or W[b[0]]["s"] - W[b[0] - 1]["e"] > bosluk or W[b[0] - 1]["w"][-1:] in ".?!…":       # cümle başı büyük harf (tanıma programı küçük bırakabilir)
            L[0][0] = {"i": "İ", "ı": "I"}.get(L[0][0][:1], L[0][0][:1].upper()) + L[0][0][1:]
        out.append({"id": f"a{j + 1}", "t0": round(max(0.0, W[b[0]]["s"] - 0.05), 3), "t1": round(max(t1, W[b[-1]]["e"]), 3), "kelime": L})
    return out


KOMUT_YOK = "HATA: konuşmada kamera komutu bulunamadı. Söylenebilecekler: python soz_kamera.py"


def sozle_yonet(S, komut, W, sure, olay):
    """Konuşmadaki komutlar → çekim listesi; altyazıyı, yağmuru, tribünü S'ye yazar."""
    import soz_kamera
    L, saat, _ = soz_kamera.cekimlere_cevir(komut, sure, olay, S["g0"], S["g1"], bool(S.get("foto")))
    S["_komut"] = [{**k, "metin": " ".join(w["w"] for w in W[k["kelime"][0]:k["kelime"][1] + 1])} for k in komut]
    S["altyazi"] = altyazi_yap(W, komut)
    S.update(soz_kamera.sahne_yollari(komut, saat))
    if S.get("yagmurYol"):
        S["stadyum"]["yagmurHazir"] = True
    return L


def film_bagla(S, kr, L):
    """Çekim listesini Kurgu'dan geçirip S'ye bağlar; sözle çizilenleri (işaret, ölçü, isim) ekler."""
    kr.serli = any(q["ad"] == "ser" for q in L)
    for q in L:
        kr.ekle(q)
    S["cekimler"], S["katman"], S["film"], S["sure"] = kr.bitir()
    if S.get("_komut"):
        import soz_kamera
        I, Y = soz_kamera.cizimler(S["_komut"], S["oyuncular"], S["sure"] + 1)
        kr.I += I
        for y in Y:
            kr.katman(y.pop("tur"), y.pop("metin"), y.pop("t0"), y.pop("t1"), **y)
    S["isaret"] = kr.I


# ------------------------------------------------------------------ sahne
PLAN_OYUNCU = {"ad", "no", "durus", "yon", "hiz", "eklem", "yerde", "poz", "taban", "gorunum", "yakin", "kadin"}


def pikselden_kisi(kare, p):
    """Fotoğraftaki noktanın üstünde durduğu oyuncu: (uzaklık, oyuncu) ya da None. Uzaklık oyuncunun boyuna göredir."""
    en = None
    for o in kare["oyuncular"]:
        x0, y0, x1, y1 = o.get("kutu") or (o["px"][0] - 8, o["px"][1] - 40, o["px"][0] + 8, o["px"][1])
        ax, ay = o.get("px") or ((x0 + x1) / 2, y1)
        b = max(10.0, y1 - y0)
        cy = min(max(p[1], ay - b), ay)                                    # ayaktan başa uzanan dik çizgiye uzaklık
        d = math.hypot((p[0] - ax) / b, (p[1] - cy) / b)
        if d < 0.75 and (en is None or d < en[0]):
            en = (d, o)
    return en


def kimlik_esle(kare, plan, L):
    """Plandaki kimlikler, araç başka sayıda kişi bulunca kayabilir. Yeri belli olanlar (px ya da eklem) fotoğraftaki kişiyle eşlenir; kimlik plandakine çevrilir."""
    yeni, dolu = {}, {}
    for q in L:
        e = [v for v in (q.get("eklem") or {}).values() if isinstance(v, (list, tuple)) and len(v) >= 2]
        nokta = q.get("px") or ([sum(v[0] for v in e) / len(e), sum(v[1] for v in e) / len(e)] if e else None)
        if nokta is None:
            continue
        b = pikselden_kisi(kare, nokta)
        if b is None:
            sys.exit(f"HATA: plan.json oyuncular (id {q.get('id')}): fotoğrafta {[round(v) for v in nokta[:2]]} noktasında oyuncu yok. Eksik oyuncu duzeltme.json ile eklenir.")
        o = b[1]
        if str(o["id"]) in dolu:
            sys.exit(f"HATA: plan.json oyuncular: {dolu[str(o['id'])]} ve {q.get('id')} aynı oyuncuyu gösteriyor (id {o['id']}).")
        dolu[str(o["id"])] = q.get("id")
        yeni[str(o["id"])] = str(q["id"]) if q.get("id") is not None else str(o["id"])
    kayan = {k: v for k, v in yeni.items() if k != v}
    if kayan:
        hedef, bos = set(yeni.values()), (str(n) for n in range(1, 10000))
        eski = {str(o["id"]) for o in kare["oyuncular"]}
        for o in kare["oyuncular"]:
            k = str(o["id"])
            if k in yeni:
                o["id"] = yeni[k]
            elif k in hedef:                                            # kimliği plandaki başka birine geçti: boş numara al
                o["id"] = next(n for n in bos if n not in hedef and n not in eski)
        print("Kimlikler plana göre eşlendi: " + ", ".join(f"{k}→{v}" for k, v in kayan.items()))
        yersiz = [q for q in L if q.get("px") is None and not q.get("eklem")]
        if yersiz:
            print("UYARI: plan.json'da yeri (px) yazmayan kişiler uygulanmadı: " + ", ".join(str(q.get("id")) for q in yersiz), file=sys.stderr)
        L = [q for q in L if q not in yersiz]
    ol = plan.get("olay") or {}
    for a in ("vuran", "kaleci"):
        if isinstance(ol.get(a), (list, tuple)):
            b = pikselden_kisi(kare, ol[a])
            if b is None:
                sys.exit(f"HATA: plan.json olay.{a}: fotoğrafta {ol[a]} noktasında oyuncu yok.")
            ol[a] = b[1]["id"]
    return L


def olay_denetle(kare, plan):
    """Olaydaki kişiler gerçekten orada mı: yanlış kimlik sessizce saçma bir sahne kurmasın."""
    ol = plan.get("olay") or {}
    if ol.get("tur") not in ("penalti", "sut"):
        return
    kisi = {str(o["id"]): o for o in kare["oyuncular"]}
    p0 = ol.get("vurusYeri") or SPOT
    for a, yer, en in (("vuran", (p0[0], p0[2]), 14), ("kaleci", (KALE_X, 0), 25)):
        if ol.get(a) is None:
            continue
        o = kisi.get(str(ol[a]))
        if o is None:
            sys.exit(f"HATA: plan.json olay.{a}: {ol[a]} numaralı oyuncu yok. Var olanlar: {', '.join(kisi)}")
        d = math.dist((o["x"], o["z"]), yer)
        if d > en:
            yakin = min(kare["oyuncular"], key=lambda q: math.dist((q["x"], q["z"]), yer))
            sys.exit(f"HATA: plan.json olay.{a} = {ol[a]}, ama bu oyuncu {'vuruş yerinden' if a == 'vuran' else 'kaleden'} {d:.0f} m uzakta. Oraya en yakın oyuncu: id {yakin['id']} (takım {yakin['takim']}). kontrol.png'deki kimliklere bakın; kişiyi [x, y] pikseliyle de gösterebilirsiniz.")


def oyuncu_planla(kare, plan):
    """plan.json'daki oyuncu bilgilerini (ad, numara, duruş, yön, eklem noktaları, görünüm) kare.json'daki oyunculara işler. Yer ve takım yalnız duzeltme.json ile değişir."""
    L = plan.get("oyuncular") or []
    L = [{**v, "id": k} for k, v in L.items()] if isinstance(L, dict) else L
    L = kimlik_esle(kare, plan, L)
    kisi = {str(o["id"]): o for o in kare["oyuncular"]}
    for q in L:
        if q.get("id") is None and q.get("px"):
            q["id"] = pikselden_kisi(kare, q["px"])[1]["id"]
        o = kisi.get(str(q.get("id")))
        if o is None:
            sys.exit(f"HATA: plan.json oyuncular: id {q.get('id')} yok. Var olanlar: {', '.join(kisi)}")
        fazla = set(q) - PLAN_OYUNCU - {"id", "px", "not"}
        if fazla:
            sys.exit(f"HATA: plan.json oyuncular (id {q['id']}): bilinmeyen alan {', '.join(sorted(fazla))}. Olabilecekler: {', '.join(sorted(PLAN_OYUNCU))}. Yer ve takım duzeltme.json ile düzeltilir.")
        o.update({k: v for k, v in q.items() if k in PLAN_OYUNCU})
    olay_denetle(kare, plan)
    return kare


def ofsayt_bilgi(kare, plan, kam):
    """Savunan takım, kalenin yönü ve her oyuncunun yer payı: ayak noktası birkaç piksel kaysa oyuncu kaç metre kayar (ELLE_PX, OTO_PX). Çizgi ofsayt.js'te hesaplanır."""
    L, ek = [o for o in kare["oyuncular"] if o["takim"] != "h"], plan.get("ofsayt") or {}
    if len(L) < 3:
        return None
    tp, xs = kare.get("top") or {}, sorted(o["x"] for o in L)
    tx, harf = tp.get("x"), lambda o: o["takim"][-1]
    # hangi takım hangi kaleyi koruyor: kaleciden; görünmüyorsa oynanan yarıda daha geride duran takım savunur
    yer = {harf(o): 1 if o["x"] > 0 else -1 for o in L if o["takim"][0] == "k" and abs(o["x"]) > 5}
    for t, d in (("a", "b"), ("b", "a")):
        if t in yer:
            yer.setdefault(d, -yer[t])
    if not yer:
        yan = 1 if (tx if tx is not None and abs(tx) > 3 else xs[len(xs) // 2]) >= 0 else -1
        orta = {t: (lambda v: v[len(v) // 2] if v else -99)(sorted(o["x"] * yan for o in L if harf(o) == t)) for t in "ab"}
        geride = "a" if orta["a"] > orta["b"] else "b"
        yer = {geride: yan, "b" if geride == "a" else "a": -yan}
    # hücum eden: topu oynayan takım (olayda vuran; yoksa topa en yakın oyuncu; kaleciye gelen şutta kaleci değil, öbür takım)
    vuran, huc = next((o for o in L if str(o["id"]) == str((plan.get("olay") or {}).get("vuran"))), None), None
    if vuran:
        huc = harf(vuran)
    elif tx is not None:
        uz = sorted((math.dist((o["x"], o["z"]), (tx, tp["z"])), i) for i, o in enumerate(L))
        en, y = L[uz[0][1]], uz[0][0]
        huc = harf(en) if y < 9 else None
        if huc and en["takim"][0] == "k" and any(d < 14 and harf(L[i]) != huc for d, i in uz[1:]):
            huc = "b" if huc == "a" else "a"
    sav = ek.get("savunan") or (("b" if huc == "a" else "a") if huc else next(t for t in yer if yer[t] == (1 if (tx if tx is not None else xs[len(xs) // 2]) >= 0 else -1)))
    yon = int(ek.get("yon") or yer[sav])
    n = sum(o["takim"] in (sav, "k" + sav) for o in L)
    gorunmez = 0 if any(o["takim"] == "k" + sav for o in L) else 1
    if n < 2 - gorunmez or not any(o["takim"] not in (sav, "k" + sav, "ka", "kb") for o in L):
        return None
    sapma, elle = {}, [str(o["id"]) for o in L if o.get("eklem") or {"px", "x", "kutu"} & set(o.get("elle") or [])]
    for o in L:
        r = (ELLE_PX if str(o["id"]) in elle else OTO_PX) * max(1.0, kam.gen / 1280)
        if not o.get("px") or o.get("havada"):
            sapma[str(o["id"])] = 0.9
            continue
        o0 = kam.duzlem(*o["px"], "y", 0)
        kay = [abs(q[0] - o0[0]) for q in (kam.duzlem(o["px"][0] + a, o["px"][1] + b, "y", 0) for a, b in ((r, 0), (0, r))) if q and o0]
        sapma[str(o["id"])] = round(min(4.0, math.hypot(*kay)), 2) if kay else 0.9
    return {"savunan": sav, "yon": yon, "gorunmez": gorunmez, "sapma": sapma, "elle": elle, **({} if tx is not None else {"topsuz": True})}


def ofsayt_kontrol(yol, foto, kare, B, kam):
    """Çizgiyi fotoğrafın üstüne çizer: belirleyen savunmacı doğru mu, taralı alanda gözden kaçan biri var mı. Döner: ekrana yazılacak satırlar."""
    import foto_isik
    from PIL import Image, ImageDraw, ImageFont
    s, sav, ad = B["yon"], ("k" + B["savunan"], B["savunan"]), lambda o: f"{o['id']} numaralı oyuncu"
    S_ = sorted((o for o in kare["oyuncular"] if o["takim"] in sav), key=lambda o: -o["x"] * s)
    H = sorted((o for o in kare["oyuncular"] if o["takim"] in "ab" and o["takim"] not in sav), key=lambda o: -o["x"] * s)
    if len(S_) < 2 - B["gorunmez"] or not H:
        return []
    son, ilk, top = S_[1 - B["gorunmez"]], H[0], kare.get("top") or {}
    x = s * max(son["x"] * s, 0, top["x"] * s if top.get("x") is not None else 0)
    im = foto_isik.foto_ac(foto)
    k = max(1.0, 1600 / im.width)
    im = im.resize((round(im.width * k), round(im.height * k)), Image.Resampling.LANCZOS)
    kat = Image.new("RGBA", im.size)
    c, fk = ImageDraw.Draw(kat), yazi_tipi_klasoru()
    yt = ImageFont.truetype(str(fk / "Inter.ttf"), 22) if fk else ImageFont.load_default(22)

    def iz(xs, zs):
        return [(p[0] * k, p[1] * k) for p in (kam.piksel([a, 0.0, b]) for a, b in zip(xs, zs)) if p and abs(p[0]) < 6 * kam.gen and abs(p[1]) < 6 * kam.yuk]
    zs = [z / 2 for z in range(-68, 69)]
    cizgi, dip = iz([x] * len(zs), zs), iz([s * KALE_X] * len(zs), zs)
    if len(cizgi) > 1 and len(dip) > 1:
        c.polygon(cizgi + dip[::-1], fill=(31, 162, 255, 70))
    c.line(cizgi, fill=(31, 162, 255, 255), width=4)
    for o in kare["oyuncular"]:
        if o["takim"] == "h" or not o.get("px"):
            continue
        q, renk = [v * k for v in o["px"]], (31, 162, 255, 255) if o["takim"] in sav else (255, 75, 75, 255)
        r = 13 if o in (son, ilk) else 6
        c.ellipse([q[0] - r, q[1] - r, q[0] + r, q[1] + r], outline=renk, width=4 if r > 6 else 2)
        c.text((q[0], q[1] + r + 2), str(o["id"]), font=yt, fill=renk, anchor="ma", stroke_width=3, stroke_fill=(0, 0, 0, 255))
    Image.alpha_composite(im.convert("RGBA"), kat).convert("RGB").save(yol)
    d = (ilk["x"] - x) * s
    L = [f"Ofsayt: çizgi {'topun' if x != son['x'] and x else 'orta çizginin' if not x else ad(son) + 'nun'} hizasında; en öndeki hücumcu {ad(ilk)}, ayakların ortasına göre {abs(d):.1f} m {'önde' if d > 0 else 'geride'}".replace(".", ",", 1) + ".",
         f"  Bak: {yol} (mavi = savunan, kırmızı = hücum eden). Taralı alanda numarasız oyuncu varsa eksiktir, duzeltme.json'a ekleyin; takım yanlışsa düzeltin."]
    oto = [str(o["id"]) for o in (son, ilk) if str(o["id"]) not in B["elle"]]
    if oto:
        L.append(f"  UYARI: {' ve '.join(oto)} numaranın ayak noktası otomatik bulundu, pay geniş tutuldu. foto_izgara.py --id {','.join(oto)} ile bakıp duzeltme.json'a px yazın.")
    return L


def sahne_kur(kare, plan, args):
    gen, yuk = (1080, 1920) if args.dikey else (1920, 1080)
    ol = plan.get("olay") or {}
    S = {"surum": 1, "genislik": gen, "yukseklik": yuk, "tohum": int(plan.get("tohum", 7)), "g0": float(plan.get("g0", -2.4)), "g1": float(plan.get("g1", 1.6)),
         "kadin": bool(plan.get("kadin")), "takimlar": takim_renkleri(kare, plan), "_uyari": []}
    kalkis = -0.4 if ol.get("topluKosu", ol.get("tur") == "penalti") else None
    if vurustan_once(kare, plan):
        gv = float(ol.get("vurusG", 1.3))
        S["g1"], kalkis = max(S["g1"], gv + 1.9), gv
    kam = Kamera(kare)
    olayda = {str(ol.get(k)) for k in ("vuran", "kaleci")}
    for o in kare["oyuncular"]:
        n, boy = o["id"], (o["kutu"][3] - o["kutu"][1]) if o.get("kutu") else 99
        if o.get("eklem") and boy < 34:
            S["_uyari"].append(f"{n} numara fotoğrafta yalnız {boy:.0f} piksel; bu boyda eklem okuması bacakları başka yöne açabilir, durus ve yon yeter")
        if o.get("yon") is None and str(n) not in olayda:
            if o.get("eklem"):
                o["yon"] = eklemden_yon(kam, o, kare.get("top"))
                if o["yon"] is not None:
                    print(f"Yön eklemlerden okundu: {n} numara {o['yon']}")
            if o.get("yon") is None and durus_coz(o.get("durus"))[0] in HIZ:
                S["_uyari"].append(f"{n} numara koşuyor ya da yürüyor ama yönü yazılmamış; topa doğru gidiyor sayıldı (yon değerleri parca_*.png'de sağ üstte)")
    S["oyuncular"] = [oyuncu_yap(o, S["g0"], S["g1"], kalkis, kare.get("top")) for o in kare["oyuncular"]]
    for o in S["oyuncular"]:
        if o.get("eklem"):
            o["eklem"] = {k: [*kam.duz(v[0], v[1]), *v[2:]] for k, v in o["eklem"].items()}
    olay_kur(kare, plan, S, kam)
    for o in S["oyuncular"]:                                            # olayın dışındaki eylem duruşları (kafa, kayma…)
        e = o.pop("_eylem", None)
        if e:
            o["sabitPoz"] = {"eylem": e[0], "an": e[1], "g": 0, "sure": 5, "gecis": 0.3}
    k = kare["kamera"]
    S["foto"] = {"konum": k["konum"], "ileri": k["ileri"], "yukari": k["yukari"], "fov": k["fov"], "gen": kare["kaynak"]["gen"], "yuk": kare["kaynak"]["yuk"], "k1": kam.k1}
    S["foto"]["kirp"] = gecerli_oran(S["foto"])
    S["stadyum"] = {"isik": plan.get("isik") or kare.get("isik") or "gece", "pano": ([buyuk(ayar("marka"))] if ayar("marka") else []) + ["TEK KARE, ÜÇ BOYUT", "FUTBOL TAKTİK MASASI"]}
    if plan.get("gunes") or kare.get("gunes"):
        S["stadyum"]["gunes"] = plan.get("gunes") or kare["gunes"]
    if args.isik:                                                       # fotoğraftan okunan ışık (foto_isik.py)
        i = args.isik
        if i["gunes"]:
            S["stadyum"]["gunes"] = {k: i["gunes"][k] for k in ("azimut", "yukseklik")}
            if i["golgeKay"]:
                S["stadyum"]["gunes"]["golgeKay"] = i["golgeKay"]
        elif S["stadyum"]["isik"] == "gunduz" and len(kare["oyuncular"]) >= 4:      # gündüz ama kimsenin gölgesi yok: kapalı hava (ya da saha bütünüyle gölgede)
            S["stadyum"]["bulut"], S["pozlama"] = 0.9, 1.16
        if i["cim"] and plan.get("cimGuc") != 0:
            S["foto"]["cim"], S["foto"]["cimGuc"] = i["cim"], float(plan.get("cimGuc", 0.85))
    S["stadyum"].update(plan.get("stadyum") or {})
    metin = args.cekim or (None if plan.get("cekimler") else plan.get("cekim"))
    if metin is None and not plan.get("cekimler"):
        penalti = ol.get("tur") in ("penalti", "sut") and ol.get("kaleci") is not None
        metin = ("foto tara acil ser yorunge:vuran goz:kaleci don" if vurustan_once(kare, plan) else "foto tara acil ser yorunge goz:kaleci top don") if penalti else "foto tara acil ser yorunge goz tepe don"
    of = ofsayt_bilgi(kare, plan, kam)
    if of:
        S["ofsayt"] = of
    kr = Kurgu(S, kare, plan, gen / yuk)
    L = cekim_coz(metin) if metin else plan["cekimler"]
    if args.konusma:
        import soz_kamera
        tr = json.loads(Path(args.konusma).read_text(encoding="utf-8"))
        komut, W = soz_kamera.komut_bul(tr, S["oyuncular"], kr.es)
        if not komut:
            sys.exit(KOMUT_YOK)
        L = sozle_yonet(S, komut, W, float(tr.get("duration") or W[-1]["e"]), S.get("_olay"))
    film_bagla(S, kr, L)
    renk = {t: v["renk"] for t, v in S["takimlar"].items()}
    S["kutular"] = [{"kutu": [*kam.duz(*o["kutu"][:2]), *kam.duz(*o["kutu"][2:])], "renk": renk.get(o["takim"], "#FFFFFF")} for o in kare["oyuncular"] if o.get("kutu")]
    for a in ("ton", "pozlama", "vinyet", "altKare", "kalite", "topRenk"):
        if a in plan:
            S[a] = plan[a]
    S["_canli"] = {"es": kr.es, "olay": S.get("_olay"), "plan": {k: plan[k] for k in ("olay", "kunye", "sonYazi") if k in plan}}   # canli.py okur
    return S


# ------------------------------------------------------------------ sayfa
def yazi_tipi_klasoru():
    adaylar = [TPL_DIR / "fonts"] + [root / "fonts" for root in SKILL_DIR.parents if (root / "Recut").is_dir()]
    return next((d for d in adaylar if all((d / n).is_file() for n in ("Inter.ttf", "JetBrainsMono.ttf"))), None)


FILM_BETIGI = """  import { filmKur } from "./assets/film.js";
  const veri = JSON.parse(document.getElementById("film3d-veri").textContent);
  let film = null, istenen = 0;
  const ciz = (t) => { istenen = t; if (film) film.ciz(t); };
  window.__ciz = ciz;
  window.addEventListener("hf-seek", (e) => ciz(e.detail.time));
  Promise.all([document.fonts ? document.fonts.ready : null, filmKur({ veri, varlik: "./assets/varlik/" })]).then(([, f]) => { film = f; window.__film = f; ciz(istenen); window.__film3dHazir(); }, window.__film3dHata);"""


def sayfa(S, foto, font_var, baslik, kimlik="film3d", ek_css="", ek_html="", betik=None):
    """Film sayfası. foto None ise fotoğraf katmanları yoktur (maç verisinden kurulan gol: gol3d.py).
    betik: sayfayı sürecek modül (canli.py kendi döngüsünü verir); yoksa kareyi hf-seek çizer."""
    e, G, Y = html.escape, S["genislik"], S["yukseklik"]
    dikey = Y > G
    fontlar = ('@font-face { font-family: "Inter"; src: url("assets/Inter.ttf"); font-weight: 100 900; }\n'
               '  @font-face { font-family: "JetBrains Mono"; src: url("assets/JetBrainsMono.ttf"); font-weight: 100 900; }'
               if font_var else "/* yerel yazı tipi bulunamadı: sistem yazı tipi */")
    kat = []
    for k in S["katman"]:
        ic = k.get("html") or f"<span>{e(k['metin'])}</span>" + ("<i></i>" if k["tur"] == "isim" else "")
        sinif = " ".join(x for x in ("k", k["tur"], k.get("sinif")) if x)
        kat.append(f'  <div id="{k["id"]}" class="{sinif}">{ic}</div>')
    for a in S.get("altyazi") or []:
        kat.append(f'  <div id="{a["id"]}" class="k altyazi">' + " ".join(f'<span class="sari">{e(w)}</span>' if x else f"<span>{e(w)}</span>" for w, _, x in a["kelime"]) + "</div>")
    harfler = e("".join(sorted(set(HARF_SETI) | {ch for a in S.get("altyazi") or [] for w in a["kelime"] for ch in w[0] if ch.isprintable()} | {ch for k in S["katman"] for ch in k["metin"] if ch.isprintable()})))
    veri = {k: v for k, v in S.items() if not k.startswith("_")}
    veri["katman"] = [{a: b for a, b in k.items() if a not in ("metin", "sinif", "html")} for k in S["katman"]]
    p = 60 if dikey else 84
    fotolar = f'''  <img id="foto-arka" src="assets/arka.jpg" alt="" />
  <img id="foto-ser" src="assets/{foto}" alt="" />
  <img id="foto" src="assets/{foto}" alt="Kaynak maç karesi" />
  <div id="foto-cerceve"></div>
  <svg id="cizim" viewBox="0 0 {G} {Y}" xmlns="http://www.w3.org/2000/svg"></svg>
  <div id="tara"></div>
''' if foto else ""
    return f"""<!doctype html>
<html lang="tr">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width={G}, height={Y}" />
<title>{e(baslik)}</title>
<script>
  // Kurulum bitene kadar HyperFrames ilk kareyi beklesin (three.js modülü aşağıda yüklenir).
  window.__hf = window.__hf || {{}};
  window.__hf.buildReady = window.__hf.buildReady || {{}};
  window.__hazir = window.__hf.buildReady["{kimlik}"] = new Promise(function (res, rej) {{
    window.__film3dHazir = res;
    window.__film3dHata = rej;
  }});
</script>
<script src="assets/gsap.min.js"></script>
<script type="importmap">{{"imports":{{"three":"./assets/three.module.js"}}}}</script>
<style>
  {fontlar}
  :root {{ --vurgu: {VURGU}; --koyu: #0B1114; --acik: #F5F7F8; --cam: rgba(9, 14, 17, 0.78); }}
  html, body {{ width: {G}px; height: {Y}px; margin: 0; padding: 0; overflow: hidden; background: #0B1114; }}
  #root {{ position: relative; width: {G}px; height: {Y}px; overflow: hidden; background: #0B1114; font-family: "Inter", "Segoe UI", sans-serif; }}
  #sahne, #cizim, #flas {{ position: absolute; left: 0; top: 0; width: {G}px; height: {Y}px; display: block; }}
  #foto-arka {{ position: absolute; left: 0; top: 0; width: {G}px; height: {Y}px; object-fit: cover; }}
  {f"#foto, #foto-ser {{ position: absolute; left: 0; top: 0; width: {S['foto']['gen']}px; height: {S['foto']['yuk']}px; transform-origin: 0 0; max-width: none; }} #foto-ser {{ opacity: 0; visibility: hidden; }}" if foto else ""}
  #foto-cerceve {{ position: absolute; left: 0; top: 0; box-sizing: border-box; border: 3px solid var(--vurgu); box-shadow: 0 0 0 1px rgba(11,17,20,.55), 0 18px 60px rgba(0,0,0,.45); opacity: 0; }}
  #tara {{ position: absolute; left: -110px; top: 0; width: 110px; height: {Y}px; opacity: 0; background: linear-gradient(90deg, rgba(255,213,66,0) 0%, rgba(255,213,66,.20) 62%, rgba(255,236,170,.95) 97%, #FFFFFF 100%); }}
  #flas {{ background: #FFFFFF; opacity: 0; }}
  .k {{ position: absolute; opacity: 0; white-space: nowrap; }}
  .cip {{ left: {p}px; top: {150 if dikey else 72}px; font-family: "JetBrains Mono", monospace; font-weight: 700; font-size: {34 if dikey else 30}px; letter-spacing: 0.06em; color: var(--koyu); background: var(--vurgu); padding: 13px 22px; border-radius: 8px; }}
  .baslik {{ left: {p}px; bottom: {330 if dikey else 84}px; font-weight: 900; font-size: {72 if dikey else 84}px; line-height: 1; letter-spacing: -0.02em; color: #FFFFFF; text-shadow: 0 3px 0 rgba(9,14,17,.55), 0 6px 34px rgba(0,0,0,.65); }}
  .baslik::before {{ content: ""; display: block; width: 92px; height: 9px; margin-bottom: 20px; background: var(--vurgu); }}
  .baslik.ust {{ bottom: auto; top: {150 if dikey else 72}px; }}
  .temsili {{ right: {p}px; top: {150 if dikey else 72}px; font-family: "JetBrains Mono", monospace; font-weight: 700; font-size: 28px; letter-spacing: 0.08em; color: var(--acik); background: var(--cam); border-left: 6px solid var(--vurgu); padding: 12px 20px; }}
  .kunye {{ {'left' if dikey else 'right'}: {p if dikey else 40}px; bottom: {250 if dikey else 28}px; font-weight: 500; font-size: 26px; color: var(--acik); background: var(--cam); padding: 9px 16px; border-radius: 6px; }}
  .nokta {{ left: 0; top: 0; }}
  .nokta span {{ font-family: "JetBrains Mono", monospace; font-weight: 700; font-size: 34px; color: var(--koyu); background: var(--vurgu); padding: 8px 16px; border-radius: 8px; box-shadow: 0 5px 16px rgba(0,0,0,.4); }}
  .nokta[data-karar="ileri"] span {{ color: #FFFFFF; background: #E5322F; }}
  .nokta[data-karar="geri"] span {{ color: #06210F; background: #3DDC84; }}
  .nokta[data-karar="son"] span {{ color: #FFFFFF; background: #1F7FD6; font-size: 28px; }}
  .karar {{ left: {p}px; top: {150 if dikey else 72}px; background: var(--cam); border-left: 10px solid var(--vurgu); border-radius: 10px; padding: 16px 28px 18px 24px; box-sizing: border-box; max-width: {G - 2 * p}px; white-space: normal; }}
  .karar b {{ display: block; font-weight: 900; font-size: {42 if dikey else 46}px; line-height: 1.1; letter-spacing: -0.01em; color: #FFFFFF; }}
  .karar small {{ display: block; margin-top: 8px; font-family: "JetBrains Mono", monospace; font-weight: 700; font-size: {29 if dikey else 26}px; line-height: 1.35; color: rgba(245,247,248,.82); }}
  .altyazi {{ left: 0; width: {G}px; bottom: {560 if dikey else 88}px; text-align: center; font-weight: 800; font-size: {58 if dikey else 50}px; line-height: 1.2; color: #FFFFFF; text-shadow: 0 2px 0 rgba(9,14,17,.7), 0 3px 18px rgba(0,0,0,.75); }}
  .altyazi .sari {{ color: var(--koyu); background: var(--vurgu); padding: 1px 12px 4px; border-radius: 8px; text-shadow: none; }}
  .isim {{ left: 0; top: 0; display: flex; flex-direction: column; align-items: center; }}
  .isim span {{ font-weight: 800; font-size: 28px; color: var(--koyu); background: var(--acik); padding: 6px 15px; border-radius: 7px; box-shadow: 0 5px 16px rgba(0,0,0,.4); }}
  .isim.ana span {{ background: var(--vurgu); }}
  .isim i {{ width: 0; height: 0; border-left: 10px solid transparent; border-right: 10px solid transparent; border-top: 13px solid var(--acik); }}
  .isim.ana i {{ border-top-color: var(--vurgu); }}
{ek_css}</style>
</head>
<body>
<div id="root" data-composition-id="{kimlik}" data-width="{G}" data-height="{Y}" data-duration="{S['sure']:g}" data-fps="30">
  <canvas id="sahne" width="{G}" height="{Y}"></canvas>
{fotolar}{chr(10).join(kat)}
  <div id="flas"></div>
{ek_html}  <div aria-hidden="true" style="position:absolute;left:0;top:0;width:1px;height:1px;overflow:hidden;opacity:0;pointer-events:none"><span style="font-family:'JetBrains Mono',monospace;font-weight:700">{harfler}</span><span style="font-family:'Inter',sans-serif;font-weight:900">{harfler}</span><span style="font-family:'Inter',sans-serif;font-weight:500">{harfler}</span></div>
</div>

<script type="application/json" id="film3d-veri">{script_json(veri)}</script>
<script>
  // Bütün hareketi film.js çizer (hf-seek); GSAP çizelgesi yalnız süreyi bildirir.
  (function () {{
    const tl = gsap.timeline({{ paused: true }});
    tl.to({{}}, {{ duration: {S['sure']:g} }}, 0);
    window.__timelines = window.__timelines || {{}};
    window.__timelines["{kimlik}"] = tl;
  }})();
</script>
<script type="module">
{betik or FILM_BETIGI}
</script>
</body>
</html>
"""


def mercek_duzelt(im, f):
    """Fotoğraftaki fıçı / yastık bükülmesini giderir: 3D görüntüyle piksel piksel üst üste binsin."""
    if abs(f.get("k1") or 0) < 1e-5:
        return im
    import numpy as np
    from PIL import Image
    a, (g, y) = np.asarray(im, np.float32), im.size
    odak = y / 2 / math.tan(math.radians(f["fov"]) / 2)
    X, Y = np.meshgrid((np.arange(g) + 0.5 - g / 2) / odak, (np.arange(y) + 0.5 - y / 2) / odak)
    q = 1 + f["k1"] * (X * X + Y * Y)
    u, v = np.clip(X * q * odak + g / 2 - 0.5, 0, g - 1.001), np.clip(Y * q * odak + y / 2 - 0.5, 0, y - 1.001)
    i, j = u.astype(int), v.astype(int)
    fu, fv = (u - i)[..., None], (v - j)[..., None]
    b = (a[j, i] * (1 - fu) + a[j, i + 1] * fu) * (1 - fv) + (a[j + 1, i] * (1 - fu) + a[j + 1, i + 1] * fu) * fv
    return Image.fromarray(np.uint8(np.clip(b + 0.5, 0, 255)))


def gecerli_oran(f):
    """Bükülme giderilince kenarda karşılığı olmayan ince bir şerit kalabilir. İçine tam sığan, aynı oranlı dikdörtgenin payı (1 = şerit yok)."""
    k1, s, r2 = f.get("k1") or 0, 1.0, math.tan(math.radians(f["fov"]) / 2) ** 2 * (1 + (f["gen"] / f["yuk"]) ** 2)
    if k1 < 1e-5:
        return 1.0
    for _ in range(40):
        s = 1 / (1 + k1 * s * s * r2)
    return round(s - 0.002, 4)


def foto_hazirla(kaynak, assets, S):
    """Fotoğrafı ve bulanık arka planını yazar."""
    from PIL import Image, ImageEnhance, ImageFilter

    from foto_isik import foto_ac
    im = foto_ac(kaynak)
    if abs(im.width / im.height - S["foto"]["gen"] / S["foto"]["yuk"]) > 0.004:
        sys.exit(f"HATA: fotoğrafın oranı kare.json ile uyuşmuyor ({im.size} / {S['foto']['gen']}x{S['foto']['yuk']}).")
    im = mercek_duzelt(im, S["foto"])
    im.save(assets / "foto.jpg", quality=95, subsampling=0)
    G, Y = S["genislik"], S["yukseklik"]
    o = max(G / im.width, Y / im.height) / 6
    a = im.resize((math.ceil(im.width * o), math.ceil(im.height * o))).filter(ImageFilter.GaussianBlur(7))
    x, y = (a.width - G // 6) // 2, (a.height - Y // 6) // 2
    a = a.crop((x, y, x + G // 6, y + Y // 6)).resize((G // 2, Y // 2), Image.Resampling.BICUBIC).filter(ImageFilter.GaussianBlur(6))
    ImageEnhance.Brightness(ImageEnhance.Color(a).enhance(0.7)).enhance(0.34).save(assets / "arka.jpg", quality=88)
    return "foto.jpg"


def proje_yaz(S, foto_yolu, cikti, baslik, kimlik="film3d", ek_css="", kayit="sahne.json"):
    hf = cikti / "hf"
    assets = hf / "assets"
    (assets / "varlik").mkdir(parents=True, exist_ok=True)
    for ad in JS:
        shutil.copyfile(MOTOR / ad, assets / ad)
    for ad in ("three.core.js", "three.module.js"):
        shutil.copyfile(TPL_DIR / "tekrar3d" / ad, assets / ad)
    shutil.copyfile(TPL_DIR / "gsap.min.js", assets / "gsap.min.js")
    for d in sorted((MOTOR / "varlik").iterdir()):
        if d.is_file():
            shutil.copyfile(d, assets / "varlik" / d.name)
    fk = yazi_tipi_klasoru()
    if fk:
        for n in ("Inter.ttf", "JetBrainsMono.ttf"):
            shutil.copyfile(fk / n, assets / n)
    foto = None
    if foto_yolu and Path(foto_yolu).is_dir():                          # başka bir projenin assets klasörü: hazır fotoğraf (canli.py --film)
        for ad in ("foto.jpg", "arka.jpg"):
            shutil.copyfile(Path(foto_yolu) / ad, assets / ad)
        foto = "foto.jpg"
    elif foto_yolu:
        foto = foto_hazirla(foto_yolu, assets, S)
    S["_css"], S["_baslik"], S["_kimlik"] = ek_css, baslik, kimlik      # canli.py aynı görünüşü kullanır
    (hf / "index.html").write_text(sayfa(S, foto, bool(fk), baslik, kimlik, ek_css), encoding="utf-8", newline="\n")
    # render_al.py okur: sahne ekran kartında kurulur, 4 işçi aynı anda kuramaz ve 45 saniyelik bekleme yetmez
    (cikti / "render_ayar.json").write_text(json.dumps({"isci": 2, "hazir_ms": 240000}), encoding="utf-8", newline="\n")
    if kayit:
        (cikti / kayit).write_text(json.dumps(S, ensure_ascii=False, indent=1), encoding="utf-8", newline="\n")
    return hf


def kontrol_anlari(S):
    """Her çekimden bakılacak anlar: geçişten sonra ve bitmeden hemen önce (kısa çekimde yalnız ortası)."""
    out, t = [], 0.0
    for c in S["cekimler"]:
        d = c["sure"]
        out += [t + d * 0.6] if d < 2 else [t + max(0.55, min(d * 0.35, float(c.get("gecis") or 0) + 0.4)), t + d - 0.35]
        t += d
    return sorted({round(x, 2) for x in out} | ({S["karsi"]["t"]} if S.get("karsi") and S["karsi"]["t"] <= t else set()))


def karsilastir(foto, kare3b, S, kare, yol):
    """Üstte fotoğraf, altta aynı kameradan 3D. Numaralı halkalar iki resimde aynı pikseldedir: 3D oyuncu halkanın üstünde duruyorsa yeri doğrudur."""
    import foto_isik
    from PIL import Image, ImageDraw, ImageFont
    a, b, s = mercek_duzelt(foto_isik.foto_ac(foto), S["foto"]), Image.open(kare3b).convert("RGB"), S["karsi"]["olcek"]
    g, y = kare["kaynak"]["gen"], kare["kaynak"]["yuk"]
    k = b.height / s / y                                                # fotoğrafın bir pikseli film karesinde kaç piksel
    b = b.crop([round(v) for v in (b.width / 2 - g / 2 * k, b.height / 2 - y / 2 * k, b.width / 2 + g / 2 * k, b.height / 2 + y / 2 * k)])
    G = 1600 if g > y else 1000
    a, b = (q.resize((G, round(G * y / g)), Image.Resampling.LANCZOS) for q in (a, b))
    kam, fk, m = Kamera(kare), yazi_tipi_klasoru(), G / g
    f = ImageFont.truetype(str(fk / "Inter.ttf"), 18) if fk else ImageFont.load_default(18)
    W = Image.new("RGB", (G, a.height * 2 + 6), (255, 213, 66))
    for i, (q, ad) in enumerate(((a, "FOTOĞRAF"), (b, "3D, AYNI KAMERADAN"))):
        c = ImageDraw.Draw(q)
        for o in kare["oyuncular"]:
            if not o.get("px") or o.get("havada"):
                continue
            x, z = (v * m for v in kam.duz(*o["px"]))
            c.ellipse([x - 9, z - 5, x + 9, z + 5], outline=(255, 213, 66), width=2)
            c.text((x, z + 6), str(o["id"]), font=f, fill=(255, 255, 255), anchor="ma", stroke_width=2, stroke_fill=(0, 0, 0))
        c.rectangle([0, 0, c.textlength(ad, font=f) + 20, 28], fill=(255, 213, 66))
        c.text((10, 4), ad, font=f, fill=(11, 17, 20))
        W.paste(q, (0, i * (a.height + 6)))
    W.save(yol, quality=90)


def main():
    ap = argparse.ArgumentParser(description="Maç karesinden 3D film")
    ap.add_argument("kare", help="kare3d.py çıktısı (kare.json)")
    ap.add_argument("-o", "--cikti", required=True, help="çıktı klasörü")
    ap.add_argument("--plan", help="plan.json: olay, künye, renkler, çekimler (isteğe bağlı)")
    ap.add_argument("--foto", help="fotoğraf dosyası (yoksa kare.json'daki)")
    ap.add_argument("--cekim", help="çekim sırası, örnek: 'foto tara acil yorunge:kaleci goz:kaleci@-1>0.1=3 tepe don'")
    ap.add_argument("--konusma", help="ses_coz.py çıktısı: çekimler konuşmadaki komutlardan çıkar, film süresi sesin süresidir")
    ap.add_argument("--dikey", action="store_true", help="1080x1920 (Short)")
    args = ap.parse_args()
    kare_yolu = Path(args.kare).resolve()
    kare = json.loads(kare_yolu.read_text(encoding="utf-8"))
    plan = json.loads(Path(args.plan).read_text(encoding="utf-8")) if args.plan else {}
    oyuncu_planla(kare, plan)
    foto = Path(args.foto) if args.foto else next((p for p in (kare_yolu.parent / kare["kaynak"]["dosya"], Path(kare["kaynak"]["dosya"])) if p.is_file()), None)
    if not foto or not foto.is_file():
        sys.exit("HATA: fotoğraf bulunamadı; --foto ile verin.")
    if (kare.get("kalite") or {}).get("guven") == "dusuk":
        print("UYARI: kamera güveni düşük; kontrol.png'ye bakıp duzeltme.json ile nokta verin.", file=sys.stderr)
    import foto_isik
    args.isik = foto_isik.oku(foto_isik.foto_ac(foto), kare, (plan.get("isik") or kare.get("isik")) == "gunduz", plan.get("gunes") or kare.get("gunes"))
    S = sahne_kur(kare, plan, args)
    S["kontrol_anlari"] = kontrol_anlari(S)
    cikti = Path(args.cikti).resolve()
    cikti.mkdir(parents=True, exist_ok=True)
    proje_yaz(S, foto, cikti, plan.get("baslik") or "Tek kareden 3D")
    for u in S["_uyari"]:
        print("UYARI:", u, file=sys.stderr)
    i = args.isik
    gn = S["stadyum"].get("gunes")
    print("Işık: " + {"gece": "gece", "gunduz": "gündüz", "aksam": "akşam"}.get(S["stadyum"]["isik"], S["stadyum"]["isik"]) + (", kapalı hava" if S["stadyum"].get("bulut") else "")
          + (f" · güneş gölgelerden okundu: azimut {gn['azimut']:.0f}, yükseklik {gn['yukseklik']:.0f} derece" + (", çatı gölgesinin sınırı da" if gn.get("golgeKay") else "") if gn and i["gunes"] else "")
          + (" · çimin rengi fotoğraftan" if i["cim"] else ""))
    if S.get("ofsayt"):
        L = ofsayt_kontrol(cikti / "ofsayt_kontrol.png", foto, kare, S["ofsayt"], Kamera(kare))
        if any(c["ad"] == "ofsayt" for c in S["cekimler"]):
            print("\n".join(L))
    if S.get("_olay"):
        print("Olay:", json.dumps(S["_olay"], ensure_ascii=False))
    for k in S.get("_komut") or []:
        print(f"  {k['t']:6.2f} sn  {k['ad']:8s} {k['kim'] or '':4s} «{k['metin']}»")
    print(f"Hazır: {cikti / 'hf' / 'index.html'} ({S['sure']:g} sn, {len(S['cekimler'])} çekim)")
    print("Çekimler: " + " | ".join(f"{c['ad']} {c['sure']:g} sn" for c in S["cekimler"]))
    print(f"Kareleri gör: python {SKILL_DIR / 'scripts' / 'render_al.py'} {cikti} --snapshots " + ",".join(f"{x:g}" for x in S["kontrol_anlari"]))
    print(f"Render: python {SKILL_DIR / 'scripts' / 'render_al.py'} {cikti} --render")


if __name__ == "__main__":
    main()
