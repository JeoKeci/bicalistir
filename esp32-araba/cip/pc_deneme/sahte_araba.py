"""Sahte araba: arabanın karar kodunu (main/kalip.c, main/hareket.c) bilgisayarda bir odada yürütür (25 Aralık 2026, Claude).

Karar kodu gerçek yazılımın aynısıdır (derle.bat -> cikti/mantik.dll). Sahte olan araba, oda ve sensörlerdir:
iki teker (gecikme, ölü bölge, sağ-sol farkı), iki lazer göz (12 derecelik yarım koni, 30 ölçüm/sn, gürültü), üç anahtar,
açı sensörü (kayma ve ölçek hatası, istenirse çarpma sarsıntısı), teker sayacı, çarpma ve patinaj. Ölçüler cm ve saniye; açı sola artı.
Gerçek arabanın hızları ölçülmedi: her deneme bu sayıları geniş bir aralıkta rastgele seçer.
"""
import ctypes as C
import math
import random
from pathlib import Path

B = Path(__file__).resolve().parent
D = C.CDLL(str(B / "cikti/mantik.dll"))
i32, f32, i64 = C.c_int32, C.c_float, C.c_int64


class Adim(C.Structure): _fields_ = [("is_", i32), ("birim", i32), ("deger", i32)]
class Program(C.Structure): _fields_ = [("n", i32), ("a", Adim * 4)]
class Duyu(C.Structure):
    _fields_ = [("us", i64), ("sol_takili", i32), ("sag_takili", i32), ("sol_mm", i32), ("sag_mm", i32), ("anahtar_var", i32), ("on_sol", i32),
                ("on_sag", i32), ("arka", i32), ("aci_var", i32), ("aci", f32), ("aci_hizi", f32), ("yol_var", i32), ("yol_cm", f32),
                ("akim_var", i32), ("akim_ma", f32), ("pil_v", f32), ("devrik", i32), ("carpti", i32)]
class Ayar(C.Structure):
    _fields_ = [("hiz", f32 * 3), ("don_hiz", f32), ("don_yavas", f32), ("kp", f32), ("ki", f32), ("esik_taban", f32), ("esik_hiz", f32),
                ("ongoru_aci", f32), ("ongoru_yol", f32), ("cm_sn", f32), ("derece_sn", f32), ("sikisma_ma", f32)]
class Motor(C.Structure): _fields_ = [("sol", i32), ("sag", i32), ("fren", i32)]
class Olay(C.Structure): _fields_ = [("us", i64), ("kod", i32), ("a", i32), ("b", i32), ("metin", C.c_char * 96)]


D.hareket_baslat.restype = C.c_char_p
D.hareket_dur.argtypes = [C.c_void_p, C.c_void_p, C.c_char_p]
D.kalip_coz.argtypes = [C.c_char_p, C.c_void_p]
D.kalip_yaz.argtypes = [C.c_void_p, C.c_char_p, C.c_size_t]
KOD = ["yok", "basladi", "adim", "sonuc", "engel", "carpti", "sikisti", "isik", "yapamam", "bitti", "durdu"]


def coz(metin):
    p = Program(); r = D.kalip_coz(metin.encode(), C.byref(p)); return r, p


def yaz(p):
    b = C.create_string_buffer(128); D.kalip_yaz(C.byref(p), b, 128); return b.value.decode()


class Oda:
    """kutular: (cx, cy, yarım en, yarım boy, açı°), ayaklar: (x, y, r), alcaklar: kutu gibi ama gözler görmez (altı boş mobilya)."""
    def __init__(s, en, boy, kutular=(), ayaklar=(), alcaklar=()):
        s.en, s.boy, s.kutular, s.ayaklar, s.alcaklar = en, boy, list(kutular), list(ayaklar), list(alcaklar)
        s.parca = [((0, 0), (en, 0)), ((en, 0), (en, boy)), ((en, boy), (0, boy)), ((0, boy), (0, 0))]
        for k in s.kutular:
            q = s.kose(k); s.parca += [(q[i], q[(i + 1) % 4]) for i in range(4)]

    @staticmethod
    def kose(k):
        x, y, a, b, t = k; c, n = math.cos(math.radians(t)), math.sin(math.radians(t))
        return [(x + u * a * c - v * b * n, y + u * a * n + v * b * c) for u, v in ((-1, -1), (1, -1), (1, 1), (-1, 1))]

    def isin(s, x, y, a, en_cok=200):
        """Işının ilk çarptığı yer (cm). Alçak mobilya görünmez."""
        dx, dy, en = math.cos(a), math.sin(a), en_cok
        for (x1, y1), (x2, y2) in s.parca:
            ex, ey = x2 - x1, y2 - y1; p = dx * ey - dy * ex
            if abs(p) < 1e-9: continue
            t = ((x1 - x) * ey - (y1 - y) * ex) / p; u = ((x1 - x) * dy - (y1 - y) * dx) / p
            if 0 < t < en and 0 <= u <= 1: en = t
        for cx, cy, r in s.ayaklar:
            fx, fy = cx - x, cy - y; b = fx * dx + fy * dy
            if b <= 0: continue
            q = fx * fx + fy * fy - b * b
            if q < r * r:
                t = b - math.sqrt(r * r - q)
                if 0 < t < en: en = t
        return en

    def degen(s, x, y, a, on, arka, yan0, yan1, alcak=True):
        """Gövdedeki dikdörtgene (x: -arka..on, y: yan0..yan1) değen noktalar, gövde koordinatında."""
        c, n = math.cos(a), math.sin(a); out = []
        def yerel(px, py): u, v = px - x, py - y; return u * c + v * n, -u * n + v * c
        kos = [(on, yan0), (on, yan1), (-arka, yan1), (-arka, yan0)]
        nok = []
        for i in range(4):
            (x1, y1), (x2, y2) = kos[i], kos[(i + 1) % 4]; m = max(1, int(math.hypot(x2 - x1, y2 - y1) / 1.5))
            nok += [(x1 + (x2 - x1) * j / m, y1 + (y2 - y1) * j / m) for j in range(m)]
        kut = s.kutular + (s.alcaklar if alcak else [])
        kt = [(k, math.cos(math.radians(k[4])), math.sin(math.radians(k[4]))) for k in kut if math.hypot(k[0] - x, k[1] - y) < 25 + math.hypot(k[2], k[3])]
        for u, v in nok:
            px, py = x + u * c - v * n, y + u * n + v * c
            if px < 0 or py < 0 or px > s.en or py > s.boy: out.append((u, v)); continue
            for k, kc, kn in kt:
                qx, qy = px - k[0], py - k[1]
                if abs(qx * kc + qy * kn) < k[2] and abs(-qx * kn + qy * kc) < k[3]: out.append((u, v)); break
        for k, kc, kn in kt:                                  # kutunun köşesi gövdenin içinde
            for px, py in s.kose(k):
                u, v = yerel(px, py)
                if -arka < u < on and yan0 < v < yan1: out.append((u, v))
        for cx, cy, r in s.ayaklar:
            if abs(cx - x) > 30 or abs(cy - y) > 30: continue
            u, v = yerel(cx, cy); qx, qy = min(max(u, -arka), on), min(max(v, yan0), yan1)
            if math.hypot(u - qx, v - qy) < r: out.append((qx, qy))
        return out


class Araba:
    def __init__(s, oda, x, y, aci, tohum=0, **k):
        r = s.r = random.Random(tohum)
        s.oda, s.x, s.y, s.a = oda, x, y, math.radians(aci)
        # gövde: teker ekseni x = 0; ön ve arka çıkıntı, en
        s.on, s.arka, s.yan = k.get("on", r.choice([5.0, 12.0])), 0, 7.5
        s.arka = 17.5 - s.on
        s.iz = 13.0
        s.kaz = k.get("kaz", r.uniform(0.7, 1.05))            # cm/sn, güç yüzdesi başına
        s.olu = k.get("olu", r.uniform(22, 32))               # ölü bölge %
        s.kalkis = s.olu + r.uniform(6, 14)                   # durgunken en az güç
        s.fark = k.get("fark", r.uniform(-0.10, 0.10))        # sağ teker sola göre
        s.tau, s.tau_fren = r.uniform(0.07, 0.14), r.uniform(0.03, 0.08)
        s.vs = s.vg = 0.0
        s.aci_olcek, s.aci_kayma = 1 + r.uniform(-.015, .015), r.uniform(-.08, .08)
        s.goz_yan = 4.5
        s.goz_sira = k.get("goz_sira", r.choice([1, 2, 3]))   # kaç ışın değince görür: 2, 3 ya da 4 (9 ışından); ince ayak zor görünür
        s.menzil = k.get("menzil", r.uniform(70, 120))
        s.takili = dict(sol=1, sag=1, anahtar=1, aci=1, yol=1, akim=0, sarsinti=0); s.takili.update(k.get("takili", {}))
        s.sustu = set()                                       # deneme sırasında susan sensörler
        s.anahtar_kopuk = k.get("anahtar_kopuk")              # "on_sol" gibi: hep basılı okunur
        s.t, s.us0 = 0.0, 5_000_000
        s.darbe, s.savrul, s.darbe_en_az = 0.0, 0.0, k.get("darbe_en_az", 12)   # cm/sn; daha yavaş değmeyi sensör duymaz
        s.d = Duyu(); s.d.pil_v = k.get("pil", 6.0)
        s.mm = {"sol": [9999, 9999, r.uniform(0, .033)], "sag": [9999, 9999, r.uniform(0, .033)]}
        s.aci_top, s.yol_top, s.yol_ham = 0.0, 0.0, 0.0
        s.gercek_aci = s.gercek_yol = 0.0
        s.carpma = s.degme_suresi = 0; s.degiyor = False
        s.izler = [(x, y)]; s.olaylar = []; s.ayar = Ayar(); D.hareket_varsayilan(C.byref(s.ayar))
        for ad, v in k.get("ayar", {}).items(): setattr(s.ayar, ad, v)
        s.h = C.create_string_buffer(D.hareket_boyut()); D.hareket_kur(s.h, C.byref(s.ayar))
        s.duy(0.01)

    # ---- sensörler
    def goz(s, ad):
        yan = s.goz_yan if ad == "sol" else -s.goz_yan; c, n = math.cos(s.a), math.sin(s.a)
        x, y = s.x + s.on * c - yan * n, s.y + s.on * n + yan * c
        m = sorted(s.oda.isin(x, y, s.a + math.radians(q)) for q in (-12, -9, -6, -3, 0, 3, 6, 9, 12))
        v = m[s.goz_sira]
        if v >= s.menzil: return 9999
        return int(max(1, v * 10 * s.r.gauss(1, .015) + s.r.gauss(0, 4)))

    def duy(s, dt):
        d = s.d; d.us = s.us0 + int(s.t * 1e6); r = s.r
        for ad in ("sol", "sag"):
            q = s.mm[ad]
            if s.t >= q[2]:
                y = s.goz(ad); q[0], q[1] = max(y, q[1]), y; q[2] = s.t + .033
            var = s.takili[ad]; setattr(d, ad + "_takili", var); setattr(d, ad + "_mm", -1 if not var or ad in s.sustu else q[0])
        o = s.oda
        d.anahtar_var = s.takili["anahtar"]
        d.on_sol = int(bool(o.degen(s.x, s.y, s.a, s.on + 1, -s.on, 2, s.yan, False))); d.on_sag = int(bool(o.degen(s.x, s.y, s.a, s.on + 1, -s.on, -s.yan, -2, False)))
        d.arka = int(bool(o.degen(s.x, s.y, s.a, -s.arka, s.arka + 1, -3, 3, False)))
        if s.anahtar_kopuk: setattr(d, s.anahtar_kopuk, 1)
        w = (s.vg - s.vs) / s.iz * 57.29578 if not s.degiyor else s.w
        hiz = w * s.aci_olcek + s.aci_kayma + r.gauss(0, .3); s.aci_top += hiz * dt
        d.carpti = int(bool(s.takili["sarsinti"]) and s.darbe > s.darbe_en_az)
        if d.carpti: hiz += s.savrul
        s.darbe = 0.0
        d.aci_var = s.takili["aci"]; d.aci = s.aci_top if d.aci_var else 0; d.aci_hizi = hiz if d.aci_var else 0
        d.yol_var = s.takili["yol"]; d.yol_cm = int(s.yol_ham / .51) * .51 if d.yol_var else 0

    # ---- hareket
    def yuru(s, m, dt):
        if s.dayali: s.vs = s.vg = s.w = 0.0; s.degiyor = True; return       # deneme: bir şeye dayalı, ne ilerler ne döner
        def hedef(g, v, carpan):
            if abs(g) <= s.olu or (abs(v) < .5 and abs(g) < s.kalkis): return 0.0
            return math.copysign((abs(g) - s.olu) * s.kaz * carpan, g)
        if m.fren: hs = hg = 0.0; tau = s.tau_fren
        else: hs, hg = hedef(m.sol, s.vs, 1), hedef(m.sag, s.vg, 1 + s.fark); tau = s.tau if m.sol or m.sag else .2
        k = 1 - math.exp(-dt / tau); s.vs += (hs - s.vs) * k; s.vg += (hg - s.vg) * k
        v, w = (s.vs + s.vg) / 2, (s.vg - s.vs) / s.iz
        def olur(x, y, a): return not s.oda.degen(x, y, a, s.on, s.arka, -s.yan, s.yan)
        x, y, a = s.x + v * math.cos(s.a) * dt, s.y + v * math.sin(s.a) * dt, s.a + w * dt
        eski = s.degiyor; s.degiyor = False; s.w = math.degrees(w)
        if olur(x, y, a): s.x, s.y, s.a = x, y, a; s.gercek_aci += math.degrees(w * dt); s.gercek_yol += v * dt; s.yol_ham += abs(s.vs) * dt
        else:
            s.degiyor = True
            if not eski:
                s.carpma += 1; q = [p[1] for p in s.oda.degen(x, y, a, s.on, s.arka, -s.yan, s.yan)]; o = sum(q) / max(1, len(q))
                s.darbe = abs(v) + abs(w) * 8; s.savrul = 0 if abs(o) < 2 or v <= 0 else math.copysign(90, o)      # köşesi değen araba o yana savrulur
            s.degme_suresi += dt
            if olur(s.x, s.y, a): s.a = a; s.gercek_aci += math.degrees(w * dt)
            else: s.w = 0
            if olur(x, y, s.a): s.x, s.y = x, y
            s.yol_ham += abs(s.vs) * dt * s.patinaj
            if s.patinaj == 0: s.vs *= .8; s.vg *= .8
    patinaj = 0; dayali = False

    def adim(s, dt=.01):
        s.t += dt; s.duy(dt); m = Motor(); D.hareket_adim(s.h, C.byref(s.d), C.byref(m)); s.m = m; s.yuru(m, dt)
        o = Olay()
        while D.hareket_olay_al(s.h, C.byref(o)): s.olaylar.append((round(s.t, 2), KOD[o.kod], o.metin.decode("utf-8"), o.a, o.b))
        if int(s.t * 100) % 10 == 0: s.izler.append((s.x, s.y))

    def baslat(s, metin):
        r, p = coz(metin); assert r == 0, (metin, r)
        n = D.hareket_baslat(s.h, C.byref(p), C.byref(s.d)); return n.decode("utf-8") if n else None

    def suruyor(s): return bool(D.hareket_suruyor(s.h))

    def yap(s, metin, en_cok=60, sonra=.6):
        n = s.baslat(metin)
        if n: return n
        while s.suruyor() and en_cok > 0: s.adim(); en_cok -= .01
        for _ in range(int(sonra * 100)): s.adim()
        return None if en_cok > 0 else "SÜRE DOLDU"


def resim(araba, yol, olcek=2):
    from PIL import Image, ImageDraw
    o = araba.oda; im = Image.new("RGB", (int(o.en * olcek) + 1, int(o.boy * olcek) + 1), (245, 240, 228)); d = ImageDraw.Draw(im)
    f = lambda q: (q[0] * olcek, (o.boy - q[1]) * olcek)
    for k in o.kutular: d.polygon([f(q) for q in Oda.kose(k)], fill=(120, 130, 150))
    for k in o.alcaklar: d.polygon([f(q) for q in Oda.kose(k)], fill=(225, 190, 150), outline=(180, 120, 60))
    for x, y, r in o.ayaklar: a, b = f((x - r, y + r)); c, e = f((x + r, y - r)); d.ellipse([a, b, c, e], fill=(90, 60, 40))
    d.line([f(q) for q in araba.izler], fill=(230, 110, 30), width=2)
    c, n = math.cos(araba.a), math.sin(araba.a)
    d.polygon([f((araba.x + u * c - v * n, araba.y + u * n + v * c)) for u, v in ((araba.on, -7.5), (araba.on, 7.5), (-araba.arka, 7.5), (-araba.arka, -7.5))], outline=(200, 30, 30))
    im.save(yol)
