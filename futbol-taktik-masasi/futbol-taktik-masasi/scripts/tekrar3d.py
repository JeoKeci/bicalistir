#!/usr/bin/env python3
"""mac_verisi.json -> tek sahnelik 3D yayin tekrari (HyperFrames projesi) (v1.6).

Kullanim:
  python tekrar3d.py <mac_verisi.json> --kirilma <kirilma_adaylari.json> -o <proje>/tekrar3d
  python tekrar3d.py <mac_verisi.json> --dakika 46 [--oyuncu "V. Muriqi"] -o <proje>/tekrar3d
  ardindan: python render_al.py <proje>/tekrar3d --snapshots 1,4.4,5.6,6.6,8.4,10.5
            python render_al.py <proje>/tekrar3d --render

Cikti: <out>/hf/index.html (+ assets/), <out>/tekrar3d_sahne.json (koreografi, kontrol icin).

Ilkeler:
  - Kaynakli olanlar: golun dakikasi, golcu, asist, sut noktasi, kale izdusumu (goal_y, goal_z), xG,
    skor, kadro ve forma numaralari, o dakikadaki oyuncu degisiklikleri. Ekrandaki karttaki her sayi
    mac dosyasinda birebir durur.
  - Temsili olanlar: oyuncularin yerleri ve kosulari, pasin yolu, kaleci renkleri. Ekranda surekli
    "TEMSILI CANLANDIRMA" yazar.
  - Yalniz gol olan sutler icin. Mac yayini goruntusu, logo ve oyuncu fotografi kullanilmaz.
"""

import argparse
import html
import json
import math
import shutil
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")

SCRIPT_DIR = Path(__file__).resolve().parent
SKILL_DIR = SCRIPT_DIR.parent
TPL_DIR = SKILL_DIR / "templates"
sys.path.insert(0, str(SCRIPT_DIR))
from kirilma_ani import Mac, an, dk_yaz, is_num  # noqa: E402
from mac_senaryo_uret import fmt_tr  # noqa: E402
from derle import HARF_SETI, script_json  # noqa: E402

SURE = 11.0
ZAMAN = {"orta": 4.35, "varis": 4.95, "devam": 6.40, "sut_sure": 0.35, "kesme": 7.15, "tekrar_hiz": 0.5}
SON = 6.5            # genel oyuncularin hareketinin bittigi oyun saniyesi
AYRIM_M = 2.1        # iki oyuncu arasindaki en kisa mesafe (metre)
KORIDOR_M = 1.5      # pas cizgisine en yakin mesafe (metre)
KALECI_RENK = {"home": "#1FA35C", "away": "#F28C28"}
VURGU = "#FFD542"


def u2x(u):
    return (u / 100 - 0.5) * 105


def v2z(v):
    return (v / 100 - 0.5) * 68


def x2u(x):
    return (x / 105 + 0.5) * 100


def z2v(z):
    return (z / 68 + 0.5) * 100


def lerp(a, b, f):
    return a + (b - a) * f


def sinirla(u, v):
    return round(min(99.2, max(1.0, u)), 2), round(min(98.5, max(1.5, v)), 2)


# ---------------- maç dosyasından seçim ----------------

def gol_sec(mac, args):
    akis = mac.akis
    if args.kirilma:
        k = json.loads(Path(args.kirilma).read_text(encoding="utf-8"))
        adaylar = k.get("adaylar") or []
        if not (1 <= args.aday <= len(adaylar)):
            sys.exit(f"HATA: --aday {args.aday} yok; dosyada {len(adaylar)} aday var.")
        oner = adaylar[args.aday - 1].get("tekrar_onerisi")
        if not oner:
            sys.exit("HATA: bu adayda tekrar önerisi yok (golü ve şut kaydı olan aday gerekir).")
        dakika = oner["sut"]["minute"]
        oyuncu = oner.get("oyuncu")
    else:
        if args.dakika is None:
            sys.exit("HATA: --kirilma ya da --dakika gerekli.")
        dakika, oyuncu = args.dakika, args.oyuncu
    secenek = [g for g in akis if g["olay"].get("minute") == dakika
               and (not oyuncu or g["olay"].get("player") == oyuncu)]
    if len(secenek) != 1:
        sys.exit(f"HATA: {dakika}. dakikada {len(secenek)} gol bulundu; --oyuncu ile seç.")
    g = secenek[0]
    sut = mac.golun_sutu(g["olay"])
    if not sut or not (isinstance(sut.get("pos"), list) and len(sut["pos"]) == 2):
        sys.exit("HATA: golün şut kaydı ya da şut noktası (shots[].pos) yok; 3D tekrar kaynaksız kurulmaz.")
    return g, sut


def sahadakiler(data, mac, side, t_gol, slotlar):
    """Gol anında sahadaki 11 (ya da daha az) oyuncu: ilk 11 + o ana kadarki değişiklikler - kırmızı kartlar."""
    kadro = [p for p in ((data.get("lineups") or {}).get(side) or []) if isinstance(p, dict)]
    adla = {p.get("name"): p for p in kadro}
    saha = [dict(p) for p in kadro if p.get("starter")][:11]
    for e in sorted((e for e in mac.events if e.get("team") == side), key=an):
        if an(e) >= t_gol:
            continue
        if e.get("type") == "substitution":
            cik = next((p for p in saha if p.get("name") == e.get("out")), None)
            gir = dict(adla.get(e.get("player")) or {"name": e.get("player"), "number": e.get("number")})
            if cik:
                gir["slot"] = gir.get("slot") or cik.get("slot")
                gir["position"] = gir.get("position") or cik.get("position")
                saha[saha.index(cik)] = gir
        elif e.get("type") == "card" and e.get("detail") == "red":
            saha = [p for p in saha if p.get("name") != e.get("player")]
    out = []
    for p in saha:
        slot = p.get("slot")
        varsay = (slotlar.get(slot) or {}).get("pos")
        konum = p.get("position") or ""
        if varsay:
            su, sv = varsay
        else:
            su = {"G": 6, "D": 24, "M": 50, "F": 82}.get(konum[:1], 50)
            sv = 50
        ap = p.get("avg_pos")
        v = ap[1] if isinstance(ap, list) and len(ap) == 2 and is_num(ap[1]) else sv
        kaleci = konum.startswith("G") or slot == "GK"
        grup = "gk" if kaleci else ("att" if su >= 60 or konum.startswith("F") else ("mid" if su >= 35 else "def"))
        out.append({"ad": p.get("name") or "?", "no": p.get("number"), "slot": slot, "su": su, "v": v,
                    "grup": grup, "kaleci": kaleci})
    return out


# ---------------- koreografi (temsili) ----------------

def pas_egrisi(o_u, o_v, su, sv, pas, n=16):
    """tekrar3d.js'teki kavisli pas eğrisinin yaklaşık örnekleri (metre)."""
    ox, oz, ex, ez = u2x(o_u), v2z(o_v), u2x(su), v2z(sv)
    L = math.hypot(ex - ox, ez - oz) or 1.0
    yx, yz = (ex - ox) / L, (ez - oz) / L
    dx, dz = -yz, yx
    if dx > 0:
        dx, dz = -dx, -dz
    cx = (ox + ex) / 2 + dx * pas["kavis"] - yx * pas["geri"]
    cz = (oz + ez) / 2 + dz * pas["kavis"] - yz * pas["geri"]
    out = []
    for i in range(n + 1):
        f = i / n
        out.append(((1 - f) ** 2 * ox + 2 * (1 - f) * f * cx + f * f * ex,
                    (1 - f) ** 2 * oz + 2 * (1 - f) * f * cz + f * f * ez))
    return out


def uzaklas(nokta, ornekler, sinir):
    """Noktayı eğriye en az `sinir` metre uzaklığa iter (metre cinsinden [x, z])."""
    x, z = nokta
    for _ in range(12):
        hareket = False
        for sx, sz in ornekler[:-2]:          # son örnekler golcünün ayağı: oraya yakınlık serbest
            ddx, ddz = x - sx, z - sz
            d = math.hypot(ddx, ddz)
            if d < sinir:
                if d < 1e-6:
                    ddx, ddz, d = -0.3, 0.2, 0.36
                x += ddx * (sinir - d) / d
                z += ddz * (sinir - d) / d
                hareket = True
        if not hareket:
            break
    return [x, z]


def koreografi(A, D, side_a, side_d, golcu_ad, asist_ad, sut, gy):
    su, sv = sut["pos"]
    Z = ZAMAN
    V, O = Z["varis"], Z["orta"]
    oyuncular, ozel = [], {}

    golcu = next((p for p in A if p["ad"] == golcu_ad), None)
    asistci = next((p for p in A if asist_ad and p["ad"] == asist_ad and p is not golcu), None)
    if golcu is None:
        sys.exit(f"HATA: golcü {golcu_ad} gol anında sahadaki kadroda yok (lineups / değişiklikler).")

    # Pas başlangıcı (temsili): kanattaki oyuncu çizgiye yakın orta, içerideki oyuncu ara pas
    if asistci:
        av = asistci["v"]
        if abs(av - 50) > 20:
            ic = 1 if av < 50 else -1
            o_u, o_v = min(90, max(78, su - 7)), (9 if av < 50 else 91)
            a_bas = (o_u - 17, o_v + 2 * ic)
            a_son = (o_u + 3.5, o_v + 3 * ic)
            pas = {"kavis": 1.8, "geri": 1.0, "yukseklik": 0.9, "tur": "orta"}
        else:
            o_u, o_v = max(55, su - 20), lerp(av, sv, 0.5)
            a_bas = (o_u - 12, o_v)
            a_son = (o_u + 4, o_v)
            pas = {"kavis": 0.6, "geri": 0.3, "yukseklik": 0.25, "tur": "ara pas"}
        ozel[asistci["ad"]] = [[0, *sinirla(*a_bas)], [O, *sinirla(o_u, o_v), "lin"], [O + 1.4, *sinirla(*a_son), "out"]]
        g_bas_v = sv + (sv - o_v) * 0.15
    else:
        o_u, o_v = su - 14, sv
        pas = {"kavis": 0, "geri": 0, "yukseklik": 0, "tur": "yok"}
        g_bas_v = sv + (4 if sv < 50 else -4)
    g_bas_u = max(52, su - 16.4)
    g_son = (min(99, su + 2.6), sv + (sv - g_bas_v) * 1.1)
    ozel[golcu["ad"]] = [[0, *sinirla(g_bas_u, g_bas_v)], [2.2, *sinirla(g_bas_u + 6, g_bas_v), "lin"],
                        [V, *sinirla(su, sv), "in"], [V + 1.3, *sinirla(*g_son), "out"]]

    # Savunan kaleci: kale çizgisine yakın, topa göre kayar, şutta geç kalır
    gk_v = lambda v: min(57, max(43, v))  # noqa: E731
    v_o = gk_v(50 + (o_v - 50) * 0.18)
    v_v = gk_v(lerp(v_o, sv, 0.5))
    d_gk = next((p for p in D if p["kaleci"]), None)
    if d_gk:
        ozel[d_gk["ad"] + "#D"] = [[0, 98, gk_v(50 + (o_v - 50) * 0.05)], [O, 98.6, round(v_o, 2), "io"],
                                   [V, 98.4, round(v_v, 2), "io"],
                                   [V + 0.35, 98.3, round(gk_v(lerp(v_v, gy, 0.4)), 2), "lin"],
                                   [V + 1.5, 99, round(gk_v(gy), 2), "out"]]

    # Genel yerleşim: hücum eden takım ileri, savunan takım kendi ceza sahası önünde toplu
    top_v = o_v
    genel = []
    for p in A:
        if p is golcu or p is asistci:
            continue
        if p["kaleci"]:
            ozel[p["ad"]] = [[0, 14, 50], [SON, 22, 48, "io"]]
            continue
        u0 = 46 + p["su"] * 0.5 + (8 if p["grup"] == "def" and abs(p["v"] - 50) > 25 else 0)
        v0 = 50 + (p["v"] - 50) * 0.9
        ileri = {"def": 4, "mid": 6, "att": 8}[p["grup"]]
        u1 = min(95 if p["grup"] == "att" else 88, u0 + ileri)
        v1 = v0 + (50 - v0) * (0.15 if p["grup"] == "att" else 0.05)
        genel.append({"id": p["ad"], "t": side_a, "p": p, "bas": [u0, v0], "son": [u1, v1]})
    d_saha = [p for p in D if not p["kaleci"]]
    for p in d_saha:
        u0 = 100 - (5 + p["su"] * 0.4)
        v0 = 50 + ((100 - p["v"]) - 50) * 0.8 + (top_v - 50) * 0.15
        ileri = {"def": 3, "mid": 5, "att": 4}[p["grup"]]
        u1 = min(96, u0 + ileri)
        v1 = v0 + (sv - v0) * (0.25 if p["grup"] == "def" else 0.1)
        genel.append({"id": p["ad"] + "#D", "t": side_d, "p": p, "bas": [u0, v0], "son": [u1, v1]})

    # Markajcılar: şut noktasına en yakın iki savunan geç kalarak golcüye yaklaşır
    yan = 1 if o_v < 50 else -1
    hedefler = [(-3.5, 3.9 * yan), (-2.5, -2.2 * yan)]
    sut_x, sut_z = u2x(su), v2z(sv)
    d_genel = sorted((q for q in genel if q["t"] == side_d),
                     key=lambda q: math.hypot(u2x(q["son"][0]) - sut_x, v2z(q["son"][1]) - sut_z))[:2]
    pas_cizgisi = pas_egrisi(o_u, o_v, su, sv, pas) if asistci else []
    hedef_m = [uzaklas([sut_x + dx, sut_z + dz], pas_cizgisi, KORIDOR_M + 0.7) for dx, dz in hedefler]
    hedef_uv = [(x2u(x), z2v(z)) for x, z in hedef_m]
    if len(d_genel) == 2:
        ilk_yakin = math.hypot(d_genel[0]["bas"][0] - hedef_uv[0][0], d_genel[0]["bas"][1] - hedef_uv[0][1]) + \
            math.hypot(d_genel[1]["bas"][0] - hedef_uv[1][0], d_genel[1]["bas"][1] - hedef_uv[1][1])
        ters = math.hypot(d_genel[0]["bas"][0] - hedef_uv[1][0], d_genel[0]["bas"][1] - hedef_uv[1][1]) + \
            math.hypot(d_genel[1]["bas"][0] - hedef_uv[0][0], d_genel[1]["bas"][1] - hedef_uv[0][1])
        if ters < ilk_yakin:
            d_genel.reverse()
    for q, (hu, hv) in zip(d_genel, hedef_uv):
        q["marker"] = [[V, *sinirla(hu, hv), "io"], [V + 1.2, *sinirla(hu + 0.6, hv - (hv - sv) * 0.1), "out"]]
        q["son"] = list(sinirla(hu, hv))  # çakışma çözümünde sabit engel olarak doğru yerde dursun

    # Çakışma çözümü (metre): genel oyuncular birbirinden, özel oyunculardan ve pas çizgisinden uzaklaşır
    def ozel_noktalar(zaman_secici):
        pts = []
        for ad, yol in ozel.items():
            for k in yol:
                if zaman_secici(k[0]):
                    pts.append((u2x(k[1]), v2z(k[2])))
        for q in genel:
            if "marker" in q:
                for k in q["marker"]:
                    if zaman_secici(k[0]):
                        pts.append((u2x(k[1]), v2z(k[2])))
        return pts

    def coz(anahtar, sabit):
        noktalar = [[u2x(q[anahtar][0]), v2z(q[anahtar][1])] for q in genel]
        oynar = [not (anahtar == "son" and "marker" in q) for q in genel]
        for _ in range(80):
            hareket = False
            for i, a in enumerate(noktalar):
                if not oynar[i]:
                    continue
                for j, b in enumerate(noktalar):
                    if j <= i:
                        continue
                    dx, dz = a[0] - b[0], a[1] - b[1]
                    d = math.hypot(dx, dz)
                    if d < AYRIM_M:
                        if d < 1e-6:
                            dx, dz, d = 0.3, 0.2 * (1 if i % 2 else -1), 0.36
                        itme = (AYRIM_M - d) / d
                        pay = 0.5 if oynar[j] else 1.0
                        a[0] += dx * itme * pay
                        a[1] += dz * itme * pay
                        if oynar[j]:
                            b[0] -= dx * itme * 0.5
                            b[1] -= dz * itme * 0.5
                        hareket = True
                for (sx, sz), sinir in [(s, AYRIM_M + 0.4) for s in sabit] + [(c, KORIDOR_M) for c in pas_cizgisi]:
                    dx, dz = a[0] - sx, a[1] - sz
                    d = math.hypot(dx, dz)
                    if d < sinir:
                        if d < 1e-6:
                            dx, dz, d = -0.3, 0.2, 0.36
                        a[0] += dx * (sinir - d) / d
                        a[1] += dz * (sinir - d) / d
                        hareket = True
            if not hareket:
                break
        for q, n in zip(genel, noktalar):
            q[anahtar] = list(sinirla(x2u(n[0]), z2v(n[1])))

    coz("bas", ozel_noktalar(lambda t: t == 0))
    coz("son", ozel_noktalar(lambda t: t >= O))

    # Yolları topla
    kimlik = {}

    def yeni_id(ad, t):
        temel = f"{t}_{''.join(ch for ch in ad.lower() if ch.isalnum()) or 'oyuncu'}"
        k, n = temel, 2
        while k in kimlik:
            k, n = f"{temel}{n}", n + 1
        kimlik[k] = True
        return k

    for p in A:
        yol = ozel.get(p["ad"])
        q = next((q for q in genel if q["id"] == p["ad"]), None)
        if q:
            yol = [[0, *q["bas"]], [SON, *q["son"], "io"]]
        rol = "golcu" if p is golcu else ("asistci" if p is asistci else None)
        oyuncular.append({"id": yeni_id(p["ad"], side_a), "ad": p["ad"], "t": side_a, "no": p["no"] if p["no"] is not None else "",
                          "k": p["kaleci"], "rol": rol, "y": yol})
    for p in D:
        anahtar = p["ad"] + "#D"
        yol = ozel.get(anahtar)
        q = next((q for q in genel if q["id"] == anahtar), None)
        if q:
            yol = [[0, *q["bas"]]] + (q["marker"] if "marker" in q else [[SON, *q["son"], "io"]])
        oyuncular.append({"id": yeni_id(p["ad"], side_d), "ad": p["ad"], "t": side_d, "no": p["no"] if p["no"] is not None else "",
                          "k": p["kaleci"], "rol": "markaj" if q and "marker" in q else None, "y": yol})
    bilgi = {"pas_baslangici": [round(o_u, 1), round(o_v, 1)], "pas_turu": pas["tur"],
             "golcu_baslangici": [round(g_bas_u, 1), round(g_bas_v, 1)]}
    return oyuncular, pas, bilgi, (asistci["ad"] if asistci else None)


def kamera_anahtarlari(oyuncular, sut, asist_var):
    su, sv = sut["pos"]
    SP = (u2x(su), 0.0, v2z(sv))
    golcu = next(o for o in oyuncular if o["rol"] == "golcu")
    pasci = next((o for o in oyuncular if o["rol"] == "asistci"), golcu)
    bas = (u2x(pasci["y"][0][1]), v2z(pasci["y"][0][2]))
    orta = (u2x(pasci["y"][1][1]), v2z(pasci["y"][1][2]))
    kale = (52.5, v2z(50))
    uzak = math.hypot(kale[0] - SP[0], kale[1] - SP[2])
    w = min(0.5, max(0.0, (uzak - 12) / 30))
    olc = 1 + max(0.0, uzak - 12) / 30
    hedef = (SP[0] + (kale[0] - SP[0]) * w, SP[2] + (kale[1] - SP[2]) * w)

    def k(t, bakis, ofset, s=1.0):
        p = [bakis[0] + ofset[0] * s, bakis[1] + ofset[1] * s, bakis[2] + ofset[2] * s]
        return {"t": t, "p": [round(x, 2) for x in p], "l": [round(x, 2) for x in bakis]}

    l0 = (lerp(bas[0], SP[0], 0.5), 0.0, lerp(bas[1], SP[2], 0.5))
    l1 = (lerp(orta[0], SP[0], 0.65), 0.0, lerp(orta[1], SP[2], 0.65))
    a = [
        k(0.0, l0, (-21, 31, 74)),
        k(4.3, l1, (-11, 24, 59)),
        k(5.05, (hedef[0] - 1.2, 0.5, hedef[1] - 1.9), (-9, 13.5, 34.5), olc),
        k(6.35, (hedef[0] - 0.2, 0.6, hedef[1] - 0.9), (-7.5, 9.9, 26.5), olc),
        k(7.15, (hedef[0] + 0.8, 0.6, hedef[1] - 0.4), (-7.5, 9.2, 24.5), olc),
    ]
    bx0 = max(62.0, min(70.0, SP[0] + 17.8))
    b = [
        {"t": ZAMAN["kesme"], "p": [round(bx0, 2), 5.2, round(SP[2] - 12.4, 2)],
         "l": [round(SP[0] - 0.7, 2), 1.0, round(SP[2] + 0.6, 2)]},
        {"t": SURE, "p": [round(bx0 - 2, 2), 4.4, round(SP[2] - 7.4, 2)],
         "l": [round(SP[0] - 1.2, 2), 1.0, round(SP[2], 2)]},
    ]
    return {"fov": 34, "a": a, "b": b}


# ---------------- sayfa ----------------

def kontrast(hexrenk):
    h = hexrenk.lstrip("#")
    if len(h) != 6:
        return "#FFFFFF"
    r, g, b = (int(h[i:i + 2], 16) / 255 for i in (0, 2, 4))
    return "#0B1114" if 0.2126 * r + 0.7152 * g + 0.0722 * b > 0.55 else "#FFFFFF"


# Iki renkli rozette yazi iki zemine de duser; acik yarida da okunsun diye koyu kontur.
KONTUR = "text-shadow:0 0 2px #0B1114,0 0 2px #0B1114,0 0 3px #0B1114,0 1px 3px #0B1114;"


def rozet_css(t):
    c, c2, desen = t["renk"], t["renk2"], t["desen"]
    if desen == "stripes":
        return f"background:{c};color:{c2};"
    if desen == "halves":
        return f"background:linear-gradient(90deg,{c2} 0 50%,{c} 50% 100%);color:#FFFFFF;{KONTUR}"
    if desen == "hoops":
        return f"background:repeating-linear-gradient(180deg,{c} 0 8px,{c2} 8px 16px);color:#FFFFFF;{KONTUR}"
    if desen == "sash":
        return f"background:linear-gradient(120deg,{c} 0 40%,{c2} 40% 62%,{c} 62% 100%);color:{kontrast(c)};"
    return f"background:{c};color:{kontrast(c)};"


def yazi_tipi_klasoru():
    adaylar = [TPL_DIR / "fonts"] + [root / "fonts" for root in SKILL_DIR.parents if (root / "Recut").is_dir()]
    return next((d for d in adaylar if all((d / n).is_file() for n in ("Inter.ttf", "JetBrainsMono.ttf"))), None)


def sayfa(veri, metin, font_var):
    e = html.escape
    fontlar = ("@font-face { font-family: \"Inter\"; src: url(\"assets/Inter.ttf\"); font-weight: 100 900; }\n"
               "  @font-face { font-family: \"JetBrains Mono\"; src: url(\"assets/JetBrainsMono.ttf\"); font-weight: 100 900; }"
               if font_var else "/* yerel yazı tipi bulunamadı: sistem yazı tipi */")
    tk = metin["takimlar"]
    asist_lbl = (f'  <div id="lbl-asist" class="lbl"><span>{e(metin["asistci"])}</span><i></i></div>\n'
                 if metin["asistci"] else "")
    harfler = e("".join(sorted(set(HARF_SETI) | {ch for s in metin["hepsi"] for ch in s if ch.isprintable()})))
    return f"""<!doctype html>
<html lang="tr">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width={veri['genislik']}, height={veri['yukseklik']}" />
<title>3D yayın tekrarı</title>
<script>
  // Kurulum bitene kadar HyperFrames ilk kareyi beklesin (three.js modülü aşağıda yüklenir).
  window.__hf = window.__hf || {{}};
  window.__hf.buildReady = window.__hf.buildReady || {{}};
  window.__hf.buildReady["tekrar3d"] = new Promise(function (res, rej) {{
    window.__tekrar3dHazir = res;
    window.__tekrar3dHata = rej;
  }});
</script>
<script src="assets/gsap.min.js"></script>
<style>
  {fontlar}
  :root {{ --vurgu: {VURGU}; --koyu: #0B1114; --acik: #F2F5F7; --cam: rgba(11, 17, 20, 0.80); }}
  html, body {{ width: 1920px; height: 1080px; margin: 0; padding: 0; overflow: hidden; background: #0B1114; }}
  #root {{ position: relative; width: 1920px; height: 1080px; overflow: hidden; background: #0B1114; font-family: "Inter", "Segoe UI", sans-serif; }}
  #sahne {{ position: absolute; left: 0; top: 0; width: 1920px; height: 1080px; display: block; }}
  #flas {{ position: absolute; left: 0; top: 0; width: 1920px; height: 1080px; background: #FFFFFF; opacity: 0; pointer-events: none; }}
  #ust {{ position: absolute; left: 72px; top: 60px; opacity: 0; }}
  #ust .ust-satir {{ font-family: "JetBrains Mono", monospace; font-weight: 700; font-size: 22px; letter-spacing: 0.14em; color: var(--vurgu); }}
  #ust .skor-satir {{ margin-top: 10px; display: flex; align-items: center; gap: 14px; background: var(--cam); border-radius: 10px; padding: 10px 18px; border: 1px solid rgba(255,255,255,0.10); }}
  #ust .tk {{ font-weight: 800; font-size: 30px; padding: 2px 10px; border-radius: 6px; }}
  #ust .tk.ev {{ {rozet_css(veri['takimlar']['home'])} }}
  #ust .tk.dep {{ {rozet_css(veri['takimlar']['away'])} }}
  #ust .skor {{ position: relative; width: 92px; height: 40px; font-weight: 800; font-size: 34px; color: var(--acik); }}
  #ust .skor span {{ position: absolute; left: 0; top: 0; width: 92px; text-align: center; line-height: 40px; }}
  #skor-sonra {{ opacity: 0; }}
  #temsili {{ position: absolute; left: 72px; bottom: 60px; opacity: 0; font-family: "JetBrains Mono", monospace; font-size: 19px; font-weight: 700; letter-spacing: 0.06em; color: var(--acik); background: var(--cam); border-left: 4px solid var(--vurgu); padding: 10px 16px; border-radius: 4px; }}
  #temsili b {{ color: var(--vurgu); }}
  .lbl {{ position: absolute; left: 0; top: 0; opacity: 0; transform: translate(-50%, calc(-100% - 8px)); display: flex; flex-direction: column; align-items: center; pointer-events: none; }}
  .lbl span {{ font-weight: 800; font-size: 26px; color: var(--koyu); background: var(--acik); padding: 5px 14px; border-radius: 6px; white-space: nowrap; box-shadow: 0 4px 14px rgba(0,0,0,0.35); }}
  .lbl.ana span {{ background: var(--vurgu); }}
  .lbl i {{ display: block; width: 0; height: 0; border-left: 10px solid transparent; border-right: 10px solid transparent; border-top: 12px solid var(--acik); }}
  .lbl.ana i {{ border-top-color: var(--vurgu); }}
  #tekrar-cip {{ position: absolute; right: 72px; top: 60px; opacity: 0; font-family: "JetBrains Mono", monospace; font-weight: 700; font-size: 20px; letter-spacing: 0.14em; color: var(--koyu); background: var(--vurgu); padding: 9px 16px; border-radius: 6px; }}
  #kart {{ position: absolute; right: 72px; bottom: 60px; opacity: 0; width: 470px; background: var(--cam); border-radius: 14px; padding: 22px 26px; border: 1px solid rgba(255,255,255,0.12); color: var(--acik); }}
  #kart .k-ust {{ font-family: "JetBrains Mono", monospace; font-weight: 700; font-size: 20px; letter-spacing: 0.14em; color: var(--vurgu); }}
  #kart .k-ad {{ margin-top: 6px; font-weight: 900; font-size: 52px; line-height: 1.05; }}
  #kart .k-sat {{ margin-top: 10px; font-size: 25px; font-weight: 500; }}
  #kart .k-sat b {{ font-weight: 800; color: var(--vurgu); }}
  #kart .k-kaynak {{ margin-top: 14px; font-family: "JetBrains Mono", monospace; font-size: 15px; color: rgba(242,245,247,0.70); }}
</style>
</head>
<body>
<div id="root" data-composition-id="tekrar3d" data-width="{veri['genislik']}" data-height="{veri['yukseklik']}" data-duration="{SURE:g}" data-fps="30">
  <canvas id="sahne" width="{veri['genislik']}" height="{veri['yukseklik']}"></canvas>

{asist_lbl}  <div id="lbl-golcu" class="lbl ana"><span>{e(metin['golcu'])}</span><i></i></div>

  <div id="ust">
    <div class="ust-satir">{e(metin['ust'])}</div>
    <div class="skor-satir">
      <span class="tk ev">{e(tk['home'])}</span>
      <span class="skor"><span id="skor-once">{e(metin['skor_once'])}</span><span id="skor-sonra">{e(metin['skor_sonra'])}</span></span>
      <span class="tk dep">{e(tk['away'])}</span>
    </div>
  </div>

  <div id="temsili"><b>TEMSİLİ CANLANDIRMA</b> · {e(metin['temsili'])}</div>

  <div id="tekrar-cip">TERS AÇI · YAVAŞ ÇEKİM</div>

  <div id="kart">
    <div class="k-ust">{e(metin['kart_ust'])}</div>
    <div class="k-ad">{e(metin['golcu'])}</div>
    <div class="k-sat">{metin['kart_satir']}</div>
    <div class="k-kaynak">Kaynak: {e(metin['kaynak'])}</div>
  </div>

  <div id="flas"></div>
  <div aria-hidden="true" style="position:absolute;left:0;top:0;width:1px;height:1px;overflow:hidden;opacity:0;pointer-events:none"><span style="font-family:'JetBrains Mono',monospace;font-weight:700">{harfler}</span><span style="font-family:'Inter',sans-serif;font-weight:800">{harfler}</span></div>
</div>

<script type="application/json" id="tekrar3d-veri">{script_json(veri)}</script>
<script>
  // Yazı katmanı: tek GSAP zaman çizelgesi. 3D sahne tekrar3d.js içinde hf-seek ile çizilir.
  (function () {{
    const tl = gsap.timeline({{ paused: true }});
    tl.fromTo("#ust", {{ opacity: 0, y: -14 }}, {{ opacity: 1, y: 0, duration: 0.5, ease: "power2.out" }}, 0.2);
    tl.fromTo("#temsili", {{ opacity: 0, x: -16 }}, {{ opacity: 1, x: 0, duration: 0.5, ease: "power2.out" }}, 0.45);
    tl.fromTo("#kart", {{ opacity: 0, y: 34 }}, {{ opacity: 1, y: 0, duration: 0.6, ease: "power3.out" }}, 9.05);
    window.__timelines = window.__timelines || {{}};
    window.__timelines["tekrar3d"] = tl;
  }})();
</script>
<script type="module" src="assets/tekrar3d.js"></script>
</body>
</html>
"""


def main():
    ap = argparse.ArgumentParser(description="Maç dosyasından tek sahnelik 3D yayın tekrarı kurar.")
    ap.add_argument("mac_verisi")
    ap.add_argument("-o", "--out", required=True, help="çıktı klasörü (içine hf/ yazılır)")
    ap.add_argument("--kirilma", help="kirilma_ani.py çıktısı; adayın tekrar önerisi kullanılır")
    ap.add_argument("--aday", type=int, default=1, help="--kirilma dosyasındaki aday sırası (varsayılan 1)")
    ap.add_argument("--dakika", type=int, help="golün dakikası (--kirilma yerine)")
    ap.add_argument("--oyuncu", help="aynı dakikada birden çok gol varsa golcü")
    args = ap.parse_args()

    data = json.loads(Path(args.mac_verisi).read_text(encoding="utf-8"))
    mac = Mac(data)
    g, sut = gol_sec(mac, args)
    olay = g["olay"]
    side_a = olay["team"]
    side_d = "away" if side_a == "home" else "home"
    slotlar = json.loads((TPL_DIR / "formations.json").read_text(encoding="utf-8")).get("slot_defaults", {})
    t_gol = an(olay)
    A = sahadakiler(data, mac, side_a, t_gol, slotlar)
    D = sahadakiler(data, mac, side_d, t_gol, slotlar)
    if len(A) < 7 or len(D) < 7:
        sys.exit("HATA: gol anındaki kadro kurulamadı (lineups eksik).")

    gy = sut.get("goal_y") if is_num(sut.get("goal_y")) else 50.0
    gz = sut.get("goal_z") if is_num(sut.get("goal_z")) else 15.0
    oyuncular, pas, bilgi, asist_sahada = koreografi(A, D, side_a, side_d, olay.get("player"), olay.get("assist"),
                                                     sut, gy)
    kafa = "head" in str(sut.get("body_part") or "").lower()
    ayak_golcu = 1 if "left" in str(sut.get("body_part") or "").lower() else 0
    asistci = next((o for o in oyuncular if o["rol"] == "asistci"), None)
    ayak_asist = 1
    if asistci:
        o_v = asistci["y"][1][2]
        ayak_asist = 1 if o_v < 50 else 0     # kanattan ortada içteki değil dıştaki ayak: sol kanatta sol

    teams = data.get("teams") or {}

    def takim(side):
        t = teams.get(side) or {}
        renk = t.get("color") or ("#D4FF2A" if side == "home" else "#4DA6FF")
        renk2 = t.get("color2") or "#1E293B"
        return {"renk": renk, "renk2": renk2, "desen": t.get("pattern") or "solid", "sort": renk2, "corap": renk}

    takimlar = {"home": takim("home"), "away": takim("away")}
    seyirci = ["#2b3a45", "#3a4a56", "#e9edf0", "#56636d"] + [takimlar[s][k] for s in ("home", "away") for k in ("renk", "renk2")]
    veri = {
        "surum": "1.6", "genislik": 1920, "yukseklik": 1080, "sure": SURE, "olcek": 1.15, "tohum": 1913,
        "zaman": ZAMAN, "takimlar": takimlar, "kaleci_renk": KALECI_RENK, "seyirci_renkleri": seyirci,
        "vurgu": VURGU,
        "oyuncular": [{k: o[k] for k in ("id", "t", "no", "k", "y")} for o in oyuncular],
        "golcu": next(o["id"] for o in oyuncular if o["rol"] == "golcu"),
        "asistci": asistci["id"] if asistci else None,
        "ayak": {"golcu": ayak_golcu, "asistci": ayak_asist},
        "kafa": kafa,
        "sut": {"u": sut["pos"][0], "v": sut["pos"][1]},
        "hedef": {"goal_y": gy, "goal_z": gz},
        "pas": pas,
        "kamera": kamera_anahtarlari(oyuncular, sut, bool(asistci)),
    }

    sk_once = f"{g['once'][0]}–{g['once'][1]}"
    sk_sonra = f"{g['sonra'][0]}–{g['sonra'][1]}"
    dk = dk_yaz(olay).rstrip("'")
    kaynakli = ["şut noktası"]
    if is_num(sut.get("goal_y")):
        kaynakli.append("kale izdüşümü")
    kaynakli.append("dakika")
    if asist_sahada:
        kaynakli.append("asist")
    if is_num(sut.get("xg")):
        kaynakli.append("xG")
    temsili = (", ".join(kaynakli[:-1]) + " ve " + kaynakli[-1] if len(kaynakli) > 1 else kaynakli[0]) + " kaynaklı"
    parcalar = []
    if olay.get("assist"):
        parcalar.append(f"Asist <b>{html.escape(olay['assist'])}</b>")
    if is_num(sut.get("xg")):
        parcalar.append(f"xG <b>{fmt_tr(sut['xg'], 2)}</b>")
    kaynak = mac.kaynak or "KAYNAK YOK"
    metin = {
        "ust": f"3D TEKRAR · KIRILMA ANI · {dk}. DAKİKA" if args.kirilma else f"3D TEKRAR · {dk}. DAKİKA",
        "takimlar": {s: (teams.get(s) or {}).get("short") or mac.ad[s][:3].upper() for s in ("home", "away")},
        "skor_once": sk_once, "skor_sonra": sk_sonra,
        "golcu": olay.get("player") or "",
        "asistci": asist_sahada,
        "temsili": temsili,
        "kart_ust": f"GOL · {dk_yaz(olay)}",
        "kart_satir": " · ".join(parcalar),
        "kaynak": kaynak,
    }
    metin["hepsi"] = [v for v in metin.values() if isinstance(v, str)] + list(metin["takimlar"].values()) + \
        [metin["asistci"] or "", "TEMSİLİ CANLANDIRMA", "TERS AÇI · YAVAŞ ÇEKİM", "Asist xG Kaynak:"]

    out = Path(args.out)
    hf = out / "hf"
    assets = hf / "assets"
    assets.mkdir(parents=True, exist_ok=True)
    for ad in ("tekrar3d.js", "three.module.js", "three.core.js", "three_LICENSE.txt"):
        shutil.copy2(TPL_DIR / "tekrar3d" / ad, assets / ad)
    shutil.copy2(TPL_DIR / "gsap.min.js", assets / "gsap.min.js")
    fk = yazi_tipi_klasoru()
    if fk:
        for ad in ("Inter.ttf", "JetBrainsMono.ttf"):
            shutil.copy2(fk / ad, assets / ad)
    else:
        print("UYARI: yerel Inter/JetBrains Mono bulunamadı; sistem yazı tipi kullanılacak.")
    (hf / "index.html").write_text(sayfa(veri, metin, bool(fk)), encoding="utf-8")

    kayit = {"kaynak": kaynak, "gol": {"dakika": dk_yaz(olay), "golcu": olay.get("player"), "asist": olay.get("assist"),
                                       "skor": f"{sk_once} → {sk_sonra}", "sut": sut},
             "kaynakli": kaynakli, "temsili": ["oyuncu yerleri ve koşuları", f"pasın yolu ({bilgi['pas_turu']})",
                                                "kaleci renkleri"],
             "koreografi": bilgi, "sahne": veri}
    (out / "tekrar3d_sahne.json").write_text(json.dumps(kayit, ensure_ascii=False, indent=2), encoding="utf-8")

    print(f"3D tekrar: {dk_yaz(olay)} {olay.get('player')} ({mac.ad[side_a]}), skor {sk_once} → {sk_sonra}")
    print(f"  asist: {asist_sahada or 'yok'} · pas: {bilgi['pas_turu']} · sahadaki oyuncu: {len(A)} + {len(D)}")
    print(f"  yazıldı: {hf / 'index.html'}")
    print(f"  kontrol: python {SCRIPT_DIR / 'render_al.py'} {out} --snapshots 1,4.4,5.6,6.6,8.4,10.5")


if __name__ == "__main__":
    main()
