"""Golün 3D tekrarı, stadyum motoruyla. tekrar3d.py çağırır (--motor stadyum, varsayılan); tek başına çalıştırılmaz.

Koreografiyi (kim nerede, pas nereden çıktı, şut nereden) tekrar3d.py kurar. Burada o veri gerçek ölçekli oyunculara,
topun fiziğine ve kameralara çevrilir:
  yayın kamerası → şut anında zaman durur, kamera golcünün çevresinde döner → topun arkasından → kalenin arkasından →
  kalecinin gözünden → gol sevinci
Kaynaklı ve temsili ayrımı tekrar3d.py'deki gibidir; ekranda sürekli "TEMSİLİ CANLANDIRMA" yazar.
"""

import html
import itertools
import json
import math
import re

import sahne3d as s3
import tekrar3d as t3
from kaynak_bzzoiro import ayar

KALE_X, TOP_R, YC = 52.5, 0.11, 9.81
KAFA_Y = 2.05                                    # kafa vuruşunda topun yüksekliği (m)
SEVINC_HIZ, SEVINC_IVME = 5.8, 4.6
SEVINC = {"diz": "dizkayma", "ucak": "sevinc", "zipla": "yumruk"}
DIZ_AN, DIZ_YAVAS = 1.5, 3.9                                              # diz üstü kayma: gol sevinci başladıktan kaç sn sonra, kaç m/sn² yavaşlar
ZIP_AN, ZIP_HIZ = 1.5, 1.7                                                # yumruklu zıplama: ne zaman, hangi hızla kalkar (hareket.js: iniş +0,5 sn)
CIM = {"carpan": [1.04, 0.96, 1.4]}                                       # çim, dört gerçek maç fotoğrafındaki doygunluğa çekildi


def yon_ac(dx, dz):
    """Motorun yönü: 0 = +z, 90 = +x (hücum edilen kale)."""
    return math.degrees(math.atan2(dx, dz))


def soyad(ad):
    """Forma sırtı: 'D. Vlahović' → 'Vlahović'; tek adlılar olduğu gibi."""
    p = [x for x in str(ad or "").split() if not re.fullmatch(r"\w\.?", x)]
    return p[-1] if p else str(ad or "")


def yolda(yol, g):
    """[g, x, z] duraklı yolda g anındaki yer."""
    if g <= yol[0][0]:
        return yol[0][1:]
    for p, q in zip(yol, yol[1:]):
        if g <= q[0]:
            f = (g - p[0]) / max(1e-6, q[0] - p[0])
            return [p[1] + (q[1] - p[1]) * f, p[2] + (q[2] - p[2]) * f]
    return yol[-1][1:]


def ornekle(yol, t0, t1, adim=0.2):
    """Koreografi yolunu (uv, eğimli geçişler) metre cinsinden sık noktalara çevirir."""
    an = {round(t0 + i * adim, 3) for i in range(int((t1 - t0) / adim) + 1)} | {k[0] for k in yol if t0 < k[0] < t1} | {round(t1, 3)}
    out = []
    for g in sorted(an):
        if out and g - out[-1][0] < 0.07:
            continue
        x, z = t3.yol_konum(yol, g)
        out.append([round(g, 3), round(x, 3), round(z, 3)])
    return out


def ucus(g0, g1, p0, p1, tepe=None, kavis=0.0):
    """Havadan giden top. tepe: yayın düz çizgiden en çok ne kadar yükseleceği (m); verilmezse gerçek yerçekimi."""
    T = g1 - g0
    k = 1.0 if tepe is None else min(1.0, tepe / (YC * T * T / 8))
    q = {"tur": "ucus", "g0": round(g0, 3), "g1": round(g1, 3), "p0": [round(v, 3) for v in p0], "p1": [round(v, 3) for v in p1], "yercekimi": round(k, 3)}
    if kavis:
        q["kavis"] = round(kavis, 2)
    return q


def top_kur(sahne, golcu, pasci, P, G, tac):
    """Topun parçaları: bekleyiş ya da sürme → pas → sürme → şut → file. Dönüş: (parçalar, kaleye giriş hızı)."""
    Z, b = sahne["zaman"], sahne["bilgi"]
    V, O, T, S = Z["varis"], Z["orta"], Z["alim"], Z["sut_sure"]
    L = []
    if pasci:
        o = sahne["top"]["bas"]
        B = [t3.u2x(o[0]), TOP_R, t3.v2z(o[1])]
        if tac:
            B[1] = 2.25
        A = P if T >= V - 1e-6 else [t3.u2x(b["golcunun_topu_aldigi_yer"][0]), TOP_R, t3.v2z(b["golcunun_topu_aldigi_yer"][1])]
        L.append({"tur": "dur", "g0": 0, "g1": O, "p0": B} if sahne["top"]["duran"] or tac else {"tur": "ayakta", "g0": 0, "g1": O, "oyuncu": pasci["id"], "p1": B})
        uzak = math.hypot(A[0] - B[0], A[2] - B[2])
        yan = math.copysign(1.0, A[2] - B[2])                             # kavis kaleden uzağa doğru açılır
        if b["tur"] == "pas" and uzak < 28 and not tac and A[1] < 1:
            L.append({"tur": "yer", "g0": O, "g1": T, "p0": B, "p1": A})
        else:
            tepe = {"korner": 1.4 + uzak * 0.13, "orta": 0.9 + uzak * 0.1, "seken top": 0.7}.get(b["tur"], 0.6 + uzak * 0.1)
            L.append(ucus(O, T, B, A, tepe, {"korner": 1.6, "orta": 1.1}.get(b["tur"], 0.25) * yan * min(1, uzak / 25)))
        if T < V - 1e-6:
            L.append({"tur": "ayakta", "g0": T, "g1": V, "oyuncu": golcu["id"], "p0": A, "p1": P})
    elif sahne["top"]["duran"]:
        L.append({"tur": "dur", "g0": 0, "g1": V, "p0": P})
    else:
        L.append({"tur": "ayakta", "g0": 0, "g1": V, "oyuncu": golcu["id"], "p1": P})
    sut = ucus(V, V + S, P, G)
    if b["tur"] == "serbest vuruş":                                       # top barajın üstünden geçsin
        t = S * s3.sik(9.3 / math.dist(P, G), 0.15, 0.8)
        sut["yercekimi"] = round(max(1.0, (2.65 - P[1] - (G[1] - P[1]) * t / S) / (YC / 2 * t * (S - t))), 3)
        sut["kavis"] = round(math.copysign(1.0, -P[2] or 1), 2)
    L.append(sut)
    vx, vz = (G[0] - P[0]) / S, (G[2] - P[2]) / S
    vy = (G[1] - P[1]) / S - YC / 2 * sut["yercekimi"] * S
    L.append({"tur": "fizik", "g0": round(V + S, 3), "g1": None, "p0": G, "v0": [round(vx * 0.85, 2), round(max(vy, -9) * 0.85, 2), round(vz * 0.85, 2)]})
    return L, (vx, vy, vz)


def top_yeri(L, g, konum):
    """Topun g anındaki yaklaşık yeri (hakemin yolu ve kaleci için)."""
    q = next((p for p in reversed(L) if g >= p["g0"] - 1e-6), L[0])
    if q["tur"] in ("ucus", "yer"):
        f = s3.sik((g - q["g0"]) / (q["g1"] - q["g0"]), 0, 1)
        return [s3.lerp(a, c, f) for a, c in zip(q["p0"], q["p1"])]
    if q["tur"] == "ayakta":
        x, z = konum(q["oyuncu"], g)
        return [x, TOP_R, z]
    return q["p0"]


def kaleci_kur(k, yol, P, G, S, V):
    """Yetişemeyen kaleci: top yanından geçerken uçuşu ya kısa kalır ya geç başlar. Yüzü topa dönüktür, yana uçar; şuttan en erken 0,2 sn sonra yerden kalkar."""
    kx, kz = t3.yol_konum(yol, V + S * 0.6)
    u = (G[0] - P[0], G[2] - P[2])
    L2 = u[0] ** 2 + u[1] ** 2
    f = ((kx - P[0]) * u[0] + (kz - P[2]) * u[1]) / L2
    if f < 0.12:                                                          # golcü kaleciyi geçmiş
        k["durus"] = "kaleci"
        return
    f = min(f, 1.0)
    bx, bz = P[0] + u[0] * f, P[2] + u[1] * f
    t = S * f
    by = P[1] + (G[1] - P[1]) * f + YC / 2 * t * (S - t)
    m = math.hypot(P[0] - kx, P[2] - kz) or 1.0
    on = ((P[0] - kx) / m, (P[2] - kz) / m)
    d = (bz - kz) * on[0] - (bx - kx) * on[1]                             # topun geçtiği yer kalecinin hangi yanında, ne kadar uzağında
    if abs(d) < 0.15:
        d = math.copysign(0.15, (G[2] - kz) * on[0] - (G[0] - kx) * on[1] or 1)
    yan, d = (-on[1] * math.copysign(1, d), on[0] * math.copysign(1, d)), abs(d)
    if d >= 2.0:
        uz, gec = min(d - 0.45, 2.75), 0.03
    else:                                                                 # yakından geçti: hamle geç kalır
        uz, gec = max(d + 0.9, 2.1), 0.3
    y = s3.sik(by * (0.9 if by < 2.2 else 0.95), 0.35, 2.1)
    k["durus"] = "kaleci"
    k["eylem"] = [{"tur": "ucus", "g": round(max(V + t + gec, V + 0.44), 3), "hedef": [round(kx + yan[0] * uz + on[0] * 0.3, 3), round(y, 3), round(kz + yan[1] * uz + on[1] * 0.3, 3)], "yon": round(yon_ac(*on), 1)}]


def sevinc_kur(O, golcu_id, yollar, kutla, son, tur="sevinc"):
    """Golden sonra: golcü köşeye koşar, en yakın dört arkadaşı peşinden gelir; koşular duran oyunculara çarpmaz.
    O: takım arkadaşları (kaleci hariç). tur: "dizkayma" golcü koşunun sonunda diz üstü kayarak durur, "yumruk" yavaşlayıp zıplar, indiği yerde kalır."""
    dizde = tur == "dizkayma"
    x0, z0 = yollar[golcu_id](kutla)
    yakin_ = sorted((o["id"] for o in O if o["id"] != golcu_id), key=lambda k: math.dist(yollar[k](kutla), (x0, z0)))[:4]
    duran = [f for k, f in yollar.items() if k != golcu_id and k not in yakin_]
    engel = [f(kutla + t) for f in duran for t in (0.3, 1.5)]
    taraf = 1 if z0 >= 0 else -1
    en = None
    for hx, hz in [(x, z * t) for t in (taraf, -taraf) for x in (45.5, 40.0, 33.0, 26.0) for z in (28.0, 24.0, 19.0)]:
        L = math.hypot(hx - x0, hz - z0)
        if L < 9:
            continue
        ux, uz = (hx - x0) / L, (hz - z0) / L
        yakin = [max(0.0, 2.0 - abs((x - x0) * uz - (z - z0) * ux)) for x, z in engel if -0.5 < (x - x0) * ux + (z - z0) * uz < min(L, 20) + 1]
        ceza = 3 * sum(yakin) + (0 if hz * taraf > 0 else 2.5) + abs(hx - 45.5) * 0.06 + max(0, 17 - L) * 0.15
        if en is None or ceza < en[0]:
            en = (ceza, hx, hz)
    _, hx, hz = en
    yolu = {golcu_id: [[kutla, x0, z0]]}
    x, z, v = x0, z0, 0.0
    aci = math.atan2(hz - z0, hx - x0)
    adim, n = 0.2, int((son - kutla) / 0.2) + 1
    for i in range(1, n + 1):
        t = i * adim
        if tur == "yumruk" and t > ZIP_AN - 0.75:
            v = max(ZIP_HIZ, v - 8.5 * adim) if t <= ZIP_AN + 0.5 else 0.0
        elif dizde and t > DIZ_AN:
            v = max(0.0, v - DIZ_YAVAS * adim)
        else:
            v = min(SEVINC_HIZ, v + SEVINC_IVME * adim)
        if not dizde and math.hypot(hx - x, hz - z) < 5:
            v = min(v, max(1.2, v - 9 * adim))
        x, z = x + math.cos(aci) * v * adim, z + math.sin(aci) * v * adim
        yolu[golcu_id].append([kutla + i * adim, x, z])
    for s, k in enumerate(yakin_):
        x, z = yollar[k](kutla)
        L, vx, vz = [[kutla, x, z]], 0.0, 0.0
        for i in range(1, n + 1):
            t = i * adim
            gx, gz = yolu[golcu_id][min(i, n)][1:]
            a = aci + math.pi + (-0.75, 0.7, -0.25, 0.3)[s]               # golcünün arkasında yelpaze
            r = (2.3, 2.7, 3.6, 4.3)[s]
            tx, tz = gx + math.cos(a) * r, gz + math.sin(a) * r
            if t < 0.3 + 0.16 * s:
                tx, tz = x, z
            dx, dz = tx - x, tz - z
            m = math.hypot(dx, dz) or 1.0
            hiz = min(6.6, m / 0.45)
            wx, wz = dx / m * hiz, dz / m * hiz
            for ex, ez in [f(kutla + t) for f in duran] + [yolu[j][min(i, n)][1:] for j in yolu]:         # duranlardan ve birbirinden kaçınır
                u = math.hypot(x - ex, z - ez) or 1e-3
                if u < 2.0:
                    wx, wz = wx + (x - ex) / u * (2.0 - u) * 9 + (z - ez) / u * (2.0 - u) * 3, wz + (z - ez) / u * (2.0 - u) * 9 - (x - ex) / u * (2.0 - u) * 3
            m = math.hypot(wx, wz)
            if m > 6.6:
                wx, wz = wx / m * 6.6, wz / m * 6.6
            kat = min(1.0, 9 * adim / (math.hypot(wx - vx, wz - vz) or 1e-6))
            vx, vz = vx + (wx - vx) * kat, vz + (wz - vz) * kat
            x, z = x + vx * adim, z + vz * adim
            L.append([kutla + t, x, z])
        yolu[k] = L
    for tur in range(24):                                                 # kalan çakışmalar: koşan yana kayar, yolu yumuşatılır
        oynadi = False
        for k in yakin_:
            L = yolu[k]
            for i in range(1, n + 1):
                for ex, ez in [f(L[i][0]) for f in duran] + [yolu[j][i][1:] for j in yolu if j != k]:
                    dx, dz = L[i][1] - ex, L[i][2] - ez
                    u = math.hypot(dx, dz) or 1e-3
                    if u < 1.3:
                        ileri = (L[i][1] - L[i - 1][1], L[i][2] - L[i - 1][2])
                        h = math.hypot(*ileri) or 1.0
                        nx, nz = -ileri[1] / h, ileri[0] / h              # koşu yönüne dik kaçış
                        if h < 0.15:
                            nx, nz = dx / u, dz / u
                        elif nx * dx + nz * dz < 0:
                            nx, nz = -nx, -nz
                        L[i][1] += nx * (1.36 - u)
                        L[i][2] += nz * (1.36 - u)
                        oynadi = True
            for e in (1, 2):
                q = [p[e] for p in L]
                for i in range(1, n):
                    L[i][e] = 0.2 * q[i - 1] + 0.6 * q[i] + 0.2 * q[i + 1]
        if not oynadi:
            break
    return yolu, math.degrees(aci), yakin_


def yum(x):
    x = s3.sik(x, 0, 1)
    return x * x * (3 - 2 * x)


def yorunge_sec(merkez, otekiler, aci0, aci1, pay=0.3, ornek=17):
    """Golcünün çevresinde dönen kameranın yolu: öbür oyuncular ne kameranın dibine girsin ne golcünün önünü kapatsın.
    Yarıçap, yükseklik, başlangıç ve bitiş açısı, dönüş yönü denenir. pay: çekimin başındaki uçuş (orada bakılmaz)."""
    yakin = [(x - merkez[0], z - merkez[1]) for x, z in otekiler if math.dist((x, z), merkez) < 8.5]
    en = None
    for yon, r0, r1, h0, h1, a0, a1 in itertools.product((0, 1), (6.0, 5.2, 4.5, 7.0), (4.2, 3.6, 3.1), (2.2, 2.9, 3.8), (1.05, 1.6, 2.3), (0, -30, 24), (0, 22, -20, 45)):
        b0, b1 = (aci0 + a0, aci1 + a1) if yon == 0 else (aci0 - 100 + a0, aci1 + 360 - 48 - a1)
        ceza = 0.05 * abs(r0 - 6) + 0.1 * abs(r1 - 4.2) + 0.07 * (h0 - 2.2) + 0.14 * (h1 - 1.05) + 0.002 * abs(a0) + 0.003 * abs(a1) + 0.3 * yon + max(0, 150 - abs(b1 - b0)) * 0.012
        for i in range(ornek):
            if en is not None and ceza >= en[0]:
                break
            f = pay + (1 - pay) * i / (ornek - 1)
            u = yum(f)
            a = math.radians(s3.lerp(b0, b1, 0.55 * f + 0.45 * u))
            r, h = s3.lerp(r0, r1, u), s3.lerp(h0, h1, u)
            cx, cz = math.cos(a) * r, math.sin(a) * r
            for x, z in yakin:
                t = 1 - (x * cx + z * cz) / (r * r)                       # 0: kamerada, 1: golcüde
                yan, uzak = abs(x * cz - z * cx) / r, t * r
                if -0.3 < uzak < r - 0.7 and s3.lerp(h, 1.0, max(t, 0)) < 2.0:
                    if yan < 0.55:                                        # golcünün önünde
                        ceza += 0.22
                    elif uzak < 2.6 and yan < 0.45 + uzak * 0.75:         # kadrajın kenarında kocaman
                        ceza += 0.12 * (2.9 - uzak)
        if en is None or ceza < en[0]:
            en = (ceza, {"yaricap": [r0, r1], "yuk": [h0, h1], "aci": [round(b0, 1), round(b1, 1)]})
    return en[1], round(en[0], 2)


def kale_sec(P, G, otekiler, kaleci):
    """Kalenin arkasındaki kameranın yeri: vuran ne direğin ne başka bir oyuncunun arkasında kalsın. otekiler: vuruş anındaki yerleri,
    kaleci: vuruştan gole kadar geçtiği yerler. Dönüş: baştaki ve sondaki [x, y, z]."""
    en = None
    for z0, (x0, y0) in itertools.product([i * 0.5 for i in range(-13, 14)], ((58.3, 1.9), (57.6, 1.55), (59.0, 2.1))):
        u = math.hypot(P[0] - x0, P[2] - z0)
        dx, dz = (P[0] - x0) / u, (P[2] - z0) / u
        ceza = 0.07 * abs(z0 - s3.sik(P[2] * 0.3, -3, 3)) + 2.4 * max(0.0, 0.6 - abs(abs(z0 + dz / dx * (KALE_X - x0)) - 3.66))
        for (x, z), agir in [(q, 1.0) for q in otekiler] + [(q, 1.6 / len(kaleci)) for q in kaleci]:
            boy, yan = (x - x0) * dx + (z - z0) * dz, abs((x - x0) * dz - (z - z0) * dx)
            if 0 < boy < u - 0.4 and yan < 0.95:
                ceza += agir * (0.95 - yan) * (1.6 if yan < 0.45 else 0.8)
        if en is None or ceza < en[0]:
            en = (ceza, [x0, y0, z0], u)
    _, bas, u = en
    return bas, [57.2, 1.45, round(s3.lerp(bas[2], G[2] * 0.45 - math.copysign(1.0, G[2] or 1), 0.45), 2)], u


def kaynakli_yazi(L, kaynak=""):
    """["pasın çıkışı", "şut noktası", …] → ekrandaki sade cümle."""
    ad = {"pasın çıkışı": "pasın yeri", "şut noktası": "şutun yeri", "kale izdüşümü": "golün girdiği yer"}
    L = [ad.get(x, x) for x in L]
    if L[:2] == ["pasın yeri", "şutun yeri"]:
        L[:2] = ["pasın ve şutun yeri"]
    return (", ".join(L[:-1]) + " ve " + L[-1] if len(L) > 1 else L[0]) + (" örnek veriden, gerçek maç değil" if "gerçek maç değil" in kaynak else " gerçek maç verisinden")


def hakem_yolu(L, konum, kisiler, son, yan):
    """Topu 10–12 metre geriden izleyen hakem; oyunculara en uzak kalan yan seçilir."""
    en = None
    for dx, dz in ((-11, 7), (-11, -7), (-13, 3), (-13, -3), (-9, 11), (-9, -11), (-16, 0)):
        x = z = None
        yol = []
        for i in range(int(son / 0.4) + 1):
            g = i * 0.4
            t = top_yeri(L, g, konum)
            hx, hz = s3.sik(t[0] + dx, -45, 42), s3.sik(t[2] * 0.45 + dz, -28, 28)
            if x is None:
                x, z = hx, hz
            m = math.hypot(hx - x, hz - z)
            f = min(1.0, 5.5 * 0.4 / m) if m > 1e-6 else 0
            x, z = x + (hx - x) * f * 0.7, z + (hz - z) * f * 0.7
            if not yol or g > yol[-1][0]:
                yol.append([round(g, 2), round(x, 2), round(z, 2)])
        uzak = min(math.dist(konum(k, g), (a, b)) for g, a, b in yol for k in kisiler)
        puan = min(uzak, 4) + (0.4 if dz * yan < 0 else 0)
        if en is None or puan > en[0]:
            en = (puan, yol)
    return en[1]


def takim_yap(t, seyirci=False):
    """Maç dosyasındaki forma: ikinci renk birinciyle aynıysa şeritler koyu olur."""
    r, r2 = t["renk"], t["renk2"]
    serit = r2 if r2.lower() != r.lower() else ("#1B2230" if s3.parlaklik(r) > 0.5 else "#FFFFFF")
    if seyirci:
        return {"renk": r, "renk2": serit}
    return {"renk": r, "renk2": serit, "desen": t["desen"], "sort": t["sort"], "corap": t["corap"]}


def film_kur(h, isik=None, sevinc=None, kisa=None):
    """h: tekrar3d.gol_hazirla() sonucu, isik: hava.isik_sec() sonucu (yoksa gece), sevinc: SEVINC anahtarı (yoksa dakikaya göre değişir),
    kisa: sayı verilirse 12 saniyelik biçim (atak ve gol, tek tekrar açısı, sevinç); açı sayıya göre değişir. Dönüş: S (motorun okuduğu veri) ve kontrol anları."""
    st, pozlama, hava = isik or ({"isik": "gece"}, 1.0, {"yazi": ""})
    sahne, takimlar, kaleci_renk, side_a, sut, olay, metin, kendi = (h[k] for k in ("sahne", "takimlar", "kaleci_renk", "side_a", "sut", "olay", "metin", "kendi"))
    marka, kaynakli = s3.buyuk(ayar("marka") or ""), h["kayit"]["kaynakli"]
    pano = ([marka] if marka else []) + ["3D GOL TEKRARI", "FUTBOL TAKTİK MASASI"]
    Z, b = sahne["zaman"], sahne["bilgi"]
    V, O, T, SS = Z["varis"], Z["orta"], Z["alim"], Z["sut_sure"]
    gol = round(V + SS, 3)
    son = round(gol + (4.4 if not kendi else 2.6), 3)
    side_d = "away" if side_a == "home" else "home"
    kafa = sahne["kafa"]
    sol = "left" in str(sut.get("body_part") or "").lower()
    P = [round(t3.u2x(sahne["nokta"][0]), 3), KAFA_Y if kafa else TOP_R, round(t3.v2z(sahne["nokta"][1]), 3)]
    G = [KALE_X, round(s3.sik(TOP_R + sahne["hedef"][1] / 100 * 2.44, TOP_R, 2.3), 3), round(s3.sik(t3.v2z(sahne["hedef"][0]), -3.5, 3.5), 3)]
    zincir = [z for z in olay.get("sequence") or [] if isinstance(z, dict)]
    golcu = next(o for o in sahne["oyuncular"] if o["rol"] == "golcu")
    pasci = next((o for o in sahne["oyuncular"] if o["rol"] == "asistci"), None)
    tac = bool(pasci) and any(z.get("event") == "throw-in" and z.get("player") == pasci["ad"] for z in zincir[-3:])

    # --- oyuncular
    y = {o["id"]: o["y"] for o in sahne["oyuncular"]}

    def konum(k, g):
        return t3.yol_konum(y[k], g)
    S = {"surum": 1, "genislik": 1920, "yukseklik": 1080, "tohum": 1913, "g0": 0, "g1": son, "oyuncular": [],
         "takimlar": {"a": takim_yap(takimlar[side_a]), "b": takim_yap(takimlar[side_d]),
                      "ka": {"renk": kaleci_renk[side_a], "renk2": "#15181C", "sort": kaleci_renk[side_a], "corap": kaleci_renk[side_a]},
                      "kb": {"renk": kaleci_renk[side_d], "renk2": "#15181C", "sort": kaleci_renk[side_d], "corap": kaleci_renk[side_d]},
                      "h": {"renk": "#14171A", "renk2": "#D9FF3B", "sort": "#14171A", "corap": "#14171A"}}}
    S["top"], hiz = top_kur(sahne, golcu, pasci, P, G, tac)
    S["top"][-1]["g1"] = son
    dur_an = V + 1.5
    for o in sahne["oyuncular"]:
        a = o["t"] == side_a
        s = {"id": o["id"], "takim": ("ka" if a else "kb") if o["k"] else ("a" if a else "b"), "ad": soyad(o["ad"]),
             "yol": ornekle(o["y"], 0, dur_an), "durus": "dur" if a else "hazir"}
        if o["no"] != "":
            s["no"] = o["no"]
        if o["k"]:
            s["kaleci"] = True
        S["oyuncular"].append(s)
    kisi = {o["id"]: o for o in S["oyuncular"]}
    gs = kisi[golcu["id"]]
    if sahne["vurus"]:
        yon = yon_ac(G[0] - P[0], G[2] - P[2]) if not kendi else yon_ac(P[0] - 40, 0.01)
        if kafa and pasci:                                                # ortaya yarım dönük: top arkadan gelirse gövdeden geçmesin
            bas = S["top"][0].get("p1") or S["top"][0]["p0"]
            fark = (yon_ac(bas[0] - P[0], bas[2] - P[2]) - yon + 180) % 360 - 180
            yon += math.copysign(min(0.35 * abs(fark) + max(0, abs(fark) - 100) * 0.6, 95), fark)
        e = {"tur": "kafa" if kafa else "sut", "g": V, "hedef": P, "yon": round(yon + (0 if kafa else 18 if sol else -18), 1)}
        if sol and not kafa:
            e["ters"] = True
        gs["eylem"] = [e]
    if golcu["id"] in y:
        gs["durus"] = "hazir"
    if pasci:
        ps, B = kisi[pasci["id"]], S["top"][0].get("p1") or S["top"][0]["p0"]
        A = S["top"][1]["p1"]
        uzak = math.hypot(A[0] - B[0], A[2] - B[2])
        if tac:
            ps["durus"] = [[0, "tac"], [O, "dur", 0.35]]
            ps["yol"] = [[0, B[0], B[2] + math.copysign(0.25, B[2])]]
            ps["yon"] = round(yon_ac(A[0] - B[0], A[2] - B[2]), 1)
        else:
            sola = B[2] < 0                                               # kanattan dıştaki ayak: sol kanatta sol
            uzun = b["tur"] in ("korner", "orta", "seken top") or uzak >= 28
            yon = yon_ac(A[0] - B[0], A[2] - B[2]) + ((18 if sola else -18) if uzun else (-12 if sola else 12))
            ps["eylem"] = [{"tur": "sut" if uzun else "pas", "g": O, "hedef": B, "yon": round(yon, 1), **({"ters": True} if sola else {})}]
    kal = next((o for o in sahne["oyuncular"] if o["k"] and o["t"] == side_d and o is not golcu), None)
    if kal:
        kaleci_kur(kisi[kal["id"]], kal["y"], P, G, SS, V)
    if b["tur"] == "serbest vuruş":                                       # barajdakiler
        for o in S["oyuncular"]:
            if o["takim"] == "b" and abs(math.dist(konum(o["id"], V), (P[0], P[2])) - 9.3) < 0.9 and y[o["id"]][-1][0] - V < 1.5:
                o["durus"], o["yon"] = [[0, "baraj"], [gol + 0.7, "bekle", 0.5]], round(yon_ac(P[0] - o["yol"][0][1], P[2] - o["yol"][0][2]), 1)

    # --- golden sonra
    kutla = round(gol + 0.4, 3)
    sev_aci, S["gol"] = 0, {"g": round(gol + min(0.16, 1.8 / max(hiz[0], 8)), 3), "y": round(s3.sik(G[1] + hiz[1] * 0.06, 0.1, 2.2), 2), "z": G[2], "guc": round(s3.sik(math.hypot(*hiz) / 32, 0.45, 1), 2)}
    S["olaylar"] = [{"g": round(gol + 0.15, 3), "takim": "a" if side_a == "home" else "b"}]
    if not kendi:
        yollar = {o["id"]: (lambda g, k=o["id"]: konum(k, min(g, dur_an))) for o in sahne["oyuncular"]}
        sevinc = SEVINC.get(sevinc) or ("dizkayma", "sevinc", "dizkayma", "yumruk")[(int(olay.get("minute") or 0) * 3 + 1) % 4]
        yeni, sev_aci, pes = sevinc_kur([o for o in S["oyuncular"] if o["takim"] == "a"], golcu["id"], yollar, kutla, son, sevinc)
        for k, L in yeni.items():
            o = kisi[k]
            o["yol"] = [q for q in o["yol"] if q[0] < kutla - 0.1] + [[round(v, 3) for v in q] for q in L]
            o.setdefault("eylem", [])
            if k == golcu["id"]:
                o["eylem"].append({"tur": sevinc, "g": round(kutla + {"dizkayma": DIZ_AN + 0.1, "sevinc": 0.35, "yumruk": ZIP_AN}[sevinc], 2), **({"yon": round(yon_ac(math.cos(math.radians(sev_aci)), math.sin(math.radians(sev_aci))), 1), "tutYon": 60} if sevinc != "sevinc" else {})})
                o["basTop"] = kutla                                       # sonra önüne bakar
                continue
            o["basKisi"] = [round(kutla + 0.2, 3), golcu["id"]]
            if k == pes[0]:
                o["eylem"].append({"tur": "sevinc", "g": round(kutla + 0.8, 2)})
        S["_yolu"] = yeni[golcu["id"]]
    rakip = sorted((o for o in S["oyuncular"] if o["takim"] == "b" and isinstance(o["durus"], str)), key=lambda o: math.dist(konum(o["id"], gol), (P[0], P[2])))
    for i, o in enumerate(rakip):
        o["durus"] = [[0, "hazir"], [round(gol + 0.55 + 0.13 * i, 2), ("eller_basta", "bekle", "dur")[i % 3], 0.6]]

    # --- hakem
    S["oyuncular"].append({"id": "hakem", "takim": "h", "yol": hakem_yolu(S["top"], konum, list(y), gol, 1 if P[2] >= 0 else -1), "durus": [[0, "dur"], [round(gol + 0.9, 2), "isaret", 0.4]]})

    # --- çekimler
    C, K, I, gid = [], [], [], golcu["id"]

    def ekle(**c):
        c["t0"] = round(sum(q["sure"] for q in C), 3)
        c["sure"] = round(c["sure"], 3)
        C.append(c)
        return c["t0"]

    def katman(tur, t0, t1, metin="", **ek):
        K.append({"id": f"k{len(K) + 1}", "tur": tur, "t0": round(t0, 3), "t1": round(t1, 3), "metin": metin, **ek})
    tam = kisa is None
    g0 = max(0.0, min(O - (1.3 if tam else 0.5), V - (3.4 if tam else 2.2)) if pasci else V - (3.4 if tam else 2.2))
    q = S["top"][-3]                                                      # gelen topun hızı: donma anında top ayağın / alnın dibinde olsun
    gelis = {"ucus": 1.0, "yer": 0.65}.get(q["tur"], 0) * math.dist(q["p0"], q["p1"]) / (q["g1"] - q["g0"]) if q.get("p1") and q.get("p0") else 0
    don = V - min(0.03, 0.12 / max(gelis, 1)) if tam else gol + 0.55      # kısa biçimde yayın çekimi golü de gösterir
    atak = don - g0
    hizi = max(1.0, atak / (7.5 if tam else 5.5))
    t_atak = ekle(ad="yayin", sure=atak / hizi, g=[round(g0, 3), round(don, 3)], altKare=20,
                  kam={"tur": "yayin", "x": 46, "taraf": 1, "fov": [23, 18], "yuk": 18, "uzak": 32, "takip": 0.6} if sahne["top"]["duran"] and not pasci else
                      {"tur": "yayin", "x": 40, "taraf": 1, "fov": [30, 17], "yuk": 18, "uzak": 32, "takip": [0.3, 0.92]} if sahne["top"]["duran"] else   # korner: atan da ceza alanı da görünsün
                      {"tur": "yayin", "x": 34, "taraf": 1, "fov": [21, 16], "yuk": 18, "uzak": 32, "takip": 0.9})
    if pasci:
        katman("isim", t_atak + 0.25, t_atak + max(1.15, min(atak, O - g0 + 0.9) / hizi), pasci["ad"], kim=pasci["id"])
    bas_g = t_atak + max(0.3, (T - g0 - 0.5) / hizi if pasci else 0.3)

    if not tam:
        katman("isim", bas_g, t_atak + (V + 0.5 - g0) / hizi, metin["golcu_etiket"], kim=gid, sinif="ana")
    # zaman durur, kamera golcünün çevresine uçar
    e_aci = math.degrees(math.atan2(-(G[2] - P[2]), -(G[0] - P[0])))
    e_aci = (e_aci - 360 if e_aci > 0 else e_aci) + 24
    bak = [1.35, 1.35] if kafa else [1.0, 0.95]
    donus, S["_kapali"] = yorunge_sec(konum(gid, V), [konum(k, V) for k in y if k != gid], 78, e_aci)
    t_don = t_atak + 2.6
    if tam:
        t_don = ekle(ad="yorunge", sure=5.0, g=round(don, 3), gecis=1.7, yay=1.5, diyafram=[0.012, 0.03], odak=f"oyuncu:{gid}",
                     kam={"tur": "yorunge", "merkez": f"oyuncu:{gid}", **donus, "bakYuk": bak, "fov": 43 if kafa else 40, "kes": 1.1})
        katman("isim", bas_g, t_don + 5.0, metin["golcu_etiket"], kim=gid, sinif="ana")
        uzak = math.hypot(KALE_X - P[0], P[2])
        if not kendi:
            for i, h in enumerate([f"KALEYE <b>{uzak:.0f}</b> m"] + ([f"xG <b>{metin['xg']}</b>"] if metin.get("xg") else [])):
                katman("olcu", t_don + 1.5 + 0.35 * i, t_don + 5.0, html=f"<span>{h}</span>", sinif=f"o{i}")
            I += [{"tur": "alan", "t0": t_don + 1.3, "t1": t_don + 4.9, "p": [[P[0], P[2]], [KALE_X, -3.66], [KALE_X, 3.66]], "opak": 0.3}]
            I += [{"tur": "cizgi", "t0": t_don + 1.3, "t1": t_don + 4.9, "a": [P[0], P[2]], "b": [KALE_X, s * 3.66]} for s in (-1, 1)]

    ucan = bool(kal and kisi[kal["id"]].get("eylem"))
    aci = ("top", "kale", "goz") if tam else ("kale",) if kendi or (kisa % 3 == 1 and not ucan) else (("kale", "goz", "top")[kisa % 3],)
    t_vur, t_gol = V - min(0.03, 0.12 / max(gelis, 1)), t_atak + (gol - g0) / hizi + 0.1
    t_top = t_kale = t_goz = None
    if "top" in aci:
        t_top = ekle(ad="top", sure=2.7, g=[[0, round(t_vur, 3)], [0.3, V], [0.82, gol], [1, round(gol + 0.25, 3)]], **({"gecis": 0.95} if tam else {}), enstantane=round(1 / 90, 5), kam={"tur": "top", "uzak": [2.3, 2.0], "yuk": [0.34, 0.45], "fov": 56, "kes": 1.0, "sil": [gid, round(V + 0.03, 3)]})
        I.append({"tur": "iz", "t0": t_top, "t1": t_top + 2.7, "geri": 0.5, "g0": V, "kalin": 0.032})
        katman("baslik", t_top + 0.55, t_top + 2.5, "TOPUN ARKASINDAN")
    uz = 1.4 if kendi else 0.0
    if "kale" in aci:
        kal_yol = [konum(kal["id"], V)] + [e["hedef"][::2] for e in kisi[kal["id"]].get("eylem") or [] if e.get("hedef")] if kal else [(51.5, 0.0)]
        kb, ks, uzak_k = kale_sec(P, G, [konum(k, V) for k in y if k != gid and (not kal or k != kal["id"])], kal_yol)
        fk = round(s3.sik(math.degrees(2 * math.atan(1.8 / 0.27 / 2 / uzak_k)), 24, 44), 1)                     # vuran başta kadrajın dörtte biri boyunda
        t_kale = ekle(ad="kale", sure=3.5 + uz, g=[[0, round(V - 0.24, 3)], [0.18, round(V + 0.02, 3)], [0.62 if not kendi else 0.47, round(gol + 0.12, 3)], [1, round(gol + (1.3 if not kendi else 1.9), 3)]],
                      kam={"tur": "anahtar", "kes": 0.8, "k": [{"s": 0, "konum": kb, "hedef": [round(P[0] + 0.8, 2), 1.05, round(s3.lerp(P[2], G[2], 0.06), 2)], "fov": fk},
                                                               {"s": 0.2, "konum": kb, "hedef": [round(P[0] + 1.6, 2), 1.05, round(s3.lerp(P[2], G[2], 0.12), 2)], "fov": round(fk * 1.06, 1)},
                                                               {"s": 0.62, "konum": [round(s3.lerp(p, q, 0.7), 2) for p, q in zip(kb, ks)], "hedef": [49.0, 1.05, round(G[2] * 0.6 + P[2] * 0.1, 2)], "fov": 50},
                                                               {"s": 1, "konum": ks, "hedef": [50.2, 0.95, round(G[2] * 0.7, 2)], "fov": 52}]})
        t_kg = t_kale + (0.62 if not kendi else 0.47) * (3.5 + uz) + 0.15
        t_gol = t_kg if tam else t_gol
        katman("baslik", t_kale + 0.15, t_kg - 0.1, "KALENİN ARKASINDAN")
    if "goz" in aci and ucan:
        t_goz = ekle(ad="goz", sure=3.3, g=[[0, round(V - 0.55, 3)], [0.8, gol], [1, round(gol + 0.3, 3)]], enstantane=round(1 / 110, 5), kam={"tur": "goz", "kim": kal["id"], "fov": [46, 60], "geri": 0.26})
        katman("baslik", t_goz + 0.15, t_goz + 3.0, "KALECİNİN GÖZÜNDEN")
        if math.dist((P[0], P[2]), konum(kal["id"], V)) > 7:                    # uzaktaki vuran seçilsin
            katman("isim", t_goz + 0.15, t_goz + 2.64 * min(1.0, 0.8 / (gol + 0.53 - V)), metin["golcu_etiket"], kim=gid, sinif="ana")
    if not kendi:
        a = sev_aci
        dizde = sevinc == "dizkayma"
        g_sev = [round(kutla + (0.6 if dizde else 0.45), 3), round(min(son - 0.1, kutla + (3.7 if dizde else 3.4)), 3)]
        r_sev, a_sev = ([5.0, 3.5], [40, 12]) if dizde else ([4.6, 3.7], [34, 8])

        def onu_kapanan(s):                                               # kamerayla golcü arasına ya da merceğin dibine giren var mı
            top_ = 0.0
            for i in range(25):
                f = i / 24
                g = s3.lerp(*g_sev, f)
                gx, gz = yolda(kisi[gid]["yol"], g)
                w = math.radians(a + s * s3.lerp(*a_sev, 0.55 * f + 0.45 * yum(f)))
                r = s3.lerp(*r_sev, yum(f))
                kx, kz = gx + math.cos(w) * r, gz + math.sin(w) * r
                for o in S["oyuncular"]:
                    if o["id"] == gid:
                        continue
                    ox, oz = yolda(o["yol"], g)
                    boy = max(0.0, min(1.0, ((ox - kx) * (gx - kx) + (oz - kz) * (gz - kz)) / (r * r)))
                    u = math.dist((ox, oz), (kx + (gx - kx) * boy, kz + (gz - kz) * boy))
                    if boy < 0.9:
                        top_ += max(0.0, 1.0 - u / (0.75 if boy > 0 else 1.1))
            return top_
        yan_sev = min((1, -1), key=lambda s: onu_kapanan(s) - (0.4 if s > 0 else 0))
        t_sev = ekle(ad="sevinc", sure=4.2 if dizde else 3.6, g=g_sev, diyafram=0.014, odak=f"oyuncu:{gid}",
                     kam={"tur": "yorunge", "merkez": f"oyuncu:{gid}", "yaricap": r_sev, "yuk": [1.0, 0.42] if dizde else [1.05, 1.3], "aci": [round(a + yan_sev * q, 1) for q in a_sev], "bakYuk": [1.1, 0.74] if dizde else 1.12, "fov": 42, "kes": 0.9})
        t_kart = t_sev + 0.5
    else:
        t_kart = t_kale + 2.6
    sure = round(sum(c["sure"] for c in C), 3)

    # --- sabit yazılar
    e, tk = html.escape, metin["takimlar"]
    for t0, t1, skor in ((0.2, t_gol + 0.35, metin["skor_once"]), (t_gol, 1e6, metin["skor_sonra"])):
        katman("skor", t0, t1, html=f'<div class="ust-satir">{e(metin["ust"])}</div><div class="skor-satir"><span class="tk ev">{e(tk["home"])}</span><b>{e(skor)}</b><span class="tk dep">{e(tk["away"])}</span></div>')
    if hava.get("yazi"):                                                   # ışık golün gerçek saatinden ve havasından geldi
        katman("hava", 0.5, t_don + 0.9, html=f'<span><b>MAÇIN SAATİ VE HAVASI</b> · {e(hava["yazi"])}</span>')
    katman("temsil", 0.45, 4.2, html=f'<span><b>TEMSİLİ CANLANDIRMA</b><small>{e(kaynakli_yazi(kaynakli, metin["kaynak"]))}</small></span>')
    katman("temsil", 4.2, 1e6, gir=0.05, html="<span><b>TEMSİLİ CANLANDIRMA</b></span>")
    katman("kart", t_kart, 1e6, gir=0.5, html=f'<div class="k-ust">{e(metin["kart_ust"])}</div><div class="k-ad">{e(metin["golcu"])}</div><div class="k-sat">{metin["kart_satir"]}</div><div class="k-kaynak">Kaynak: {e(metin["kaynak"])}</div>')
    S["_canli"] = {"es": {**({"kaleci": kal["id"]} if kal else {}), "vuran": gid}, "olay": {"vurusG": V, "temasG": round(gol - 0.01, 3), "temas": G, "top0": P, "once": False},
                   "g0": round(g0, 3), "plan": {"olay": {"vurusYeri": P}}}          # canli.py okur
    S.update(cekimler=C, katman=K, isaret=I, film={}, sure=sure, pozlama=pozlama, stadyum={"cim": CIM, **st, "pano": pano, "takimlar": {"a": takim_yap(takimlar["home"], True), "b": takim_yap(takimlar["away"], True)}})
    anlar = [t_atak + (O - g0) / hizi if pasci else 1.0, t_atak + ((atak - 0.1) if tam else V - g0) / hizi] + ([t_don + 2.6, t_don + 4.6] if tam else []) + ([t_top + 1.9] if t_top is not None else []) + [t_gol] + ([t_kale + 3.1] if t_kale is not None else [])
    anlar = sorted(anlar + ([t_goz + 2.3] if t_goz is not None else []) + ([t_sev + 1.6, t_sev + 2.6] if not kendi else []) + [sure - 0.4])
    return S, ",".join(f"{x:.2f}".rstrip("0").rstrip(".") for x in anlar)


def css(takimlar):
    return f"""  .skor {{ left: 72px; top: 56px; }}
  .skor .ust-satir {{ display: table; font-family: "JetBrains Mono", monospace; font-weight: 700; font-size: 26px; letter-spacing: 0.08em; color: var(--vurgu); background: var(--cam); padding: 6px 14px 7px; border-radius: 6px; }}
  .skor .skor-satir {{ margin-top: 10px; display: inline-flex; align-items: center; gap: 16px; background: #0D1519; border-radius: 10px; padding: 10px 18px; border: 1px solid rgba(255,255,255,0.14); }}
  .skor .tk {{ font-weight: 800; font-size: 31px; padding: 2px 12px; border-radius: 6px; }}
  .skor .tk.ev {{ {t3.rozet_css(takimlar['home'])} }}
  .skor .tk.dep {{ {t3.rozet_css(takimlar['away'])} }}
  .skor b {{ font-weight: 800; font-size: 36px; color: var(--acik); min-width: 92px; text-align: center; font-variant-numeric: tabular-nums; }}
  .hava {{ left: 72px; top: 188px; }}
  .hava span {{ display: block; font-family: "JetBrains Mono", monospace; font-weight: 700; font-size: 26px; letter-spacing: 0.02em; color: var(--acik); background: var(--cam); padding: 8px 14px; border-radius: 6px; }}
  .hava b {{ color: var(--vurgu); }}
  .temsil {{ left: 72px; bottom: 34px; }}
  .temsil span {{ display: block; font-weight: 600; color: var(--acik); background: var(--cam); border-left: 5px solid var(--vurgu); padding: 10px 18px 11px; border-radius: 5px; }}
  .temsil b {{ display: block; font-family: "JetBrains Mono", monospace; font-size: 28px; font-weight: 700; letter-spacing: 0.05em; line-height: 1.2; color: var(--vurgu); }}
  .temsil small {{ display: block; margin-top: 4px; font-size: 27px; line-height: 1.2; }}
  .baslik {{ left: auto; right: 72px; bottom: auto; top: 60px; font-size: 62px; text-align: right; }}
  .baslik::before {{ margin-left: auto; }}
  .olcu {{ left: 72px; }}
  .olcu.o0 {{ top: 640px; }}
  .olcu.o1 {{ top: 752px; }}
  .olcu span {{ font-weight: 800; font-size: 44px; color: var(--acik); background: var(--cam); border-left: 7px solid var(--vurgu); padding: 12px 24px 14px 20px; border-radius: 6px; display: block; }}
  .olcu b {{ font-weight: 900; font-size: 60px; color: var(--vurgu); font-variant-numeric: tabular-nums; }}
  .kart {{ right: 72px; bottom: 34px; width: 500px; box-sizing: border-box; background: rgba(9,14,17,.86); border-radius: 14px; padding: 24px 28px; border: 1px solid rgba(255,255,255,0.14); color: var(--acik); white-space: normal; }}
  .kart .k-ust {{ font-family: "JetBrains Mono", monospace; font-weight: 700; font-size: 27px; letter-spacing: 0.1em; color: var(--vurgu); }}
  .kart .k-ad {{ margin-top: 6px; font-weight: 900; font-size: 56px; line-height: 1.05; }}
  .kart .k-sat {{ margin-top: 10px; font-size: 30px; line-height: 1.25; font-weight: 500; }}
  .kart .k-sat b {{ font-weight: 800; color: var(--vurgu); }}
  .kart .k-kaynak {{ margin-top: 12px; font-size: 24px; line-height: 1.2; font-weight: 500; color: rgba(242,245,247,0.8); }}
"""


def yaz(out, h, isik=None, sevinc=None, kisa=None):
    """Projeyi yazar; dönüş: (index.html yolu, kontrol anları, süre)."""
    S, anlar = film_kur(h, isik, sevinc, kisa)
    out.mkdir(parents=True, exist_ok=True)
    hf = s3.proje_yaz(S, None, out, "3D gol tekrarı", "tekrar3d", css(h["takimlar"]), None)
    p0 = S["top"][-2]["p0"]
    kayit = {**h["kayit"], "motor": "stadyum", "kontrol_anlari": anlar, "hesaplanan": {"kaleye_uzaklik_m": round(math.hypot(KALE_X - p0[0], p0[2]), 1), "isik": isik[2] if isik else None}, "sahne": S}
    (out / "tekrar3d_sahne.json").write_text(json.dumps(kayit, ensure_ascii=False, indent=1), encoding="utf-8", newline="\n")
    return hf / "index.html", anlar, S["sure"]
