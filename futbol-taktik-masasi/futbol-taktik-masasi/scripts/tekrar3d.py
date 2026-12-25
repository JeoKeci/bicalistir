#!/usr/bin/env python3
"""mac_verisi.json -> tek sahnelik 3D yayin tekrari (HyperFrames projesi).

Kullanim:
  python tekrar3d.py <mac_verisi.json> --kirilma <kirilma_adaylari.json> -o <proje>/tekrar3d
  python tekrar3d.py <mac_verisi.json> --dakika 46 [--oyuncu "V. Muriqi"] -o <proje>/tekrar3d
  ardindan: python render_al.py <proje>/tekrar3d --snapshots <komutun yazdigi saniyeler>
            python render_al.py <proje>/tekrar3d --render

Cikti: <out>/hf/index.html (+ assets/), <out>/tekrar3d_sahne.json (koreografi, kontrol icin).

Ilkeler:
  - Kaynakli olanlar: golun dakikasi, golcu, asist, sut noktasi, kale izdusumu (goal_y, goal_z), xG,
    skor, kadro ve forma numaralari, o dakikadaki oyuncu degisiklikleri. Mac dosyasinda golun pas zinciri
    (events[].sequence) varsa topun golcuye geldigi yer de kaynaktandir. Ekrandaki karttaki her sayi mac
    dosyasinda birebir durur.
  - Kaynaga yakin: kaleci sut aninda kaynaktaki yerinde durur; top icinden gececekse yana kaydirilir
    (en cok 2-3 metre). Bu yuzden ekranda kaynakli diye yazilmaz.
  - Temsili olanlar: oteki oyuncularin yerleri ve kosulari, topun havadaki yolu, kaleci renkleri. Ekranda
    surekli "TEMSILI CANLANDIRMA" yazar.
  - Penalti, korner, direkt serbest vurus ve kendi kalesine gol kendi dizilisiyle kurulur.
  - Yalniz gol olan sutler icin. Mac yayini goruntusu, logo ve oyuncu fotografi kullanilmaz.
"""

import argparse
import html
import itertools
import json
import math
import re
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
from mac_verisi_dogrula import kendi_kalesine, kendi_kalesine_sut, mac_oku  # noqa: E402
from derle import HARF_SETI, script_json  # noqa: E402

# varis: en erken şut anı, don: donmuş karenin süresi. Öbür saniyeleri zamanlama() mesafelerden hesaplar.
ZAMAN = {"varis": 4.95, "don": 1.45, "tekrar_on": 0.5, "tekrar_hiz": 0.5}
OLCEK = 1.15         # figür ölçeği (okunabilirlik için hafif büyük)
AYRIM_M = 2.1        # iki oyuncu arasindaki en kisa mesafe (metre)
KORIDOR_M = 1.5      # pas cizgisine en yakin mesafe (metre)
KALECI_RENKLERI = ["#1FA35C", "#F28C28", "#7B4FD6", "#19B5D8", "#E0488B", "#C9D1D6"]
VURGU = "#FFD542"


def u2x(u):
    return (u / 100 - 0.5) * 105


def kale_y(gz):
    """goal_z (üst direğin yüzdesi) -> top merkezinin yüksekliği, metre. Top çerçevenin içinde kalır."""
    return round(min(max(gz / 100 * 2.44, 0.11), 2.3), 3)


def kale_yan(gy):
    """goal_y -> top merkezinin kale ortasına uzaklığı, metre. Top direklerin içinde kalır."""
    return round(min(max(v2z(gy), -3.5), 3.5), 3)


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

def dakika_coz(s):
    """"46" -> (46, None), "90+5'" -> (90, 5). None: uzatma dakikası söylenmedi."""
    m = re.fullmatch(r"(\d+)(?:\+(\d+))?'?", str(s).strip())
    if not m:
        sys.exit(f"HATA: dakika anlaşılmadı: {s} (örnek 46 ya da 90+5)")
    return int(m[1]), int(m[2]) if m[2] else None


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
        dakika, ek = dakika_coz(oner["dakika"])     # golün dakikası; şut kaydında bir farklı olabilir
        oyuncu = oner.get("oyuncu")
    else:
        if args.dakika is None:
            sys.exit("HATA: --kirilma ya da --dakika gerekli.")
        (dakika, ek), oyuncu = dakika_coz(args.dakika), args.oyuncu
    secenek = [g for g in akis if g["olay"].get("minute") == dakika
               and (ek is None or (g["olay"].get("added") or 0) == ek)
               and (not oyuncu or g["olay"].get("player") == oyuncu)]
    if len(secenek) != 1:
        goller = ", ".join(f"{dk_yaz(g['olay'])} {g['olay'].get('player') or '?'}" for g in akis) or "yok"
        kim = f"{dakika}{f'+{ek}' if ek else ''}. dakikada{f' {oyuncu} adına' if oyuncu else ''}"
        sys.exit(f"HATA: {kim} {'birden çok gol var; golcüyü ya da uzatma dakikasını da yaz' if secenek else 'gol yok'}. "
                 f"Maçın golleri: {goller}")
    g = secenek[0]
    sut = mac.golun_sutu(g["olay"])
    if not sut or not (isinstance(sut.get("pos"), list) and len(sut["pos"]) == 2):
        sys.exit("HATA: golün şut kaydı ya da şut noktası (shots[].pos) yok; 3D tekrar kaynaksız kurulmaz.")
    return g, sut


def golden_once(mac, e, gol):
    """e olayı golden önce mi? Aynı dakikadakilerde maç dosyasındaki sıra geçerlidir; golü atan ve asisti yapan
    her durumda gol anında sahadadır (dosya elle yazıldıysa sıra yanlış olabilir)."""
    if an(e) != an(gol):
        return an(e) < an(gol)
    kilit = {gol.get("player"), gol.get("assist")} - {None}
    if e.get("type") == "substitution" and e.get("player") in kilit:
        return True
    if kilit & {e.get("player"), e.get("out")}:
        return False
    return next(x is e for x in mac.events if x is e or x is gol)


def sahadakiler(data, mac, side, gol, slotlar):
    """Gol anında sahadaki 11 (ya da daha az) oyuncu: ilk 11 + golden önceki değişiklikler - kırmızı kartlar."""
    kadro = [p for p in ((data.get("lineups") or {}).get(side) or []) if isinstance(p, dict)]
    adla = {p.get("name"): p for p in kadro}
    saha = [dict(p) for p in kadro if p.get("starter")][:11]
    for e in sorted((e for e in mac.events if e.get("team") == side), key=an):
        if e is gol or not golden_once(mac, e, gol):
            continue
        if e.get("type") == "substitution":
            cik = next((p for p in saha if p.get("name") == e.get("out")), None)
            gir = dict(adla.get(e.get("player")) or {"name": e.get("player"), "number": e.get("number")})
            if cik:
                gir["slot"] = gir.get("slot") or cik.get("slot")
                gir["position"] = gir.get("position") or cik.get("position")
                saha[saha.index(cik)] = gir
        elif e.get("type") == "card" and re.search("red|kırmızı", str(e.get("detail")), re.I):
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


# ---------------- atağın başlangıcı (kaynaktan) ----------------

PENALTI = (89.43, 50.0)      # sahnede çizili penaltı noktası (kale çizgisine 11 m)
TASIMA_M = 2.0               # pas şut noktasına bundan yakın bittiyse golcü topu sürmez, gelişine vurur
KOSU = 6.5                   # golcünün topla koşu hızı, m/sn
UCUS = {"korner": 20, "orta": 18, "pas": 15, "seken top": 12}   # topun hızı, m/sn (uzun topta artar)


def metre(a, b):
    return math.hypot(u2x(a[0]) - u2x(b[0]), v2z(a[1]) - v2z(b[1]))


def kisitla(x, a, b):
    return max(a, min(b, x))


def uv_mi(p):
    return isinstance(p, list) and len(p) == 2 and all(is_num(x) for x in p)


def temsili_cikis(p, su):
    """Pasın çıkışı kaynakta yoksa: kanattaki oyuncu çizgiye yakından orta, içerideki oyuncu ara pas."""
    if abs(p["v"] - 50) > 20:
        return "orta", [min(90, max(78, su - 7)), 9 if p["v"] < 50 else 91]
    return "pas", [max(55, su - 20), p["v"]]


def atak_bul(olay, sut, A, kendi):
    """Golcüye top nereden geldi? Kaynak: events[].sequence (pas zinciri) ve shots[].situation.

    tur: penaltı | serbest vuruş | korner | orta | pas | seken top | yok (golcü topu kendi taşır)
    bas: topun çıktığı yer; alim: golcünün topu aldığı yer; kaynakli: bas kaynaktan mı geldi.
    """
    nokta = [float(x) for x in sut["pos"]]
    golcu, asist = olay.get("player"), olay.get("assist")
    kafa = "head" in str(sut.get("body_part") or "").lower()
    durum = str(sut.get("situation") or "").lower().replace("_", "-").replace(" ", "-")
    a = {"tur": "yok", "pasci": None, "bas": None, "alim": nokta, "kaynakli": False, "duran": False,
         "kalabalik": durum in ("corner", "set-piece", "throw-in-set-piece")}
    if str(olay.get("detail") or "").lower() == "penalty" or durum == "penalty":
        return {**a, "tur": "penaltı", "alim": list(PENALTI), "duran": True, "kalabalik": False}

    sahada = {p["ad"]: p for p in A if kendi or p["ad"] != golcu}
    zincir = [z for z in olay.get("sequence") or [] if isinstance(z, dict) and z.get("event") != "goal"]
    aday = [i for i, z in enumerate(zincir) if z.get("player") in sahada and uv_mi(z.get("from"))]
    # Son dokunan takım arkadaşı; resmi asisti yapan zincirde varsa onun pası
    asistin = [i for i in aday if zincir[i]["player"] == asist]
    sec = asistin[-1] if asistin else (aday[-1] if aday else None)
    if sec is not None and not asistin and any(z.get("player") not in (golcu, zincir[sec]["player"]) for z in zincir[sec + 1:]):
        sec = None      # araya rakip girmiş: top bu pastan gelmedi
    if sec is not None and not asistin and asist in sahada:
        sec = None      # asisti yapanın dokunuşu zincirde yazılmamış: son pası o verdi, yeri bilinmiyor
    if sec is not None:
        z = zincir[sec]
        bas = [float(x) for x in z["from"]]
        sonra = next((y["from"] for y in zincir[sec + 1:] if y.get("player") == golcu and uv_mi(y.get("from"))), None)
        a.update(pasci=z["player"], bas=bas, kaynakli=True,
                 alim=[float(x) for x in (z["to"] if uv_mi(z.get("to")) else sonra or nokta)])
        if z.get("event") in ("cross", "pass", "throw-in"):
            kose = bas[0] >= 98.5 and not 2 < bas[1] < 98
            a["tur"] = "korner" if kose else ("orta" if z["event"] == "cross" else "pas")
            a["duran"] = kose or (durum == "set-piece" and sec == 0)
            a["kalabalik"] = a["kalabalik"] or kose
        else:
            a["tur"] = "seken top"
    elif durum == "free-kick":
        return {**a, "tur": "serbest vuruş", "duran": True}
    else:
        # Zincir yok ya da topu kimin verdiği belli değil. Asist, kafa golü ve kendi kalesine golde top bir
        # yerden gelmek zorunda: o zaman çıkış noktası temsilidir, kaynaklı sayılmaz.
        p = sahada.get(asist)
        if p is None and (kafa or kendi):
            kanat = 15 if nokta[1] < 50 else 85
            p = min((q for q in sahada.values() if not q["kaleci"]), key=lambda q: abs(q["v"] - kanat) - 0.4 * q["su"])
        if p is not None:
            tur, bas = temsili_cikis(p, nokta[0])
            if durum == "corner":
                tur, bas = "korner", [99.5, 0.5 if p["v"] < 50 else 99.5]
            elif tur == "pas":
                bas[1] = lerp(bas[1], nokta[1], 0.5)
            a.update(tur=tur, pasci=p["ad"], bas=bas, duran=tur == "korner")
        else:
            surme = next((z["from"] for z in reversed(zincir) if z.get("player") == golcu and uv_mi(z.get("from"))), None)
            if surme and metre(surme, nokta) > TASIMA_M:
                a["bas"] = [float(x) for x in surme]
    if kafa or kendi or metre(a["alim"], nokta) <= TASIMA_M:
        a["alim"] = nokta
    return a


def zamanlama(a, nokta, gy):
    """Sahnenin saniyeleri. Pasın uçuşu, topu sürme ve şutun kaleye gidişi gerçek mesafeye göre sürer;
    uzun ataklarda şut anı (varis) ve sahne o kadar uzar. Kısa atakta sahne 11 saniyedir."""
    Z = dict(ZAMAN)
    tasima = metre(a["alim"], nokta)
    tasima_sn = kisitla(tasima / KOSU, 0.3, 6.2) if tasima else 0
    ucus_sn = 0.6
    if a["pasci"]:
        L = metre(a["bas"], a["alim"])
        ucus_sn = kisitla(L / (UCUS[a["tur"]] + kisitla((L - 15) * 0.25, 0, 8)), 0.35, 4)
    en_erken = 3.8 if a["duran"] and not a["pasci"] else Z["varis"]    # penaltı ve serbest vuruşta bekleme kısa
    Z["varis"] = round(max(en_erken, 0.8 + ucus_sn + tasima_sn), 2)
    Z["alim"] = round(Z["varis"] - tasima_sn, 2)
    Z["orta"] = round(Z["alim"] - ucus_sn, 2)
    Z["devam"] = round(Z["varis"] + Z["don"], 2)
    Z["sut_sure"] = round(kisitla(metre(nokta, [100, gy]) / 27, 0.35, 1.7), 2)
    Z["kesme"] = round(Z["devam"] + Z["sut_sure"] + 0.4, 2)
    Z["kart"] = round(Z["kesme"] + (Z["tekrar_on"] + Z["sut_sure"]) / Z["tekrar_hiz"] + 0.2, 2)
    Z["sure"] = round(Z["kart"] + 1.95, 2)
    return Z


# ---------------- koreografi (temsili) ----------------

EGIM = {"lin": lambda x: x, "io": lambda x: x * x * (3 - 2 * x), "in": lambda x: x * x, "out": lambda x: 1 - (1 - x) ** 2}


def yol_konum(yol, g):
    """Yolun g saniyesindeki yeri (metre); tekrar3d.js'teki yolKonum ile aynı hesap."""
    if g <= yol[0][0]:
        return u2x(yol[0][1]), v2z(yol[0][2])
    for a, b in zip(yol, yol[1:]):
        if g <= b[0]:
            f = EGIM[b[3] if len(b) > 3 else "io"]((g - a[0]) / (b[0] - a[0]))
            return lerp(u2x(a[1]), u2x(b[1]), f), lerp(v2z(a[2]), v2z(b[2]), f)
    return u2x(yol[-1][1]), v2z(yol[-1][2])


def top_egrisi(o, h, pas, y_son, n=12):
    """tekrar3d.js'teki kavisli pas eğrisinin örnekleri: (oran, x, z, yükseklik), metre."""
    ox, oz, ex, ez = u2x(o[0]), v2z(o[1]), u2x(h[0]), v2z(h[1])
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
        k0, k1, k2 = (1 - f) ** 2, 2 * (1 - f) * f, f * f
        out.append((f, k0 * ox + k1 * cx + k2 * ex, k0 * oz + k1 * cz + k2 * ez, k0 * 0.14 + k1 * pas["yukseklik"] + k2 * y_son))
    return out


def geride(p, hedef, m):
    """p noktasının, hedefe göre m metre gerisi (uv)."""
    L = metre(p, hedef) or 1.0
    dx, dz = (u2x(p[0]) - u2x(hedef[0])) / L, (v2z(p[1]) - v2z(hedef[1])) / L
    return [x2u(u2x(p[0]) + dx * m), z2v(v2z(p[1]) + dz * m)]


def pasci_yolu(a, Z, nokta, gy):
    """Topu verenin yolu: ayağı pas anında topun kaynaktaki yerindedir; duran topta vuruşa kadar bekler."""
    o, O = a["bas"], Z["orta"]
    ic = 1 if o[1] < 50 else -1           # kanattan sahanın içine doğru
    if a["duran"]:
        gel = [o[0] - 2.9, o[1] + 1.6 * ic] if a["tur"] == "korner" else geride(o, a["alim"], 3.6)
        gel = list(sinirla(*gel))
        ayak = geride(o, [2 * o[0] - gel[0], 2 * o[1] - gel[1]], 0.75)
        return [[0, *gel], [max(0.1, O - 0.8), *gel, "lin"], [O, *sinirla(*ayak), "in"],
                [O + 1.4, *sinirla(o[0] - 3, o[1] + 5 * ic), "out"]]
    kos = kisitla(3.7 * O, 2.5, 6 if a["tur"] == "seken top" else 17)   # metre
    yan = 2 * ic if a["tur"] == "orta" else 0
    son = [o[0] + kisitla(metre(o, a["alim"]) * 0.3, 0.6, 3.5), o[1] + 1.5 * yan]
    if o[0] > nokta[0]:                   # golcünün önünde kaldıysa şutun yolundan çekilir
        cizgi_v = lerp(nokta[1], gy, (o[0] - nokta[0]) / (100 - nokta[0]))
        if abs(o[1] - cizgi_v) < 4:
            son = [o[0] + 0.6, o[1] + (5 if o[1] >= cizgi_v else -5)]
    return [[0, *sinirla(o[0] - kos / 1.05, o[1] + yan)], [O, *sinirla(o[0] - 0.85, o[1] + yan * 0.05), "lin"],
            [O + 1.4, *sinirla(*son), "out"]]


def golcu_yolu(a, Z, nokta, kendi, golcu):
    """Golcünün yolu: topu aldığı yere koşar, gerekiyorsa sürer, şut noktasında vurur."""
    su, sv = nokta
    V, T, O = Z["varis"], Z["alim"], Z["orta"]
    ucu = V + 1.3
    if a["tur"] in ("penaltı", "serbest vuruş"):
        gel = geride(nokta, [100, 50], 4.6 if a["tur"] == "penaltı" else 3.8)
        gel[1] += 3.0 if sv >= 50 else -3.0
        ayak = geride(nokta, [2 * su - gel[0], 2 * sv - gel[1]], 0.45)
        return [[0, *sinirla(*gel)], [V - 1.2, *sinirla(*gel), "lin"], [V, *sinirla(*ayak), "in"],
                [ucu, *sinirla(su + 2.2, sv), "out"]]
    if kendi and golcu["kaleci"]:
        return [[0, 98.4, 50], [O, 98.6, round(kisitla(sv, 45, 55), 2), "io"],
                [V, *sinirla(su, sv), "io"], [ucu, *sinirla(su + 0.8, sv), "out"]]
    al_u, al_v = a["alim"]
    if a["pasci"]:
        g_v = al_v + kisitla((al_v - a["bas"][1]) * (0.08 if a["kalabalik"] else 0.15), -6, 6)
    else:
        g_v = al_v + (4 if al_v < 50 else -4)
    son = [ucu, *sinirla(su + kisitla((97.5 - su) * 0.6, 0.3, 1.8), sv + kisitla((sv - g_v) * 0.5, -2.5, 2.5)), "out"]
    if kendi:
        return [[0, *sinirla(su - 9, sv + (4 if sv < 50 else -4))], [V, *sinirla(su, sv), "io"], son]
    if not a["pasci"]:                    # topu baştan beri golcü sürüyor
        if a["bas"]:
            f = min(1, V * KOSU / metre(a["bas"], nokta))
            return [[0, *sinirla(lerp(su, a["bas"][0], f), lerp(sv, a["bas"][1], f))], [V, *sinirla(su, sv), "lin"], son]
        if a["kalabalik"]:
            return [[0, *sinirla(su - 7.5, g_v)], [V, *sinirla(su, sv), "io"], son]
    if a["pasci"] and a["kalabalik"]:     # kalabalık ceza sahası: bekler, top kalkınca koşar
        kalk = kisitla(O + 0.1, 0.2, max(0.2, T - 0.45))
        kos = kisitla(3.9 * (T - kalk), 1.2, 7.5)
        yol = [[0, *sinirla(al_u - kos, g_v)], [kalk, *sinirla(al_u - kos + 0.3, g_v), "io"]]
    else:
        d_u = max(3.0, 16.4 * T / 4.95)
        g_u = max(min(52, al_u - 3), al_u - d_u)
        yol = [[0, *sinirla(g_u, g_v)], [round(T * 0.445, 2), *sinirla(lerp(g_u, al_u, 0.366), g_v), "lin"]]
    yol.append([T, *sinirla(al_u, al_v), "in"])
    if T < V:                             # topu alıp şut noktasına sürer
        yol.append([V, *sinirla(su, sv), "lin"])
    return yol + [son]


def kaleci_yolu(a, Z, nokta, gy, y_top, y_gol, yer):
    """Savunan kaleci. Şut anındaki yeri kaynakta varsa oradadır. Şuta geç kalır: top yanından geçer."""
    V, (su, sv) = Z["varis"], nokta
    top_v = a["bas"][1] if a["bas"] else sv
    v0 = kisitla(50 + (top_v - 50) * 0.08, 46, 54)
    if yer:
        k_u, k_v = yer
    elif a["tur"] == "serbest vuruş":
        k_u, k_v = 98.9, 50 + (2.4 if sv < 50 else -2.4)            # barajın kapatmadığı köşe
    elif a["tur"] == "penaltı":
        k_u, k_v = 99.4, 50.0
    else:
        k_u, k_v = 98.4, kisitla(50 + (sv - 50) * 0.35, 44, 56)
    # Metre cinsinden: K kaleci, P top, G kaledeki nokta; en: şut çizgisinin birim normali
    K, P, G = ([u2x(q[0]), v2z(q[1])] for q in (sinirla(k_u, k_v), nokta, (100, gy)))
    L = math.dist(P, G)
    en = [(G[1] - P[1]) / L, -(G[0] - P[0]) / L]
    boyuna = ((K[0] - P[0]) * (G[0] - P[0]) + (K[1] - P[1]) * (G[1] - P[1])) / L
    ara = (K[0] - P[0]) * en[0] + (K[1] - P[1]) * en[1]
    yon = 1 if ara > 0 or (ara == 0 and (50 - sv) * en[1] >= 0) else -1
    uzan = 0
    if boyuna > 0 and lerp(y_top, y_gol, min(1, boyuna / L)) < 2.3:
        # Top yanından geçerken arada en az 0,8 m kalır; üstünden aşan topta gerekmez
        ek = max(0, 0.8 - abs(ara)) * yon
        if K[0] + en[0] * ek > u2x(99.2):   # kale çizgisinin gerisine itilmesin: topun öbür yanına
            ek, yon = -(0.8 + abs(ara)) * yon, -yon
        K = [K[0] + en[0] * ek, K[1] + en[1] * ek]
        uzan = -min(max(abs(ara), 0.8) - 0.7, abs(ara) * 0.35) * yon
    d = math.dist(K, P)
    if d < 1.2:                             # golcüyle burun buruna: üst üste binmesinler
        K = [P[0] + (K[0] - P[0]) * 1.2 / max(d, 0.01), P[1] + (K[1] - P[1]) * 1.2 / max(d, 0.01)]
    uv = lambda f: sinirla(x2u(K[0] + en[0] * uzan * f), z2v(K[1] + en[1] * uzan * f))  # noqa: E731
    bas = [99.4, 50] if a["tur"] == "penaltı" else [98.6 if k_u > 96 else 97, v0]
    yol_m = metre(bas, uv(0))
    if yol_m > 3.4 * V:
        bas = [lerp(uv(0)[i], bas[i], 3.4 * V / yol_m) for i in (0, 1)]
    cik = round(max(0, V - max(1.1, yol_m / 3.4)), 2)
    return [[0, *sinirla(*bas)]] + ([[cik, *sinirla(*bas), "lin"]] if cik > 0.05 else []) + \
        [[V, *uv(0), "io"], [V + Z["sut_sure"], *uv(1), "lin"], [V + Z["sut_sure"] + 1.1, *uv(2), "out"]]


def sirala(takim):
    """Ceza sahasına girme önceliği: hücumcular, stoperler, orta saha, bekler."""
    def oncelik(p):
        kanat = abs(p["v"] - 50) > 25
        return {"att": 0, "def": 3 if kanat else 1, "mid": 2}.get(p["grup"], 4), -p["su"]
    return sorted(takim, key=oncelik)


def savunma_sirasi(takim):
    return sorted(takim, key=lambda p: ({"def": 0, "mid": 1, "att": 2}[p["grup"]], p["su"]))


def yerlesim_acik(A, D, nokta, top0, top_v):
    """Akan oyun: hücum eden takım ileri, savunan kendi ceza sahası önünde. Uzun atakta iki takım da topla
    birlikte geriden başlar, kaleye doğru koşar. top0: topun ilk andaki u değeri."""
    geri = kisitla((72 - top0) * 0.6, 0, 28)
    for p in A:
        u0 = 46 + p["su"] * 0.5 + (8 if p["grup"] == "def" and abs(p["v"] - 50) > 25 else 0)
        v0 = 50 + (p["v"] - 50) * 0.9
        u1 = min(95 if p["grup"] == "att" else 88, u0 + {"def": 4, "mid": 6, "att": 8}[p["grup"]])
        yield p, [u0 - geri, v0], [u1, v0 + (50 - v0) * (0.15 if p["grup"] == "att" else 0.05)]
    for p in D:
        u0 = 100 - (5 + p["su"] * 0.4)
        v0 = 50 + ((100 - p["v"]) - 50) * 0.8 + (top_v - 50) * 0.15
        u1 = min(96, u0 + {"def": 3, "mid": 5, "att": 4}[p["grup"]])
        yield p, [u0 - geri, v0], [u1, v0 + (nokta[1] - v0) * (0.25 if p["grup"] == "def" else 0.1)]


def yerlesim_korner(A, D, nokta, y):
    """Korner ve devamı: iki takım da ceza sahasında. y: topun geldiği taraf (1 ya da -1)."""
    A_YER = [(92.4, 5), (91.0, 0), (89.6, -5.5), (88.0, 4), (86.6, -11), (79.5, 2), (77.0, -17), (58.0, 12), (57.0, -12), (52.0, 0)]
    D_YER = [(98.2, 6), (95.3, 5), (95.0, 0.5), (95.2, -4), (92.6, 2.5), (91.4, -2.8), (90.4, -8.5), (87.6, 7), (81.5, -3), (63.0, 4)]
    for p, (u, dv) in zip(sirala(A), A_YER):
        yield p, [u, 50 + dv * y], [u + (2.6 if u > 84 else 1.5), 50 + dv * y * (0.75 if u > 84 else 1)]
    for p, (u, dv) in zip(savunma_sirasi(D), D_YER):
        yield p, [u, 50 + dv * y], [u + (-0.7 if u > 94 else 1.2 if u > 84 else 3), 50 + dv * y + (nokta[1] - 50 - dv * y) * 0.15]


def yerlesim_hat(A, D, cizgi, y):
    """Serbest vuruş: savunma ceza sahası çizgisinde sıralı, hücumcular aynı hizada; vuruşla kaleye koşarlar."""
    D_YER = [(0, -4), (0, -10), (0, 7), (0.3, -17), (0, 1.5), (0, 12.5), (-5, -2), (-9, 10), (-14, -14), (-24, 4)]
    A_YER = [(-0.7, -7), (-0.7, -13), (-0.7, 4.2), (-0.7, 10), (-7, -6), (-19, 14), (-30, -10), (-34, 8), (-38, 0), (-41, -16)]
    for p, (du, dv) in zip(savunma_sirasi(D), D_YER):
        yield p, [cizgi + du, 50 + dv * y], [cizgi + du + (5.5 if du > -4 else 3), 50 + dv * y * 0.85]
    for p, (du, dv) in zip(sirala(A), A_YER):
        yield p, [cizgi + du, 50 + dv * y], [cizgi + du + (6 if du > -10 else 2), 50 + dv * y * 0.85]


def yerlesim_penalti(A, D):
    """Penaltı: vuran ve kaleci dışında herkes ceza sahasının ve yayın dışında, topun gerisinde."""
    A_YER = [(79.4, 3.4), (82.6, -14.2), (82.6, 19.0), (82.4, -24.0), (82.4, 29.0), (70, -20), (70, 20), (59, -9), (59, 9), (52, 0)]
    D_YER = [(79.4, -3.4), (80.4, 8.6), (80.4, -8.6), (82.6, 14.2), (82.6, -19.0), (82.4, 24.0), (82.4, -29.0), (74, -7), (74, 7), (65, 0)]
    for takim, yerler in ((sirala(A), A_YER), (sirala(D), D_YER)):
        for p, (u, dv) in zip(takim, yerler):
            yield p, [u, 50 + dv], [u + (7 if u > 78 else 4), 50 + dv * 0.86]


def baraj(D, nokta):
    """Direkt serbest vuruşta 9,15 m'deki baraj: (oyuncu, yer) listesi."""
    y = 1 if nokta[1] >= 50 else -1
    kale = [100, 50 + 2.6 * y]                          # yakın direk tarafını kapatır
    L = metre(nokta, kale)
    n = 4 if metre(nokta, [100, 50]) < 26 and abs(nokta[1] - 50) < 24 else 3 if L < 34 else 2
    dx, dz = (u2x(kale[0]) - u2x(nokta[0])) / L, (v2z(kale[1]) - v2z(nokta[1])) / L
    secilen = sorted(D, key=lambda p: ({"mid": 0, "att": 1, "def": 2}[p["grup"]], -p["su"]))[:n]
    return [(p, [x2u(u2x(nokta[0]) + dx * 9.3 - dz * (i - (n - 1) / 2) * 0.72),
                 z2v(v2z(nokta[1]) + dz * 9.3 + dx * (i - (n - 1) / 2) * 0.72)]) for i, p in enumerate(secilen)]


def sut_yayi(nokta, gy, y_gol):
    """Serbest vuruşta top barajın üstünden geçer: ikinci derece eğrinin kontrol yüksekliği ve yan kavisi."""
    t = kisitla(9.3 / metre(nokta, [100, gy]), 0.2, 0.7)
    kontrol = (2.75 - (1 - t) ** 2 * 0.14 - t * t * y_gol) / (2 * t * (1 - t))
    return {"yukseklik": round(max(kontrol, 1.2), 2), "kavis": 1.4 if nokta[1] >= 50 else -1.4}


def ayikla(genel, engeller, anlar, kural):
    """Genel oyuncuları hareket boyunca birbirinden ve engellerden (özel oyuncular, top) ayırır.

    genel: {"b": ilk yer, "s": son yer (metre), "kalk"/"var": koşunun başı ve sonu (sn)}.
    engeller: [(t, x, z, uzaklık, takım ya da None)]. kural: her turda çağrılan ek düzeltme (penaltı alanı, ofsayt)."""
    def oran(q, t):
        return EGIM["io"](kisitla((t - q["kalk"]) / (q["var"] - q["kalk"]), 0, 1))

    def yer(q, t):
        k = oran(q, t)
        return lerp(q["b"][0], q["s"][0], k), lerp(q["b"][1], q["s"][1], k)

    def it(q, t, dx, dz):
        k = oran(q, t)
        n = (1 - k) ** 2 + k * k
        q["b"] = [q["b"][0] + dx * (1 - k) / n, q["b"][1] + dz * (1 - k) / n]
        q["s"] = [q["s"][0] + dx * k / n, q["s"][1] + dz * k / n]

    for _ in range(60):
        oynadi = False
        for t, x, z, sinir, takim in engeller:
            for q in genel:
                if takim and q["t"] != takim:
                    continue
                px, pz = yer(q, t)
                d = math.hypot(px - x, pz - z)
                if d < sinir - 0.02:
                    dx, dz = ((px - x) / d, (pz - z) / d) if d > 1e-6 else (-0.83, 0.55)
                    it(q, t, dx * (sinir - d), dz * (sinir - d))
                    oynadi = True
        for t in anlar:
            for i, q in enumerate(genel):
                for r in genel[i + 1:]:
                    (ax, az), (bx, bz) = yer(q, t), yer(r, t)
                    d = math.hypot(ax - bx, az - bz)
                    if d < AYRIM_M - 0.02:
                        dx, dz = ((ax - bx) / d, (az - bz) / d) if d > 1e-6 else (0.83, 0.55 * (1 if i % 2 else -1))
                        yari = (AYRIM_M - d) / 2
                        it(q, t, dx * yari, dz * yari)
                        it(r, t, -dx * yari, -dz * yari)
                        oynadi = True
        oynadi = kural(yer) or oynadi
        if not oynadi:
            break


def koreografi(A, D, side_a, side_d, olay, sut, gy, gz, kendi=False):
    a = atak_bul(olay, sut, A, kendi)
    kafa = "head" in str(sut.get("body_part") or "").lower()
    nokta = list(PENALTI) if a["tur"] == "penaltı" else [float(x) for x in sut["pos"]]
    su, sv = nokta
    Z = zamanlama(a, nokta, gy)
    V, O, T = Z["varis"], Z["orta"], Z["alim"]
    y_top, y_gol = (1.95 * OLCEK if kafa else 0.14), kale_y(gz)

    golcu = next((p for p in (D if kendi else A) if p["ad"] == olay.get("player")), None)
    if golcu is None:
        sys.exit(f"HATA: golcü {olay.get('player')} gol anında sahadaki kadroda yok (lineups / değişiklikler).")
    pasci = next((p for p in A if a["pasci"] and p["ad"] == a["pasci"] and p is not golcu), None)
    d_gk, a_gk = (next((p for p in takim if p["kaleci"]), None) for takim in (D, A))
    ek = lambda p: "#D" if any(p is q for q in D) else ""  # noqa: E731

    # Özel yollar: golcü, topu veren, kaleciler, baraj
    pas = {"kavis": 0, "geri": 0, "yukseklik": 0}
    ozel = {golcu["ad"] + ek(golcu): golcu_yolu(a, Z, nokta, kendi, golcu)}
    if pasci:
        L = metre(a["bas"], a["alim"])
        pas = {"korner": {"kavis": 3.0, "geri": 0, "yukseklik": round(max(6, L * 0.34), 2)},
               "orta": {"kavis": 1.8, "geri": 1.0, "yukseklik": round(max(0.9, L * 0.2 - 1.6), 2)},
               "pas": {"kavis": 0.6, "geri": 0.3, "yukseklik": 0.25 if L < 28 else round(L * 0.16, 2)},
               "seken top": {"kavis": 0.2, "geri": 0, "yukseklik": 0.5}}[a["tur"]]
        ozel[pasci["ad"]] = pasci_yolu(a, Z, nokta, gy)
    yer = None
    if d_gk and d_gk is not golcu:
        yer = next((z.get("keeper") for z in reversed(olay.get("sequence") or []) if isinstance(z, dict) and uv_mi(z.get("keeper"))), None)
        ozel[d_gk["ad"] + "#D"] = kaleci_yolu(a, Z, nokta, gy, y_top, y_gol, yer)
    if a_gk and a_gk is not golcu and a_gk is not pasci:
        ozel[a_gk["ad"]] = [[0, 14, 50], [V + 1.55, 22, 48, "io"]]
    duvar = baraj([p for p in D if not p["kaleci"] and p is not golcu], nokta) if a["tur"] == "serbest vuruş" else []
    for p, yeri in duvar:
        ozel[p["ad"] + "#D"] = [[0, *sinirla(*yeri)], [V + 1.4, *sinirla(yeri[0] + 0.4, yeri[1]), "io"]]

    # Genel yerleşim: atağın türüne göre. bekle: oyuncuların kıpırdamaya başladığı an
    A_g = [p for p in A if p is not golcu and p is not pasci and p is not a_gk]
    D_g = [p for p in D if p is not golcu and p is not d_gk and not any(p is q for q, _ in duvar)]
    bas = a["bas"] or nokta
    y = 1 if bas[1] >= 50 else -1
    if a["tur"] == "penaltı":
        yerler, bekle, bitis = yerlesim_penalti(A_g, D_g), V, V + 1.9
    elif a["tur"] == "serbest vuruş":
        yerler, bekle, bitis = yerlesim_hat(A_g, D_g, kisitla(su + 9, 87.5, 91), y), V - 0.15, V + 1.7
    elif a["kalabalik"]:
        korner_mi = "corner" in str(sut.get("situation") or "").lower() or bas[0] >= 90 or not pasci
        yerler = yerlesim_korner(A_g, D_g, nokta, y) if korner_mi else yerlesim_hat(A_g, D_g, kisitla(bas[0] + 10, 85, 91.5), y)
        bekle, bitis = max(0, min(O - 0.3, V - 1.6)) if pasci else 0, V + 0.9
    else:
        ilk = ozel[pasci["ad"]][0] if pasci else ozel[golcu["ad"] + ek(golcu)][0]
        yerler, bekle, bitis = yerlesim_acik(A_g, D_g, nokta, ilk[1], bas[1]), 0, V + 1.55
    genel = [{"id": p["ad"] + ek(p), "t": side_d if ek(p) else side_a, "b": [u2x(b[0]), v2z(b[1])], "s": [u2x(s[0]), v2z(s[1])],
              "kalk": bekle, "var": bitis} for p, b, s in yerler]

    # Topun yolu (pas ve şut): alçaktan gittiği yerlerde önünde kimse durmaz
    sut_x, sut_z = u2x(su), v2z(sv)
    top_yolu = []
    if pasci:
        top_yolu = [(lerp(O, T, f), x, z, KORIDOR_M, None) for f, x, z, h in top_egrisi(a["bas"], a["alim"], pas, y_top if T == V else 0.14)
                    if h < 2.3 and 0.05 < f < 0.97]
    if a["tur"] != "serbest vuruş":
        top_yolu += [(V + (1 - math.sqrt(1 - f)) * Z["sut_sure"], lerp(sut_x, 52.5, f), lerp(sut_z, kale_yan(gy), f), uzak, takim)
                     for f in (i / 12 for i in range(1, 13)) if lerp(y_top, y_gol, f) < 2.3 for uzak, takim in ((1.5, None), (2.0, side_a))]

    # Kalecinin görüş çizgisi: akan oyunda şut anında topla kaleci arasında kimse durmaz (kalecinin gözünden çekim)
    gorus = None
    if d_gk and d_gk is not golcu and not a["kalabalik"] and a["tur"] not in ("penaltı", "serbest vuruş"):
        kx, kz = yol_konum(ozel[d_gk["ad"] + "#D"], V)
        gorus = (kx, kz, math.dist((kx, kz), (sut_x, sut_z)))

    # Markajcılar: şut noktasına en yakın iki rakip geç kalarak golcüye yaklaşır. Biri golcünün önündedir
    # (ofsayt görünmesin), öbürü arkadan yetişemez.
    if a["tur"] not in ("penaltı", "serbest vuruş"):
        yan = 1 if bas[1] < 50 or (bas[1] == 50 and sv < 50) else -1
        hedefler = [[sut_x + (0.7 if su < 97 else -2.6), sut_z + 2.1 * yan], [sut_x - 3.4, sut_z - 1.8 * yan]]
        yakin = sorted((q for q in genel if q["t"] == (side_a if kendi else side_d)), key=lambda q: math.dist(q["s"], (sut_x, sut_z)))[:2]
        if len(yakin) == 2 and math.dist(yakin[0]["b"], hedefler[1]) + math.dist(yakin[1]["b"], hedefler[0]) < \
                math.dist(yakin[0]["b"], hedefler[0]) + math.dist(yakin[1]["b"], hedefler[1]):
            yakin.reverse()
        for q, h in zip(yakin, hedefler):
            uzak = math.dist(q["b"], h)
            if uzak > 3.4 * V:              # yetişemeyeceği yerden başlamasın
                q["b"] = [lerp(h[i], q["b"][i], 3.4 * V / uzak) for i in (0, 1)]
            q.update(s=h, kalk=kisitla(V - uzak / 3.4 - 0.2, 0, bekle), var=V, markaj=True)

    # Çakışma çözümü: bütün hareket boyunca örneklenir
    anlar = sorted({round(i * 0.4, 2) for i in range(int(bitis / 0.4) + 2)} | {O, T, V})
    engeller = [(t, *yol_konum(yol, t), AYRIM_M, None) for yol in ozel.values() for t in anlar] + top_yolu
    if a["tur"] == "serbest vuruş":
        engeller += [(t, sut_x, sut_z, 9.6, side_d) for t in anlar if t <= V]

    def kural(yer):
        oynadi = False
        if gorus and gorus[2] > 4.2:
            kx, kz, uzak = gorus
            ex, ez = (kz - sut_z) / uzak, (sut_x - kx) / uzak                # görüş çizgisine dik birim yön
            tx, tz = 52.5 - sut_x, kale_yan(gy) - sut_z                           # topun kaleye yolu; görüş çizgisiyle arasında kalan öbür yana çıkar
            egim = (tx * ex + tz * ez) / max(0.1, (tx * (kx - sut_x) + tz * (kz - sut_z)) / uzak)
            for q in genel:
                for t in (max(0, V - 0.45), V, V + 0.3):
                    px, pz = yer(q, t)
                    boy = ((px - sut_x) * (kx - sut_x) + (pz - sut_z) * (kz - sut_z)) / uzak
                    en = (px - sut_x) * ex + (pz - sut_z) * ez
                    if 2.6 < boy < uzak - 1.4 and abs(en) < 1.1:
                        yon = math.copysign(1, en if abs(en) > 0.25 else (pz * ez or 1))   # tam üstündeyse sahanın dışına doğru
                        if en * egim >= 0 and abs(egim * boy) < 2.6 and abs(egim) > 1e-3:
                            yon = -math.copysign(1, egim)
                        for k in ("b", "s"):
                            q[k] = [q[k][0] + ex * (yon * 1.15 - en), q[k][1] + ez * (yon * 1.15 - en)]
                        oynadi = True
        if a["tur"] == "penaltı":
            for q in genel:
                x = min(q["b"][0], 52.4 - 16.5 - 0.5)
                if math.hypot(x - u2x(su), q["b"][1]) < 9.8:
                    x = u2x(su) - math.sqrt(9.8 ** 2 - q["b"][1] ** 2)
                if x < q["b"][0] - 0.02:
                    q["b"][0], oynadi = x, True
        elif not kendi:                                                      # golcü dışındaki hücumcu şut ve pas anında ofsaytta durmaz
            for t, top_x in [(V, sut_x)] + ([(O, u2x(a["bas"][0]))] if pasci and a["tur"] != "korner" else []):
                hat = sorted([yer(q, t)[0] for q in genel if q["t"] == side_d] + [yol_konum(yol, t)[0] for k, yol in ozel.items() if k.endswith("#D")])[-2:][0]
                for q in genel:
                    fark = yer(q, t)[0] - max(hat, top_x, 0) + 0.5
                    if q["t"] == side_a and fark > 0.02:
                        q["b"][0], q["s"][0], oynadi = q["b"][0] - fark, q["s"][0] - fark, True
        if a["tur"] != "penaltı" and pasci and not kendi and a["tur"] != "korner":
            # Pas anında golcü ofsaytta görünmesin: kaleden ikinci rakip en az onun hizasında olur
            g_x = yol_konum(ozel[golcu["ad"]], O)[0] - 0.2
            if g_x > max(u2x(a["bas"][0]), 0):
                rakip = sorted((q for q in genel if q["t"] == side_d), key=lambda q: -yer(q, O)[0])
                onde = [q for q in rakip if yer(q, O)[0] >= g_x - 0.05]
                eksik = 2 - len(onde) - (1 if d_gk and yol_konum(ozel[d_gk["ad"] + "#D"], O)[0] >= g_x else 0)
                for q in [q for q in rakip if q not in onde][:max(0, eksik)]:
                    fark = g_x - yer(q, O)[0]
                    q["b"][0] += fark
                    q["s"][0] = min(q["s"][0] + fark, 51)
                    oynadi = True
        return oynadi

    ayikla(genel, engeller, anlar, kural)

    # Yolları topla
    kimlik, oyuncular = {}, []

    def yeni_id(ad, t):
        temel = f"{t}_{''.join(ch for ch in ad.lower() if ch.isalnum()) or 'oyuncu'}"
        k, n = temel, 2
        while k in kimlik:
            k, n = f"{temel}{n}", n + 1
        kimlik[k] = True
        return k

    genel_yol = {q["id"]: q for q in genel}
    uv = lambda p: sinirla(x2u(p[0]), z2v(p[1]))  # noqa: E731
    for takim, side in ((A, side_a), (D, side_d)):
        for p in takim:
            anahtar = p["ad"] + ek(p)
            q = genel_yol.get(anahtar)
            if q:
                yol = [[0, *uv(q["b"])]] + ([[q["kalk"], *uv(q["b"]), "lin"]] if q["kalk"] > 0.05 else []) + [[q["var"], *uv(q["s"]), "io"]]
            else:
                yol = ozel[anahtar]
            rol = "golcu" if p is golcu else "asistci" if p is pasci else "markaj" if q and "markaj" in q else None
            oyuncular.append({"id": yeni_id(p["ad"], side), "ad": p["ad"], "t": side, "no": p["no"] if p["no"] is not None else "",
                              "k": p["kaleci"], "rol": rol, "y": [[round(k[0], 2), *k[1:]] for k in yol]})
    yuvarla = lambda p: [round(x, 1) for x in p] if p else None  # noqa: E731
    return {
        "oyuncular": oyuncular, "pas": pas, "zaman": Z, "nokta": [round(x, 2) for x in nokta], "hedef": [gy, gz], "kafa": kafa,
        "pasci": pasci["ad"] if pasci else None,
        "top": {"bas": a["bas"] if pasci else None, "duran": a["duran"],
                "yay": sut_yayi(nokta, gy, y_gol) if a["tur"] == "serbest vuruş" else None},
        "vurus": not (kendi and golcu["kaleci"]),
        "bilgi": {"tur": a["tur"], "topun_geldigi_yer": yuvarla(a["bas"]), "topun_geldigi_yer_kaynakli": a["kaynakli"],
                  "golcunun_topu_aldigi_yer": yuvarla(a["alim"]), "kaleci_yeri_kaynakli": bool(yer)},
    }


def ekran_yeri(p, bakis, nokta, fov):
    """Noktanın ekrandaki yeri: x ve y, kenarlar -1 ve 1. Kameranın arkasındaysa None."""
    ileri = [bakis[i] - p[i] for i in range(3)]
    m = math.hypot(*ileri)
    ix, iy, iz = (q / m for q in ileri)
    m = math.hypot(ix, iz)
    sx, sz = -iz / m, ix / m                                    # sağ: ileri x yukarı
    ux, uy, uz = -sz * iy, sz * ix - sx * iz, sx * iy
    dx, dy, dz = (nokta[i] - p[i] for i in range(3))
    uzak = dx * ix + dy * iy + dz * iz
    if uzak <= 0:
        return None
    yari = math.tan(math.radians(fov / 2)) * uzak
    return (dx * sx + dz * sz) / (yari * 16 / 9), (dx * ux + dy * uy + dz * uz) / yari


def tasma(p, bakis, noktalar, fov, yan, alt, ust):
    """Noktalar kadrajın güvenli bölgesinden en çok ne kadar taşıyor (0: hepsi içeride)."""
    yer = [ekran_yeri(p, bakis, n, fov) for n in noktalar]
    return 9.0 if None in yer else max(0.0, *(max(abs(x) - yan, y - ust, alt - y) for x, y in yer))


KALE_AGZI = [(52.5, y, z) for y in (0.0, 2.44) for z in (-3.66, 3.66)]


def tekrar_kamerasi(sahne, fov):
    """Yavaş tekrar kale arkasındandır; golcü, kale ağzı ve filedeki top aynı kadrajda kalır. Kamera şut çizgisinin
    biraz yanında durur: kaleci ve savunmacılar golcünün önünü kapatmasın. Yakın ve golcüyü açık gören yer seçilir."""
    Z, (su, sv), kale_z = sahne["zaman"], sahne["nokta"], kale_yan(sahne["hedef"][0])
    V = Z["varis"]
    son = V - Z["tekrar_on"] + (Z["sure"] - Z["kesme"]) * Z["tekrar_hiz"]
    golcu = next(o["y"] for o in sahne["oyuncular"] if o["rol"] == "golcu")
    oteki = [yol_konum(o["y"], V) for o in sahne["oyuncular"] if o["rol"] != "golcu"]
    G = yol_konum(golcu, V)
    gor = [(x, y, z) for x, z in (G, yol_konum(golcu, son)) for y in (0.0, 2.3)] + KALE_AGZI + [(54.0, 0.0, kale_z)]
    sut_yonu = math.atan2(kale_z - v2z(sv), 52.5 - u2x(su))
    aday = []
    for kay, d, y, yukari in itertools.product((-34, -26, -18, 18, 26, 34), (11, 12.5, 14, 15.5), (4.4, 5.4, 6.4), (0.0, 0.04)):
        aci = kisitla(sut_yonu + math.radians(kay), -0.95, 0.95)
        p = (min(52.5 + d * math.cos(aci), 67.0), y, kale_z + d * math.sin(aci))
        yatay = [math.atan2(n[2] - p[2], p[0] - n[0]) for n in gor]
        dikey = [math.atan2(n[1] - p[1], math.hypot(n[0] - p[0], n[2] - p[2])) for n in gor]
        b, c = (min(yatay) + max(yatay)) / 2, (min(dikey) + max(dikey)) / 2 + yukari
        bakis = (p[0] - 20 * math.cos(b) * math.cos(c), y + 20 * math.sin(c), p[2] + 20 * math.sin(b) * math.cos(c))
        disari = tasma(p, bakis, gor, fov, 0.8, -0.74, 0.64)
        g0, g1 = (ekran_yeri(p, bakis, (G[0], h, G[1]), fov) for h in (0.0, 2.1))
        if disari >= 9 or not g0 or not g1:
            continue
        # Golcünün etiketi sol üstteki skorun altında, filedeki top sağ alttaki gol kartının dışında kalsın
        sol = [e[1] for e in (ekran_yeri(p, bakis, n, fov) for n in gor[1:4:2]) if e[0] < -0.4]
        top = ekran_yeri(p, bakis, gor[-1], fov)
        disari = max(disari, *(h - 0.55 for h in sol)) if sol else disari
        kapali = 0.5 if top[0] > 0.33 and top[1] < -0.46 else 0.0
        for x, z in oteki:
            uzak = math.hypot(x - p[0], z - p[2])
            o0, o1 = (ekran_yeri(p, bakis, (x, h, z), fov) for h in (0.0, 2.1))
            if o0 and o1 and uzak < math.hypot(G[0] - p[0], G[1] - p[2]) and abs(o0[0] - g0[0]) < 1.1 / uzak:
                kapali += max(0.0, min(o1[1], g1[1]) - max(o0[1], g0[1])) / (g1[1] - g0[1])
        aday.append((round(disari, 2), round(kapali, 1), d + y, p, bakis))
    _, _, _, p, bakis = min(aday)
    geri = [p[0] + 0.9, p[1] + 0.5, p[2] + (0.9 if p[2] >= kale_z else -0.9)]
    return [{"t": t, "p": [round(x, 2) for x in q], "l": [round(x, 2) for x in bakis]} for t, q in ((Z["kesme"], geri), (Z["sure"], p))]


def kamera_anahtarlari(sahne, fov=34):
    """Ana kamera atağı izler, şuttan önce golcüye yaklaşır; tekrar kale arkasındandır. Atak boyunca topu ve
    golcüyü, şuttan sonra golcüyle kaleyi kadrajda tutan en yakın mesafe seçilir."""
    Z, (su, sv) = sahne["zaman"], sahne["nokta"]
    V, O, T = Z["varis"], Z["orta"], Z["alim"]
    SP = (u2x(su), 0.0, v2z(sv))
    yol = {o["rol"]: o["y"] for o in sahne["oyuncular"] if o["rol"]}
    golcu, veren = yol["golcu"], yol.get("asistci")
    top = sahne["top"]["bas"]
    ilk = yol_konum(veren or golcu, 0)
    # Yaklaşma başlarken topun yeri: golcü topu sürüyorsa onda, yoksa pasın çıktığı yerde
    yakin = yol_konum(golcu, V - 0.65) if not top or T < V - 0.65 else (u2x(top[0]), v2z(top[1]))
    kale = (52.5, v2z(50))
    uzak = math.hypot(kale[0] - SP[0], kale[1] - SP[2])
    w0 = min(0.5, max(0.0, (uzak - 12) / 30))
    olc = 1 + max(0.0, uzak - 12) / 30

    def k(t, bakis, ofset, s=1.0):
        p = [bakis[0] + ofset[0] * s, bakis[1] + ofset[1] * s, bakis[2] + ofset[2] * s]
        return {"t": round(t, 2), "p": [round(x, 2) for x in p], "l": [round(x, 2) for x in bakis]}

    l0 = (lerp(ilk[0], SP[0], 0.5), 0.0, lerp(ilk[1], SP[2], 0.5))
    l1 = (lerp(yakin[0], SP[0], 0.65), 0.0, lerp(yakin[1], SP[2], 0.65))
    gorunsun = [(t, q) for t in (0.0, O / 2, O, T, V - 0.65) if t <= V - 0.65
                for q in ([yol_konum(golcu, t)] + ([yol_konum(veren, t)] if veren and t <= O else []))]

    def sigar(k0, k1):
        for t, (x, z) in gorunsun:
            f = EGIM["io"](t / k1["t"])
            if tasma([lerp(a, b, f) for a, b in zip(k0["p"], k1["p"])], [lerp(a, b, f) for a, b in zip(k0["l"], k1["l"])],
                     [(x, 0, z), (x, 2.4, z)], fov, 0.86, -0.74, 0.72):
                return False
        return True

    for s in (0.7, 0.78, 0.86, 0.94, 1.02, 1.1, 1.2, 1.3, 1.4, 1.5):
        k0, k1 = k(0.0, l0, (-21, 31, 74), s), k(V - 0.65, l1, (-11, 24, 59), min(s, 1.15))
        if sigar(k0, k1):
            break
    # Şuttan sonra golcü ile kale ağzı birlikte görünsün: gerekirse bakış kaleye kayar, sonra kamera geri çekilir
    gor = [(x, y, z) for x, z in (yol_konum(golcu, V), yol_konum(golcu, V + Z["sut_sure"])) for y in (0, 2.4)] + KALE_AGZI

    def son_kareler(w, m):
        h = (lerp(SP[0], kale[0], w), lerp(SP[2], kale[1], w))
        return [k(V + 0.1, (h[0] - 1.2, 0.5, h[1] - 1.9), (-9, 13.5, 34.5), olc * m),
                k(V + 1.4, (h[0] - 0.2, 0.6, h[1] - 0.9), (-7.5, 9.9, 26.5), olc * m),
                k(Z["kesme"], (h[0] + 0.8, 0.6, h[1] - 0.4), (-7.5, 9.2, 24.5), olc * m)]

    aday = [(w, m) for w in (w0, (w0 + 0.5) / 2, 0.5) for m in (1, 1.08, 1.16, 1.24, 1.32, 1.4, 1.5, 1.6)]
    w, m = min(aday, key=lambda c: (max(round(tasma(q["p"], q["l"], gor, fov, 0.9, -0.76, 0.72), 2) for q in son_kareler(*c)[1:]),
                                    c[1] - 1 + 0.4 * (c[0] - w0)))
    return {"fov": fov, "a": [k0, k1, *son_kareler(w, m)], "b": tekrar_kamerasi(sahne, fov), "olcek": s}


# ---------------- sayfa ----------------

def kontrast(hexrenk):
    h = hexrenk.lstrip("#")
    if len(h) != 6:
        return "#FFFFFF"
    r, g, b = (int(h[i:i + 2], 16) / 255 for i in (0, 2, 4))
    return "#0B1114" if 0.2126 * r + 0.7152 * g + 0.0722 * b > 0.55 else "#FFFFFF"


def okunur(yazi, zemin):
    """Yazı rengi zeminde seçiliyorsa kendisi, seçilmiyorsa siyah ya da beyaz (WCAG karşıtlık oranı en az 3)."""
    def isik(h):
        k = [int(h.lstrip("#")[i:i + 2], 16) / 255 for i in (0, 2, 4)]
        k = [x / 12.92 if x <= 0.03928 else ((x + 0.055) / 1.055) ** 2.4 for x in k]
        return 0.2126 * k[0] + 0.7152 * k[1] + 0.0722 * k[2]

    if not all(re.fullmatch("#[0-9a-fA-F]{6}", r) for r in (yazi, zemin)):
        return yazi
    a, b = sorted((isik(yazi), isik(zemin)), reverse=True)
    return yazi if (a + 0.05) / (b + 0.05) >= 3 else kontrast(zemin)


# Iki renkli rozette yazi iki zemine de duser; acik yarida da okunsun diye koyu kontur.
KONTUR = "text-shadow:0 0 2px #0B1114,0 0 2px #0B1114,0 0 3px #0B1114,0 1px 3px #0B1114;"


def rozet_css(t):
    c, c2, desen = t["renk"], t["renk2"], t["desen"]
    if desen == "stripes":
        return f"background:{c};color:{okunur(c2, c)};"
    if desen == "halves":
        return f"background:linear-gradient(90deg,{c2} 0 50%,{c} 50% 100%);color:#FFFFFF;{KONTUR}"
    if desen == "hoops":
        return f"background:repeating-linear-gradient(180deg,{c} 0 8px,{c2} 8px 16px);color:#FFFFFF;{KONTUR}"
    if desen == "sash":
        return f"background:linear-gradient(120deg,{c} 0 40%,{c2} 40% 62%,{c} 62% 100%);color:{kontrast(c)};"
    return f"background:{c};color:{kontrast(c)};"


def kaleci_renkleri(takimlar):
    """İki takımın formasına ve birbirine en az benzeyen kaleci renkleri (temsili)."""
    rgb = lambda h: [int(h.lstrip("#")[i:i + 2], 16) for i in (0, 2, 4)]  # noqa: E731
    kullanilan = [t[k] for t in takimlar.values() for k in ("renk", "renk2") if re.fullmatch("#[0-9a-fA-F]{6}", t[k])]
    out = {}
    for side in ("home", "away"):
        uygun = [r for r in KALECI_RENKLERI if all(math.dist(rgb(r), rgb(k)) > 110 for k in kullanilan)]
        out[side] = (uygun or sorted(KALECI_RENKLERI, key=lambda r: -min(math.dist(rgb(r), rgb(k)) for k in kullanilan)))[0]
        kullanilan.append(out[side])
    return out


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
<div id="root" data-composition-id="tekrar3d" data-width="{veri['genislik']}" data-height="{veri['yukseklik']}" data-duration="{veri['sure']:g}" data-fps="30">
  <canvas id="sahne" width="{veri['genislik']}" height="{veri['yukseklik']}"></canvas>

{asist_lbl}  <div id="lbl-golcu" class="lbl ana"><span>{e(metin['golcu_etiket'])}</span><i></i></div>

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
    tl.fromTo("#kart", {{ opacity: 0, y: 34 }}, {{ opacity: 1, y: 0, duration: 0.6, ease: "power3.out" }}, {veri['zaman']['kart']:g});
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
    ap.add_argument("--dakika", help="golün dakikası, örnek 46 ya da 90+5 (--kirilma yerine)")
    ap.add_argument("--oyuncu", help="aynı dakikada birden çok gol varsa golcü")
    ap.add_argument("--motor", choices=("stadyum", "eski"), default="stadyum", help="stadyum: gerçekçi oyuncular ve kameralar (varsayılan); eski: v1.7'nin sade figürleri")
    ap.add_argument("--isik", choices=("oto", "gece", "aksam", "gunduz"), default="oto", help="stadyum motorunda ışık; oto: golün atıldığı saatteki güneş (maç dosyasında saat yoksa gece)")
    ap.add_argument("--hava", choices=("oto", "acik", "parcali", "bulutlu", "yagmurlu"), default="oto", help="oto: maç dosyasındaki hava")
    ap.add_argument("--sevinc", choices=("oto", "diz", "ucak", "zipla"), default="oto", help="golcünün sevinci: diz üstü kayma, uçak, zıplayıp yumruk; oto: golün dakikasına göre değişir")
    ap.add_argument("--kisa", type=int, metavar="N", help="12 saniyelik biçim: atak ve gol, tek tekrar açısı (N 0 kale arkası, 1 kalecinin gözü, 2 topun arkası, sonra başa döner), sevinç")
    args = ap.parse_args()

    data = mac_oku(args.mac_verisi)
    mac = Mac(data)
    g, sut = gol_sec(mac, args)
    h = gol_hazirla(data, mac, g, sut, bool(args.kirilma))
    out = Path(args.out)
    if args.motor == "stadyum":
        import gol3d
        import hava
        isik = hava.isik_sec(data, dk_yaz(h["olay"]), h["side_a"], args.isik, args.hava)
        yol, h["anlar"], sure = gol3d.yaz(out, h, isik, args.sevinc, args.kisa)
        k = isik[2]
        print(f"Işık: {isik[0]['isik']}" + (f" · {k['yazi']} · güneş {k['gunes_yukseklik']}° ({k['konum']})" if k.get("yazi") else ""))
        ozet_yaz(h, yol, sure, out)
        return
    veri, metin, Z = eski_veri(h), h["metin"], h["sahne"]["zaman"]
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

    anlar = ([Z["orta"], (Z["orta"] + Z["alim"]) / 2] if h["sahne"]["pasci"] else [1.0]) + \
        [Z["varis"] - 0.1, Z["varis"] + 0.8, Z["devam"] + Z["sut_sure"] * 0.5, Z["kesme"] + 1.5, Z["sure"] - 0.5]
    anlar = ",".join(f"{x:.2f}".rstrip("0").rstrip(".") for x in anlar)
    h["anlar"] = anlar
    kayit = {**h["kayit"], "kontrol_anlari": anlar, "motor": "eski", "sahne": veri}
    (out / "tekrar3d_sahne.json").write_text(json.dumps(kayit, ensure_ascii=False, indent=2), encoding="utf-8")
    ozet_yaz(h, hf / "index.html", Z["sure"], out)


def gol_hazirla(data, mac, g, sut, kirilma=False):
    """Bir golün bütün hazırlığı: kadro, koreografi, renkler, ekran metinleri, kaynak kaydı. İki motor da bunu kullanır."""
    olay = g["olay"]
    side_a = olay["team"]
    side_d = "away" if side_a == "home" else "home"
    slotlar = json.loads((TPL_DIR / "formations.json").read_text(encoding="utf-8")).get("slot_defaults", {})
    A = sahadakiler(data, mac, side_a, olay, slotlar)
    D = sahadakiler(data, mac, side_d, olay, slotlar)
    if len(A) < 7 or len(D) < 7:
        sys.exit("HATA: gol anındaki kadro kurulamadı (lineups eksik).")

    gy = sut.get("goal_y") if is_num(sut.get("goal_y")) else 50.0
    gz = sut.get("goal_z") if is_num(sut.get("goal_z")) else 20.0
    kendi = kendi_kalesine(olay) or kendi_kalesine_sut(data, sut)
    sahne = koreografi(A, D, side_a, side_d, olay, sut, gy, gz, kendi)
    bilgi, pasci = sahne["bilgi"], sahne["pasci"]

    teams = data.get("teams") or {}

    def takim(side):
        t = teams.get(side) or {}
        renk = t.get("color") or ("#D4FF2A" if side == "home" else "#4DA6FF")
        renk2 = t.get("color2") or "#1E293B"
        return {"renk": renk, "renk2": renk2, "desen": t.get("pattern") or "solid", "sort": renk2, "corap": renk}

    takimlar = {"home": takim("home"), "away": takim("away")}

    sk_once = f"{g['once'][0]}–{g['once'][1]}"
    sk_sonra = f"{g['sonra'][0]}–{g['sonra'][1]}"
    dk = dk_yaz(olay).rstrip("'")
    kaynakli = ["şut noktası"]
    if bilgi["topun_geldigi_yer_kaynakli"]:
        kaynakli.insert(0, "topun geldiği yer" if bilgi["tur"] == "seken top" else "pasın çıkışı")
    if is_num(sut.get("goal_y")):
        kaynakli.append("kale izdüşümü")
    kaynakli.append("dakika")
    if olay.get("assist") and not kendi:
        kaynakli.append("asist")
    if is_num(sut.get("xg")) and not kendi:
        kaynakli.append("xG")
    temsili = (", ".join(kaynakli[:-1]) + " ve " + kaynakli[-1] if len(kaynakli) > 1 else kaynakli[0]) + " kaynaklı"
    parcalar = []
    if kendi:       # kaynak bu gole takımın xG'sinde yer vermez; asist de yazılmaz
        parcalar.append(f"Gol <b>{html.escape(mac.ad[side_a])}</b> hanesine yazıldı")
    if olay.get("assist") and not kendi:
        parcalar.append(f"Asist <b>{html.escape(olay['assist'])}</b>")
    if is_num(sut.get("xg")) and not kendi:
        parcalar.append(f"xG <b>{fmt_tr(sut['xg'], 2)}</b>")
    kaynak = mac.kaynak or "KAYNAK YOK"
    metin = {
        "ust": f"3D TEKRAR · KIRILMA ANI · {dk}. DAKİKA" if kirilma else f"3D TEKRAR · {dk}. DAKİKA",
        "takimlar": {s: (teams.get(s) or {}).get("short") or mac.ad[s][:3].upper() for s in ("home", "away")},
        "skor_once": sk_once, "skor_sonra": sk_sonra,
        "golcu": olay.get("player") or "",
        "golcu_etiket": (olay.get("player") or "") + (" (K.K.)" if kendi else ""),
        "asistci": pasci,
        "temsili": temsili,
        "kart_ust": f"{'KENDİ KALESİNE GOL' if kendi else 'GOL'} · {dk_yaz(olay)}",
        "kart_satir": " · ".join(parcalar),
        "kaynak": kaynak,
        "xg": fmt_tr(sut["xg"], 2) if is_num(sut.get("xg")) and not kendi else "",
    }
    metin["hepsi"] = [v for v in metin.values() if isinstance(v, str)] + list(metin["takimlar"].values()) + \
        [metin["asistci"] or "", "TEMSİLİ CANLANDIRMA", "TERS AÇI · YAVAŞ ÇEKİM", "Asist xG Kaynak:"]

    kayit = {"kaynak": kaynak, "gol": {"dakika": dk_yaz(olay), "golcu": olay.get("player"), "asist": olay.get("assist"), "skor": f"{sk_once} → {sk_sonra}",
                                       "kendi_kalesine": kendi, "sut": sut},
             "kaynakli": kaynakli, "temsili": ["oyuncu yerleri ve koşuları", "topun havadaki yolu", "kaleci renkleri"]
             + ([] if bilgi["topun_geldigi_yer_kaynakli"] or not pasci else ["topun geldiği yer"]), "koreografi": bilgi}
    return {"sahne": sahne, "takimlar": takimlar, "kaleci_renk": kaleci_renkleri(takimlar), "side_a": side_a, "sut": sut, "olay": olay, "kendi": kendi,
            "metin": metin, "kayit": kayit, "takim_ad": mac.ad[side_a], "sahada": (len(A), len(D))}


def eski_veri(h):
    """v1.7 motorunun (tekrar3d.js) okuduğu veri."""
    sahne, takimlar, sut = h["sahne"], h["takimlar"], h["sut"]
    oyuncular, pasci = sahne["oyuncular"], sahne["pasci"]
    ayak_golcu = 1 if "left" in str(sut.get("body_part") or "").lower() else 0
    # kanattan ortada içteki değil dıştaki ayak: sol kanatta sol
    ayak_asist = 1 if pasci and sahne["top"]["bas"][1] < 50 else 0
    seyirci = ["#2b3a45", "#3a4a56", "#e9edf0", "#56636d"] + [takimlar[s][k] for s in ("home", "away") for k in ("renk", "renk2")]
    return {
        "surum": "1.7", "genislik": 1920, "yukseklik": 1080, "sure": sahne["zaman"]["sure"], "olcek": OLCEK, "tohum": 1913,
        "zaman": sahne["zaman"], "takimlar": takimlar, "kaleci_renk": h["kaleci_renk"], "seyirci_renkleri": seyirci,
        "vurgu": VURGU,
        "oyuncular": [{k: o[k] for k in ("id", "t", "no", "k", "y")} for o in oyuncular],
        "golcu": next(o["id"] for o in oyuncular if o["rol"] == "golcu"),
        "asistci": next((o["id"] for o in oyuncular if o["rol"] == "asistci"), None),
        "ayak": {"golcu": ayak_golcu, "asistci": ayak_asist},
        "kafa": sahne["kafa"],
        "vurus": sahne["vurus"],
        "sut": {"u": sahne["nokta"][0], "v": sahne["nokta"][1]},
        "hedef": {"goal_y": sahne["hedef"][0], "goal_z": sahne["hedef"][1]},
        "pas": sahne["pas"],
        "top": sahne["top"],
        "kamera": kamera_anahtarlari(sahne),
    }


def ozet_yaz(h, yol, sure, out):
    olay, bilgi, pasci = h["olay"], h["sahne"]["bilgi"], h["sahne"]["pasci"]
    print(f"3D tekrar: {dk_yaz(olay)} {h['metin']['golcu_etiket']} ({h['takim_ad']}), skor {h['kayit']['gol']['skor']}")
    print(f"  atak: {'kaynakta pas yok' if bilgi['tur'] == 'yok' else bilgi['tur']} · topu veren: {pasci or 'yok'}"
          f"{'' if bilgi['topun_geldigi_yer_kaynakli'] or not pasci else ' (yeri temsili)'} · sahadaki oyuncu: {h['sahada'][0]} + {h['sahada'][1]}")
    print(f"  yazıldı: {yol}")
    print(f"  süre: {sure:g} sn · kontrol: python {SCRIPT_DIR / 'render_al.py'} {out} --snapshots {h['anlar']}")


if __name__ == "__main__":
    main()
