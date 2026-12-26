"""Arabanın C karar kodunu (mantik.dll) rastgele odalarda sürer, her anın sensörlerini ve motor kararını yazar (25 Aralık 2026, Claude).
Kullanım: python -X utf8 hareket_kayit.py <çıktı klasörü>   sonra: node hareket.mjs <çıktı klasörü>"""
import ctypes as C
import json
import random
import sys
from array import array
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "cip/pc_deneme"))
from dene import rastgele_oda  # noqa: E402
from sahte_araba import KOD, Araba, D, Motor, Olay, Oda  # noqa: E402

ALAN = ["us", "sol_takili", "sag_takili", "sol_mm", "sag_mm", "anahtar_var", "on_sol", "on_sag", "arka", "aci_var", "aci", "aci_hizi", "yol_var", "yol_cm", "akim_var", "akim_ma", "pil_v", "devrik", "carpti"]
EN = len(ALAN) + 3                                            # bir anın boyu: sensörler + motor sol, sağ, fren


class Kayitli(Araba):
    """Araba'nın aynısı; her adımda sensörleri, motor çıkışını, olayları ve verilen komutları saklar."""
    def __init__(s, *a, **k): s.satir, s.emir, s.olan = array("d"), [], []; super().__init__(*a, **k)
    def hal(s): return [float(getattr(s.d, a)) for a in ALAN]
    def adim(s, dt=.01):
        s.t += dt; s.duy(dt)
        if s.takili["akim"]: s.d.akim_var = 1; s.d.akim_ma = s.r.uniform(100, 900)
        if s.devrik_an and s.t > s.devrik_an: s.d.devrik = 1
        m = Motor(); D.hareket_adim(s.h, C.byref(s.d), C.byref(m)); s.satir.extend(s.hal() + [m.sol, m.sag, m.fren]); s.m = m; s.yuru(m, dt)
        o = Olay()
        while D.hareket_olay_al(s.h, C.byref(o)): s.olan.append([len(s.satir) // EN - 1, o.kod, o.a, o.b, o.metin.decode("utf-8")])
    devrik_an = 0
    def emret(s, tur, *a):
        s.emir.append([len(s.satir) // EN, tur, list(a), s.hal()])
        if tur == "k": return s.baslat(a[0])
        if tur == "dur": D.hareket_dur(s.h, C.byref(s.d), a[0].encode())
        if tur == "elle": D.hareket_elle(s.h, C.byref(s.d), *a)


def program(r):
    ol = lambda: r.choice(["", f" {r.randint(5, 250)} cm", f" {r.randint(1, 6)} sn"])
    p = [r.choice([f"ileri{ol()}", f"geri{ol()}", f"sag {r.randint(5, 360)}", f"sol {r.randint(5, 360)}", "sag", "sol", f"hiz {r.choice(['yavas', 'normal', 'hizli'])}", "isik yak", "isik mavi", f"gez {r.randint(5, 25)} sn", "dur"]) for _ in range(r.randint(1, 4))]
    return "; ".join(p)


cikti = Path(sys.argv[1]); cikti.mkdir(parents=True, exist_ok=True); bas, veri = [], array("d")
for k in range(150):
    r = random.Random(9000 + k); oda, x, y, t = rastgele_oda(5000 + k) if k % 5 else (Oda(900, 900), 450, 450, 0)
    takili = [{}, dict(anahtar=0, sarsinti=1), dict(anahtar=0, sarsinti=1, yol=0), dict(sol=0, anahtar=0, aci=0, yol=0), dict(akim=1), dict(yol=0), dict(anahtar=0, sarsinti=1, aci=0)][k % 7]
    a = Kayitli(oda, x, y, t, tohum=k, takili=takili, ayar=dict(sikisma_ma=850.0) if takili.get("akim") else {}); a.patinaj = r.choice([0, 0, .5]); a.devrik_an = 40 if k % 29 == 7 else 0
    a.emret("k", f"gez {r.randint(20, 60)} sn" if k % 2 else program(r)); sonraki = r.uniform(2, 14)
    while a.t < 60:
        if a.t > sonraki or (not a.suruyor() and r.random() < .02):
            sonraki = a.t + r.uniform(1, 14); q = r.random()
            if q < .55: a.emret("k", program(r))
            elif q < .72: a.emret("k", r.choice(["hiz hizli", "hiz yavas", "isik kirmizi", "yapamam", "hiz normal; isik yesil"]))
            elif q < .80: a.emret("dur", "dur komutu")
            elif q < .90: v = r.randint(35, 70); a.emret("elle", *r.choice([(v, v), (-v, -v), (v, -v), (-v, v), (0, 0)]), 400)
            else: a.emret("k", "gez")
        a.adim()
    bas.append(dict(no=k, ilk=len(veri) // EN, n=len(a.satir) // EN, sikisma_ma=850 if takili.get("akim") else 0, emir=a.emir, olan=a.olan)); veri.extend(a.satir)
(cikti / "hareket.bin").write_bytes(veri.tobytes()); (cikti / "hareket.json").write_text(json.dumps(bas, ensure_ascii=False), encoding="utf-8")
print(f"{len(bas)} deneme, {len(veri) // EN} an, {sum(len(b['emir']) for b in bas)} komut, {sum(len(b['olan']) for b in bas)} olay; olay türleri: " + ", ".join(sorted({KOD[o[1]] for b in bas for o in b['olan']})))
