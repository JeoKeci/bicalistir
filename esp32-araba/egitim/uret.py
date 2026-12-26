"""Araba komut modelinin eğitim verisi: Türkçe cümle -> komut kalıbı (Video 17, 25 Aralık 2026, Claude).

- Sözler sozler.py'de, burada birleştirilir: tek iş, ölçülü iş, peş peşe iş, dolaylı anlatım, yapamayacağı işler, yazım hataları.
- Cümleler arabadaki C koduyla sadeleştirilir (kalip.c cumle_sade: küçük harf, Türkçe karaktersiz, noktalamasız); hedefler
  kalip_onek ile denetlenir. Yani eğitimdeki biçim ile karttaki biçim aynı koddan çıkar.
- Kilitli sınav (../sinav) okunmaz.
Biçim: "<sade cümle> => <komut>". Parçalayıcı: SentencePiece BPE 512, bu veriye özel.
Çıktı: veri/{egitim.txt, gelistirme.txt, tok512.model, tok512.bin, veri.npz, ozet.json}
Kullanım: python -X utf8 uret.py [satır sayısı]"""
import ctypes as C
import json
import os
import random
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE)); sys.path.insert(0, r"../llama2.c")
import sozler as S  # noqa: E402

sys.stdout.reconfigure(encoding="utf-8")
AYIR = "--ayir" in sys.argv                          # hazır sözlerin %12'si eğitime girmez, ayrik.txt'ye yazılır (genelleme ölçüsü)
OUT = HERE / ("veri_ayrik" if AYIR else "veri"); OUT.mkdir(exist_ok=True)
D = C.CDLL(str(HERE.parent / "cip/pc_deneme/cikti/mantik.dll"))
_b = C.create_string_buffer(400)
r = random.Random(20261225)


def sade(s):
    D.cumle_sade(s.encode("utf-8"), _b, C.c_size_t(400)); return _b.value.decode()


def gecerli(p): return D.kalip_onek(p.encode()) == 2


# ---------------------------------------------------------------- sayılar
BIR = ["", "bir", "iki", "üç", "dört", "beş", "altı", "yedi", "sekiz", "dokuz"]; ON = ["", "on", "yirmi", "otuz", "kırk", "elli", "altmış", "yetmiş", "seksen", "doksan"]


def yazi(n):
    a = []
    if n >= 100: a += ([] if n < 200 else [BIR[n // 100]]) + ["yüz"]
    if n % 100 >= 10: a.append(ON[n % 100 // 10])
    if n % 10: a.append(BIR[n % 10])
    return " ".join(a)


def say(n): return str(n) if r.random() < .5 else yazi(n)


def ond(v): return f"{v:.2f}".rstrip("0").rstrip(".")


def metre():
    """(söz, hedef ölçü)"""
    z = r.random()
    if z < .42: n = r.choice([1, 1, 2, 2, 2, 3, 3, 3, 4, 4, 5, 5, 6, 7, 8, 9, 10]); return f"{say(n)} {r.choice(['metre'] * 8 + ['m', 'mt'])}", f"{n} m"
    if z < .50: return r.choice(["yarım metre", "yarım metre", "yarım metrelik", "0,5 metre"]), "50 cm"
    if z < .60: n = r.randint(1, 9); return (f"{yazi(n)} buçuk metre" if r.random() < .7 else f"{n},5 metre" if r.random() < .7 else f"{n} buçuk metre"), f"{n}.5 m"
    if z < .64: v = r.randint(11, 99) / 10; v = v if v != int(v) else v + .1; return (f"{ond(v)} metre" if r.random() < .7 else f"{yazi(int(v))} virgül {yazi(round(v * 10) % 10)} metre"), f"{ond(v)} m"
    if z < .655: v = r.choice([1.25, 1.75, 2.25, 2.75, .75, 3.25, 1.15, 2.35]); return f"{ond(v)} metre", f"{ond(v)} m"
    if z < .67: return "çeyrek metre", "25 cm"
    if z < .70: a, b = r.randint(1, 5), r.choice([10, 20, 25, 30, 40, 50, 60, 70, 75, 80, 90]); return f"{say(a)} metre {say(b)} {r.choice(['santim', 'santimetre', 'cm'])}", f"{ond(a + b / 100)} m"
    n = r.choice([5, 10, 10, 15, 20, 20, 25, 30, 30, 35, 40, 40, 45, 50, 50, 50, 60, 70, 75, 80, 90, 100, 100, 120, 150, 150, 200, 250, 300]) if r.random() < .75 else r.randint(5, 400)
    return f"{say(n)} {r.choice(['santim'] * 6 + ['santimetre'] * 2 + ['cm'] * 3)}", f"{n} cm"


def saniye(ust=60):
    n = r.choice([1, 2, 2, 3, 3, 4, 5, 5, 5, 6, 7, 8, 10, 10, 15, 20, 30]) if r.random() < .7 else r.randint(1, ust)
    return f"{say(n)} {r.choice(['saniye'] * 7 + ['sn', 'saniyeliğine', 'saniye boyunca', 'saniye boyunca', 'saniye kadar'])}", f"{n} sn"


def gez_sure():
    z = r.random()
    if z < .45: return saniye(120)
    if z < .52: return r.choice(["yarım dakika", "yarım dakika boyunca", "yarım dakikalığına"]), "30 sn"
    if z < .60: n = r.randint(1, 4); return f"{yazi(n) if r.random() < .7 else n} buçuk dakika", f"{n}.5 dk"
    if z < .63: n = r.randint(1, 4); s = r.choice([15, 30, 30, 45]); return f"{say(n)} dakika {say(s)} saniye", f"{ond(n + s / 60)} dk"
    n = r.choice([1, 1, 1, 2, 2, 2, 3, 3, 4, 5, 5, 6, 7, 8, 9, 10]); return f"{say(n)} {r.choice(['dakika'] * 7 + ['dk', 'dakikalığına', 'dakika boyunca', 'dakika boyunca', 'dakika kadar'])}", f"{n} dk"


def derece():
    z = r.random()
    if z < .30: return r.choice(["90 derece", "doksan derece", "90 derece", "çeyrek tur", "doksan derecelik", "dik açıyla"]), 90
    if z < .40: return r.choice(["180 derece", "yüz seksen derece", "yarım tur", "yarım tur"]), 180
    if z < .48: return r.choice(["360 derece", "üç yüz altmış derece", "tam tur", "bir tam tur", "tam bir tur", "bir tur"]), 360
    if z < .50: return r.choice(["iki tur", "2 tur", "iki tam tur", "yedi yüz yirmi derece", "720 derece"]), 720
    if z < .52: return r.choice(["üç çeyrek tur", "iki yüz yetmiş derece", "270 derece"]), 270
    n = r.choice([10, 15, 20, 25, 30, 30, 40, 45, 45, 45, 50, 60, 60, 70, 75, 80, 100, 110, 120, 120, 130, 135, 140, 150, 160, 200, 240, 270, 300]) if r.random() < .8 else r.randint(5, 359)
    return f"{say(n)} {r.choice(['derece'] * 9 + ['derecelik'])}", n


# ---------------------------------------------------------------- işler: (hedef adımları, ön söz, fiil)
def sec(liste, **k):
    on, f = r.choice(liste); f = f.replace("devam et", "devam_et").replace("hareket et", "hareket_et").split()
    return on.format(**k).strip(), r.choice(f).replace("_", " ")


def ileri(olcu=.62):
    if r.random() < olcu: m, h = metre() if r.random() < .8 else saniye(); on, f = sec(S.ILERI_OLCU, M=m); return [f"ileri {h}"], on, f
    z = r.random()
    if z < .68: return (["ileri"], *sec(S.ILERI))
    if z < .85: return (["ileri"], *sec(S.ILERI_DUVAR))
    if z < .89: return (["ileri", "dur"], *sec(S.ILERI_DUR))
    return (["ileri 30 cm"], *sec(S.ILERI_AZ))


def geri(olcu=.62):
    if r.random() < olcu: m, h = metre() if r.random() < .82 else saniye(); on, f = sec(S.GERI_OLCU, M=m); return [f"geri {h}"], on, f
    return (["geri"], *sec(S.GERI if r.random() < .82 else S.GERI_AZ))


def don(olcu=.45):
    y = r.choice(["sag", "sol"]); z = r.random()
    if z < olcu: a, n = derece(); return ([f"{y} {n}"], *sec(S.DON_OLCU, A=a, Y=r.choice(S.YON[y])))
    if z < .84: return ([y], *sec(S.DON, Y=r.choice(S.YON[y])))
    if z < .88: return ([f"{y} 30"], *sec(S.DON_AZ, Y=r.choice(S.YON[y])))
    if z < .95: return (["sag 180"], *sec(S.DON_180))
    return (["sag 360"], *sec(S.DON_360))


def gez(olcu=.5):
    on, f = sec(S.GEZ)
    if r.random() < olcu: m, h = gez_sure(); return [f"gez {h}"], (f"{m} {on}" if r.random() < .55 else f"{on} {m}").strip(), f
    return ["gez"], on, f


def dur(): return (["dur"], *sec(S.DUR))


def isik():
    z = r.random()
    if z < .30: return (["isik yak"], *sec(S.ISIK_YAK))
    if z < .55: return (["isik sondur"], *sec(S.ISIK_SONDUR))
    k = r.choice(list(S.RENK)); a, b = S.RENK[k]
    if r.random() < .05: a2 = S.RENK[r.choice([x for x in S.RENK if x != k])][0]; return [f"isik {k}"], r.choice([f"{a2} değil {a}", f"ışığını {a2} değil {a}", f"{a2} olmasın {a}", f"{a2} yerine {a}"]), r.choice(["yak", "yap"])
    return ([f"isik {k}"], *sec(S.ISIK_RENK, r=a, rd=b))


def hiz():
    k = r.choices(["yavas", "hizli", "normal"], [4, 4, 2])[0]; return ([f"hiz {k}"], *sec(S.HIZ_AD[k]))


E, SORU, EBIL, SENE, IP, DIKTEN, INCE, MENI, SIN, MEDEN = range(10)


def zarfla(is_):
    """Hız zarfı ekler: "yavaşça 2 metre ilerle" -> hiz yavas; ileri 2 m"""
    h, on, f = is_; k = r.choices(["yavas", "hizli", "normal"], [5, 5, 1])[0]; z = r.choice(S.HIZ_ZARF[k])
    return [f"hiz {k}"] + h, (f"{z} {on}" if r.random() < .7 or not on else f"{on} {z}"), f


def soyle(is_, kip):
    _, on, f = is_; v = S.F[f][kip]
    if kip == E and on and r.random() < .06: return f"{v} {on}"                      # devrik: "dön sağa"
    return f"{on} {v}".strip()


OLCULU = re.compile(r"\d|^(sag|sol)\b")


def ek_kip(is_):
    """gidelim, gideceksin, gidersin, gidiyorsun, gidiver, gidin; gitsen iyi olur, gitme zamanı, gitmek lazım. Olmayacaksa None."""
    h, on, f = is_; v = S.F[f]; z = r.random()
    if f == "-": return None
    if z < .62 and f in S.G:
        k = r.choices(range(6), [30, 16, 10, 12, 12, 20])[0]
        if k == 3 and not OLCULU.search(h[-1]): k = 0                                 # "hızlı gidiyorsun" şikâyettir, emir değil
        return f"{on} {S.G[f][k]}".strip()
    if z < .76: return f"{on} {v[SENE][:-1]} {r.choice(['iyi olur', 'fena olmaz', 'mi acaba', 'diyorum', 'güzel olur', 'iyi olacak', 'nasıl olur'])}".strip()
    if z < .87: return f"{on} {v[MEDEN][:-3]} {r.choice(['zamanı', 'vakti', 'zamanı geldi', 'vakti geldi', 'sırası'])}".strip()
    return f"{on} {v[MEDEN][:-3]}k {r.choice(['lazım', 'gerek', 'gerekiyor', 'istiyorum', 'zorundasın', 'lazım şimdi'])}".strip()


def tek_soyle(is_):
    """Tek iş cümlesi, türlü kiplerde."""
    h, on, f = is_; z = r.random(); v = S.F[f]
    if r.random() < .16 and (e := ek_kip(is_)): return e
    if z < .60: return soyle(is_, E)
    if z < .69: return f"{on} {v[SORU]}".strip()
    if z < .74: return f"{on} {v[EBIL]}".strip()
    if z < .80: return f"{on} {v[SENE]}".strip()
    if z < .83: return f"{on} {v[MENI]} {r.choice(['istiyorum', 'rica ediyorum', 'isterim', 'söylüyorum'])}".strip()
    if z < .85: return f"{on} {v[MENI][:-1]} {r.choice(['lazım', 'gerek', 'gerekiyor'])}".strip()
    if z < .87: return f"{on} {v[SIN]}".strip()
    if on and any(h[-1].startswith(x) for x in ("ileri ", "geri ", "sag", "sol")) and "30 cm" not in h[-1]: return on   # fiilsiz: "2 metre ileri"
    return soyle(is_, E)


URETEC = [(ileri, 36), (geri, 13), (don, 32), (isik, 11), (gez, 5), (dur, 2), (hiz, 1)]


def sirali():
    n = r.choices([2, 3, 4], [50, 33, 17])[0]; isler = []; top = 0
    while top < n:
        fn = r.choices([u for u, _ in URETEC], [w for _, w in URETEC])[0]
        if fn is dur and (not isler or top < n - 1 and r.random() < .7): continue
        if top == n - 1 and isler and isler[-1][0][-1] != "dur" and r.random() < .10: fn = dur
        i = fn()
        if fn in (ileri, geri, don, gez) and top + 2 <= n and r.random() < .09: i = zarfla(i)
        if isler and isler[-1][0] == i[0]: continue
        isler.append(i); top += len(i[0])
    hedef = [x for i in isler for x in i[0]]; m = len(isler)
    if m == 1: return tek_soyle(isler[0]), hedef
    if m == 2 and r.random() < .05:                                                   # ters sıra: "sağa dönmeden önce 2 metre ilerle"
        return f"{isler[1][1]} {S.F[isler[1][2]][MEDEN]} önce {soyle(isler[0], E)}".strip(), hedef
    if m == 2 and r.random() < .03: return f"{soyle(isler[1], E)} ama önce {soyle(isler[0], E)}", hedef
    s, once = [], r.random() < .25
    for k, i in enumerate(isler):
        son = k == m - 1; z = r.random()
        if r.random() < .08 and i[2] in S.G:                                          # "önce iki metre gideceksin sonra sağa döneceksin"
            s.append(f"{i[1]} {S.G[i[2]][r.choices([0, 1, 2, 3, 5], [25, 25, 15, 20, 15])[0]]}".strip() + ("" if son or r.random() < .35 else " " + r.choice(["sonra", "ardından", "ondan sonra", "ve"]))); continue
        if son: s.append(soyle(i, r.choices([E, SORU, EBIL, SENE], [88, 5, 3, 4])[0] if r.random() < .93 or not i[1] or i[0][-1] in ("ileri", "geri", "gez") else E)); break
        bag = r.choice(["sonra", "sonra", "sonra", "ondan sonra", "ardından", "daha sonra", "ve", "ve sonra", "oradan", "peşinden", "hemen ardından", "arkasından", "bir de", "sonrasında"])
        if z < .34: s.append(soyle(i, E))
        elif z < .64: s.append(soyle(i, E) + " " + bag)
        elif z < .78: s.append(f"{i[1]} {S.F[i[2]][IP]}".strip())
        elif z < .86: s.append(f"{i[1]} {S.F[i[2]][DIKTEN]} sonra".strip())
        elif z < .92: s.append(f"{i[1]} {S.F[i[2]][INCE]}".strip())
        elif i[1] and re.match(r"(ileri|geri|sag|sol)", i[0][-1]) and "30 cm" not in i[0][-1]: s.append(i[1] + ("" if r.random() < .6 else " " + bag))
        else: s.append(soyle(i, E))
    t = " ".join(s)
    if once: t = r.choice(["önce", "ilk önce", "ilk olarak", "önce bir", "evvela"]) + " " + t
    if m > 2 and r.random() < .15: j = len(" ".join(s[:-1])); t = " ".join(s[:-1]) + " " + r.choice(["en son", "son olarak", "en sonunda", "sonunda"]) + " " + s[-1]; t = ("önce " + t) if once else t
    return t, hedef


DOGRUDAN = {"isik yak": lambda: (["isik yak"], *sec(S.ISIK_YAK)), "isik sondur": lambda: (["isik sondur"], *sec(S.ISIK_SONDUR)), "hiz yavas": lambda: (["hiz yavas"], *sec(S.HIZ_AD["yavas"])), "hiz hizli": lambda: (["hiz hizli"], *sec(S.HIZ_AD["hizli"])),
            "dur": dur, "geri": lambda: (["geri"], *sec(S.GERI)), "ileri": lambda: (["ileri"], *sec(S.ILERI)), "gez": lambda: gez(0), "sag 180": lambda: (["sag 180"], *sec(S.DON_180)), "sag 360": lambda: (["sag 360"], *sec(S.DON_360))}
DOL = [(k, len(v) ** .5) for k, v in S.DOLAYLI.items()]


def dolayli():
    if r.random() < .30:                                                               # boşluklu kalıp: "{kim} uyuyor", "{yer} karanlık"
        h, kal, x = r.choice(S.KALIP); s = r.choice(kal).format(r.choice(x))
        if r.random() < .15 and h in DOGRUDAN: s = f"{s} {soyle(DOGRUDAN[h](), E)}"
        return s, [h]
    k = r.choices([a for a, _ in DOL], [w for _, w in DOL])[0]; s = r.choice(S.DOLAYLI[k]); z = r.random()
    if z < .12: s = f"{s} {r.choice(S.DOLAYLI[k])}"
    elif z < .30 and k in DOGRUDAN: i = DOGRUDAN[k](); s = f"{s} {soyle(i, E)}" if r.random() < .75 else f"{soyle(i, E)} {s}"
    elif z < .38 and k in ("isik yak", "hiz yavas", "hiz hizli", "isik sondur"):      # neden + başka iş: "burası karanlık, ışığını yakıp ilerle"
        i, j = DOGRUDAN[k](), r.choice([ileri, gez, geri, don])()
        return f"{s} {i[1]} {S.F[i[2]][IP]} {soyle(j, E)}", i[0] + j[0]
    return s, [k]


def yapamam():
    z = r.random()
    if z < .30: s = r.choice(S.ODA_KALIP).format(*r.choice(list(S.ODA.values())))
    elif z < .44: s = r.choice(S.KIM_KALIP).format(*r.choice(list(S.KIM.values())))
    elif z < .58: s = r.choice(S.ESYA_KALIP).format(*r.choice(list(S.ESYA.values())))
    elif z < .68: s = r.choice(S.CIHAZ_KALIP).format(r.choice(S.CIHAZ))
    else: s = r.choice(S.YAPAMAM)
    if r.random() < .10: i = r.choice([ileri, don, geri])(); s = f"{soyle(i, E)} sonra {s}" if r.random() < .6 else f"{s} sonra {soyle(i, E)}"
    return s, ["yapamam"]


def ters():
    """Olumsuzluk ve düzeltme: "sağa değil sola dön", "sola dönme sağa dön", "gitme dur" """
    z = r.random(); a, b = r.sample(["sag", "sol"], 2); ya, yb = r.choice(S.YON[a]), r.choice(S.YON[b])
    if z < .30: return f"{yb} değil {ya} dön", [a]
    if z < .50: return f"{yb} dönme {ya} dön", [a]
    if z < .60: return "ileri değil geri git", ["geri"]
    if z < .68: return "geri değil ileri git", ["ileri"]
    if z < .76: return r.choice(["gitme dur", "ilerleme dur", "dönme dur", "gitme bekle", "gezme dur", "gezme artık dur"]), ["dur"]
    if z < .84: return r.choice(["hızlanma yavaşla", "hızlı gitme yavaş git", "hızlı değil yavaş git", "koşma yavaş git"]), ["hiz yavas"]
    if z < .92: return r.choice(["yavaşlama hızlan", "yavaş gitme hızlı git", "yavaş değil hızlı git", "yavaş yavaş gitme hızlan"]), ["hiz hizli"]
    return r.choice(["durma ilerle", "durma git", "bekleme git", "sakın durma ilerle", "durma yürü"]), ["ileri"]


def kere():
    """Tekrar: "iki kere sağa dön" """
    z = r.random(); y = r.choice(["sag", "sol"]); n = r.choice([2, 2, 2, 3])
    k = r.choice({2: ["iki kere", "iki kez", "2 kere", "2 kez", "iki defa", "art arda iki kere"], 3: ["üç kere", "üç kez", "3 kere", "3 kez", "üç defa"]}[n])
    if z < .7: return r.choice([f"{k} {r.choice(S.YON[y])} dön", f"{r.choice(S.YON[y])} {k} dön"]), [y] * n
    return r.choice([f"ışığını iki kere yakıp söndür", "ışığı iki kez yak söndür", "iki kere yanıp sön", "farlarını iki kere yakıp söndür", "2 kere yanıp sön"]), ["isik yak", "isik sondur"] * 2


def tek():
    z = r.random()
    if z < .025: return ters()
    if z < .037: return kere()
    i = r.choices([ileri, geri, don, gez, dur, isik, hiz], [18, 12, 18, 12, 9, 19, 12])[0]()
    if i[0][0].split()[0] in ("ileri", "geri", "sag", "sol", "gez") and r.random() < .13: i = zarfla(i)
    return tek_soyle(i), i[0]


# ---------------------------------------------------------------- yüzey: süs sözleri, konuşma dili, yazım hatası
KOMSU = dict(zip("qwertyuiopasdfghjklzxcvbnm", "wqreyuyoiosapfdhgjkxzxvcnbmn"))


def boz(s):
    s = list(s)
    for _ in range(1 if r.random() < .75 else 2):
        h = [i for i, c in enumerate(s) if c.isalpha()]
        if len(h) < 4: break
        i = r.choice(h); z = r.random()
        if z < .34: del s[i]
        elif z < .54 and i + 1 < len(s) and s[i + 1].isalpha(): s[i], s[i + 1] = s[i + 1], s[i]
        elif z < .74: s.insert(i, s[i])
        else: s[i] = KOMSU.get(s[i], s[i])
    return "".join(s)


def susle(s):
    s = " ".join(s.split())
    if r.random() < .06: s = f"{r.choice(S.BAGLAM)} {s}"
    if r.random() < .26: s = f"{r.choice(S.ONCE)} {s}"
    if r.random() < .17: s = f"{s} {r.choice(S.SONRA_SOZ)}"
    s = sade(s)
    if r.random() < .15: s = re.sub(r"\bbir\b", "bi", s)
    if r.random() < .03 and " " in s: i = r.choice([m.start() for m in re.finditer(" ", s)]); s = s[:i] + s[i + 1:]     # bitişik yazılmış iki söz
    if r.random() < .13: s = boz(s)
    return re.sub(r" +", " ", s).strip()


TUR = [(tek, 34), (sirali, 34), (dolayli, 17), (yapamam, 15)]


def main():
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 900_000
    if AYIR:
        rr = random.Random(7); A = []
        for k, L in S.DOLAYLI.items():
            c = set(rr.sample(L, max(2, round(len(L) * .12)))); A += [("dolayli", x, k) for x in L if x in c]; S.DOLAYLI[k] = [x for x in L if x not in c]
        c = set(rr.sample(S.YAPAMAM, round(len(S.YAPAMAM) * .12))); A += [("yapamam", x, "yapamam") for x in S.YAPAMAM if x in c]; S.YAPAMAM[:] = [x for x in S.YAPAMAM if x not in c]
        (OUT / "ayrik.txt").write_text("".join(f"{t}|{sade(s)}|{h}\n" for t, s, h in A), encoding="utf-8"); print("ayrılan hazır söz", len(A))
    oy = defaultdict(Counter); red = 0; turu = {}
    while n:
        n -= 1; fn = r.choices([a for a, _ in TUR], [w for _, w in TUR])[0]; s, h = fn(); h = "; ".join(h)
        if not gecerli(h): red += 1; continue
        s = susle(s)
        if 2 <= len(s) <= 180: oy[s][h] += 1; turu.setdefault(s, [a for a, _ in TUR].index(fn))
    cift = {s: c.most_common(1)[0][0] for s, c in oy.items() if len(c) == 1 or c.most_common(2)[0][1] >= 3 * c.most_common(2)[1][1]}
    print(f"tekil cümle {len(oy):,}, çelişkili atılan {len(oy) - len(cift):,}, geçersiz hedef {red:,}")
    # elle yazılmış geliştirme cümleleri: tek sözlük kısa emirler dışında birebir ve çok yakın olanlar eğitimden çıkar
    elle = [q.split("|") for q in (HERE / "elle_gelistirme.txt").read_text(encoding="utf-8").splitlines() if q and not q.startswith("#")]
    for t, s, h in elle: assert gecerli(h), (s, h)
    cikan = 0
    for t, s, h in elle:
        if t != "tek": cikan += cift.pop(sade(s), None) is not None
    L = list(cift.items()); r.shuffle(L); gel, egt = L[:3000], L[3000:]
    (OUT / "egitim.txt").write_text("".join(f"{s} => {h}\n" for s, h in egt), encoding="utf-8")
    (OUT / "gelistirme.txt").write_text("".join(f"{s} => {h}\n" for s, h in gel), encoding="utf-8")
    import sentencepiece as spm
    from tokenizer import Tokenizer
    on = str(OUT / "tok512"); (OUT / "tok_metin.txt").write_text("".join(f"{s} => {h}\n" for s, h in egt[:250_000]), encoding="utf-8")
    spm.SentencePieceTrainer.train(input=str(OUT / "tok_metin.txt"), model_prefix=on, model_type="bpe", vocab_size=512, self_test_sample_size=0, input_format="text", character_coverage=1.0,
                                   num_threads=os.cpu_count(), split_digits=True, allow_whitespace_only_pieces=True, byte_fallback=False, normalization_rule_name="identity", minloglevel=2)
    tok = Tokenizer(on + ".model"); tok.export()
    LMAX = 96; ad = {}
    for isim, K in (("egt", egt), ("gel", gel)):
        x = np.zeros((len(K), LMAX), np.uint16); bas = np.zeros(len(K), np.uint8); son = np.zeros(len(K), np.uint8); tr = np.zeros(len(K), np.uint8); tut = 0
        for s, h in K:
            a = tok.encode(f"{s} =>", bos=True, eos=False); b = tok.encode(f"{s} => {h}", bos=True, eos=False)
            if b[:len(a)] != a or len(b) + 1 > LMAX: continue
            x[tut, :len(b)] = b; x[tut, len(b)] = 1; bas[tut] = len(a); son[tut] = len(b) + 1; tr[tut] = turu[s]; tut += 1     # sonda BOS: "bitti"
        ad.update({isim: x[:tut], isim + "_bas": bas[:tut], isim + "_son": son[:tut], isim + "_tur": tr[:tut]}); print(isim, f"{tut:,} örnek (atılan {len(K) - tut}), ortalama {son[:tut].mean():.1f} parça, en uzun {son[:tut].max()}")
    np.savez(OUT / "veri.npz", **ad)
    dag = Counter(h.split(";")[0].split()[0] if ";" not in h else f"{h.count(';') + 1} adım" for _, h in egt)
    (OUT / "ozet.json").write_text(json.dumps({"egitim": len(egt), "gelistirme": len(gel), "elleden_cikan": cikan, "dagilim": dag, "ornek": [f"{s} => {h}" for s, h in r.sample(egt, 60)]}, ensure_ascii=False, indent=1), encoding="utf-8")
    print("dağılım", dict(dag)); print("elle kümeden eğitimde bulunup çıkarılan", cikan)
    for s, h in r.sample(egt, 45): print("  ", s, "=>", h)


if __name__ == "__main__": main()
