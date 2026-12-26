"""Karar kodunun bilgisayar denemeleri (25 Aralık 2026, Claude). Önce derle.bat.
Kullanım: python -X utf8 dene.py [bölüm…]   kısa denemeler: kalip donus mesafe refleks ariza sarsinti giderken harita (ad verilmezse hepsi)
          python -X utf8 dene.py gez [oda] [işçi] [yeni|eski|anahtarsiz|sarsinti|sayacsiz|bugun]   rastgele odalarda üç dakikalık gezintiler"""
import ctypes as C
import math
import random
import sys
from multiprocessing import Pool

from sahte_araba import Araba, D, Oda, coz, resim, yaz

sys.stdout.reconfigure(encoding="utf-8")
HATA = []


def bak(ad, tamam, ek=""):
    print(("  ok   " if tamam else "  HATA ") + ad + (f"  ({ek})" if ek else ""))
    if not tamam: HATA.append(ad)


def bos(en=900, boy=900): return Oda(en, boy)


def kalip():
    print("kalıp")
    for a, b in (("ileri", None), ("ileri 500 cm", "ileri 5 m"), ("ileri 50 cm", None), ("ileri 1.5 m", None), ("ileri 0.5 m", "ileri 50 cm"), ("ileri 175 cm", "ileri 1.75 m"), ("ileri 1.05 m", None), ("geri 3 sn", None),
                 ("sag 90; ileri 2 m; dur", None), ("hiz yavas; gez 60 sn", "hiz yavas; gez 1 dk"), ("gez 1.5 dk", None), ("gez 45 sn", None),
                 ("isik kirmizi", None), ("yapamam", None), ("  sol   45 ;ileri 10 cm; ", "sol 45; ileri 10 cm")):
        r, p = coz(a); bak(f"{a!r}", r == 0 and yaz(p) == (b or a), yaz(p))
    for a, r0 in (("", -1), (" ; ", -1), ("uc", -2), ("ileri 5 metre", -3), ("ileri 5000 cm", -5), ("ileri 2 cm", -5), ("sag 90 derece", -3), ("gez 60 cm", -3),
                  ("dur; dur; dur; dur; dur", -4), ("sag 9999", -5), ("hiz cok", -3), ("ileri -5 cm", -3), ("ileri 99999 cm", -3), ("ileri 11 m", -5), ("ileri 1. m", -3), ("gez 3 m", -3), ("ileri 1.555 m", -3)):
        bak(f"{a!r} reddedilir", coz(a)[0] == r0, str(coz(a)[0]))
    print("önek denetimi (dil modeli yazarken)"); o = lambda s: D.kalip_onek(s.encode())
    for a, r0 in (("", 1), ("i", 1), ("ile", 1), ("ileri", 2), ("ileri ", 1), ("ileri 5", 1), ("ileri 5 m", 2), ("ileri 5 c", 1), ("ileri 5 cm", 2), ("ileri 0", 1), ("ileri 0.5 m", 2), ("ileri 05", 0), ("ileri 1.5 cm", 0), ("ileri 1.50 m", 0), ("ileri 5 m;", 1),
                  ("ileri 5 m; ", 1), ("ileri 5 m;s", 0), ("ileri 5 m; sag 90", 2), ("ileri 5 x", 0), ("sag 90; dur; gez; isik ye", 1), ("dur; dur; dur; dur", 2), ("dur; dur; dur; dur;", 0), ("yapamam", 2), ("yapamam; dur", 0), ("dur; yap", 0), ("gez 1.5 dk", 2),
                  ("gez 5 m", 0), ("hiz ", 1), ("isik m", 1), ("ileri 1000", 0), ("sag 720", 2), ("x", 0), (" ileri", 0)):
        bak(repr(a), o(a) == r0, str(o(a)))
    print("cümle sadeleştirme")
    for a, b in (("Sağa DÖN, 2 metre İLERİ git!", "saga don 2 metre ileri git"), ("1,5 metre ilerle.", "1.5 metre ilerle"), ("90° sola", "90 derece sola"), ("5m git", "5 m git"), ("Işığı ÇOK yak…", "isigi cok yak"), ("Tekir'im  dur", "tekirim dur"), ("30sn gez, sonra 10.", "30 sn gez sonra 10"), ("  ", ""), ("yürü-dur", "yuru dur")):
        q = C.create_string_buffer(200); D.cumle_sade(a.encode(), q, C.c_size_t(200)); bak(repr(a), q.value.decode() == b, q.value.decode())


def donus(n=40):
    print("dönüş (açı sensörüyle, rastgele arabalar)")
    for der in (30, 90, 180, 360):
        for yon in ("sag", "sol"):
            e, sure, durum = [], [], []
            for k in range(n):
                a = Araba(bos(), 450, 450, 0, tohum=k); durum.append(a.yap(f"{yon} {der}")); e.append(a.gercek_aci - (der if yon == "sol" else -der)); sure.append(a.t)
            en = max(map(abs, e)); bak(f"{yon} {der}", en < 4 + der * .02 and not any(durum), f"en büyük hata {en:.1f}°, ortalama {sum(e) / n:+.1f}°, {sum(sure) / n:.1f} sn")


def mesafe(n=30):
    print("mesafe (teker sayacıyla)")
    for komut, cm in (("ileri 10 cm", 10), ("ileri 50 cm", 50), ("ileri 500 cm", 500), ("geri 30 cm", -30), ("hiz hizli; ileri 300 cm", 300), ("hiz yavas; ileri 100 cm", 100)):
        e, yan, dur = [], [], []
        for k in range(n):
            a = Araba(bos(), 100, 450, 0, tohum=100 + k); dur.append(a.yap(komut)); e.append(a.x - 100 - cm); yan.append(a.y - 450)
        en, ey = max(map(abs, e)), max(map(abs, yan)); bak(komut, en < 4 + abs(cm) * .03 and ey < 3 + abs(cm) * .04 and not any(dur), f"en büyük hata {en:.1f} cm, yana en çok {ey:.1f} cm")
    print("kare çizme")
    e = []
    for k in range(n):
        a = Araba(bos(), 450, 450, 0, tohum=200 + k)
        for _ in range(4): a.yap("ileri 100 cm; sol 90")
        e.append(math.hypot(a.x - 450, a.y - 450))
    bak("4 x (1 m ileri, sola 90)", max(e) < 25, f"başladığı yere en çok {max(e):.0f} cm, ortalama {sum(e) / n:.0f} cm")


def refleks(n=40):
    print("refleks")
    for hiz in ("yavas", "normal", "hizli"):
        k_, d_ = [], 0
        for k in range(n):
            a = Araba(bos(400, 400), 80, 200, random.Random(k).uniform(-25, 25), tohum=300 + k); a.yap(f"hiz {hiz}; ileri"); d_ += a.carpma
            k_.append(min(a.oda.isin(a.x + a.on * math.cos(a.a), a.y + a.on * math.sin(a.a), a.a + math.radians(q)) for q in (-20, 0, 20)))
        bak(f"duvara {hiz}", d_ == 0 and min(k_) > 3, f"duvara kalan en az {min(k_):.0f}, ortalama {sum(k_) / n:.0f} cm, çarpma {d_}")
    for y, ad in ((200, "ortada ince ayak"), (207, "solda ince ayak"), (212, "gövdenin kenarında ince ayak")):
        c = kac = 0
        for k in range(n):
            a = Araba(Oda(400, 400, ayaklar=[(200, y, 1.8)]), 80, 200, 0, tohum=400 + k); a.yap("ileri", 15); c += a.degiyor; kac += a.carpma > 0
        print(f"  bilgi  {ad}: {n} denemede {kac} kez değdi, sonunda dayalı kalan {c}")


def ariza():
    print("arıza ve eksik sensör")
    a = Araba(bos(), 450, 450, 0, takili=dict(sol=0, sag=0)); bak("göz yokken ileri gitmez", a.yap("ileri 50 cm") == "mesafe sensörü yok")
    bak("göz yokken döner", a.yap("sol 90") is None and abs(a.gercek_aci - 90) < 6, f"{a.gercek_aci:.0f}°")
    a = Araba(bos(), 450, 450, 0, pil=1.2); bak("AA kapalıyken başlamaz", a.yap("gez 10 sn") == "AA anahtarı kapalı"); bak("AA kapalıyken ışık çalışır", a.yap("isik mavi") is None and any(o[1] == "isik" for o in a.olaylar))
    a = Araba(bos(), 450, 450, 0, pil=4.0); bak("zayıf pilde başlamaz", a.yap("ileri 20 cm") == "AA piller zayıf")
    a = Araba(bos(), 200, 450, 0, tohum=5); a.baslat("ileri 500 cm")
    for _ in range(150): a.adim()
    a.sustu.add("sag"); x = a.x
    for _ in range(100): a.adim()
    bak("yolda göz susarsa durur", not a.suruyor() and a.x - x < 12 and "sustu" in a.olaylar[-1][2], f"{a.x - x:.1f} cm sonra, {a.olaylar[-1][2]!r}")
    k_, u_, g_ = [], 0, 0
    for t_ in range(20):
        a = Araba(bos(), 450, 450, 0, tohum=820 + t_, takili=dict(anahtar=0, yol=0)); a.baslat("gez 60 sn"); [a.adim() for _ in range(250 + 13 * t_)]; a.sustu |= {"sol", "sag"}; a.adim(); x, y = a.x, a.y; [a.adim() for _ in range(150)]; k_.append(math.hypot(a.x - x, a.y - y))
        a.sustu.clear(); [a.adim() for _ in range(300)]; u_ += a.suruyor() and any("geri geldi" in o[2] for o in a.olaylar); g_ += math.hypot(a.x - x, a.y - y) > 20
    bak("gezerken iki göz susarsa durup bekler, gelince sürer", max(k_) < 15 and u_ == 20 and g_ >= 18, f"susunca en çok {max(k_):.1f} cm, {u_}/20 sürdü")
    a = Araba(bos(), 450, 450, 0, tohum=841); a.baslat("gez 60 sn"); [a.adim() for _ in range(300)]; a.sustu.add("sag"); t0 = a.t; [a.adim() for _ in range(700)]; bak("göz geri gelmezse 5 saniyede bırakır", not a.suruyor() and "sağ göz sustu" in a.olaylar[-1][2] and a.olaylar[-1][0] - t0 < 6, a.olaylar[-1][2])
    s_, t_ = 0, []
    for k in range(20):
        a = Araba(bos(), 300, 450, 0, tohum=860 + k, takili=dict(anahtar=0, yol=0)); a.baslat("gez 60 sn"); [a.adim() for _ in range(120)]; a.dayali = True; a.aci_top += (12 if k % 2 else -12); b_ = a.t; [a.adim() for _ in range(500)]
        o = [q for q in a.olaylar if q[1] == "sikisti"]; s_ += bool(o); t_ += [o[0][0] - b_] if o else []
    bak("bir yanı dayalı kalıp dönemeyince sıkıştığını anlar", s_ == 20 and max(t_) < 2.6, f"{s_}/20, en geç {max(t_ or [99]):.1f} sn")
    a = Araba(bos(), 200, 450, 0, anahtar_kopuk="on_sol"); a.yap("ileri 50 cm"); bak("ön anahtar kopuksa ileri gitmez", a.x < 203 and a.olaylar[-1][1] == "carpti", a.olaylar[-1][2])
    a = Araba(bos(), 450, 450, 0, anahtar_kopuk="on_sol"); a.yap("gez 60 sn", 30); bak("gezerken kopuk anahtarı söyler", "kopuk" in a.olaylar[-1][2], a.olaylar[-1][2])
    a = Araba(bos(), 450, 450, 0, takili=dict(aci=0, yol=0, anahtar=0, sol=0)); r = a.yap("sag 90; ileri 50 cm"); bak("yalnız sağ gözle (bugünkü araba) çalışır", r is None, a.olaylar[-2][2])
    T = dict(anahtar=0, sarsinti=0, yol=0); S = [Araba(Oda(900, 900, kutular=[(545, 450, 10, 200, 0)], alcaklar=[(500, 450, 15, 120, 0)]), 300, 450, 0, tohum=700 + k, takili=T, menzil=100) for k in range(40)]; [a.yap("ileri 400 cm") for a in S]
    s_ = sum(any(o[1] == "sikisti" for o in a.olaylar) for a in S); bak("sayaçsız ve sarsıntısız araba da ilerlemediğini anlar", s_ == 40, f"{s_}/40, dayalı kaldığı süre en çok {max(a.degme_suresi for a in S):.1f} sn")
    S = [Araba(bos(), 200, 450, 0, tohum=750 + k, takili=T) for k in range(40)]; [a.yap("ileri 300 cm") for a in S]; bak("sayaçsız araba boş odada sıkıştım demez", not any(o[1] == "sikisti" for a in S for o in a.olaylar))
    a = Araba(bos(), 450, 450, 0); a.baslat("gez"); [a.adim() for _ in range(300)]; a.d.devrik = 1; a.adim(); a.adim(); bak("devrilince durur", not a.suruyor(), a.olaylar[-1][2])
    a = Araba(bos(), 450, 450, 0); a.yap("sol 30; hiz hizli; ileri 100 cm; isik yesil"); bak("dört adım sırayla", [o[1] for o in a.olaylar] == ["basladi", "adim", "sonuc", "adim", "adim", "sonuc", "adim", "isik", "bitti"], " | ".join(o[2] for o in a.olaylar if o[1] == "sonuc"))
    a = Araba(bos(300, 300), 150, 150, 0); a.baslat("ileri 500 cm; sol 90"); [a.adim() for _ in range(1500)]; bak("önü kapanınca sıradaki adıma geçer", a.olaylar[-1][1] == "bitti", " | ".join(o[2] for o in a.olaylar if o[1] in ("engel", "sonuc")))
    a = Araba(bos(), 450, 450, 0); a.baslat("ileri 500 cm"); [a.adim() for _ in range(100)]; a.baslat("dur"); [a.adim() for _ in range(60)]; x = a.x; [a.adim() for _ in range(100)]; bak("'dur' sürmekte olanı keser", not a.suruyor() and abs(a.x - x) < .5)


def sarsinti(n=40):
    print("anahtarsız araba: çarpmayı açı sensörünün sarsıntısından anlar")
    T = dict(anahtar=0, sarsinti=1); alcak = lambda y=450, b=120: Oda(900, 900, alcaklar=[(500, y, 40, b, 0)])
    son = lambda a, kod: next((o[2] for o in a.olaylar[::-1] if o[1] == kod), "")
    dur_, ad_, kac = 0, set(), []
    for k in range(n):
        a = Araba(alcak(), 300, 450, 0, tohum=500 + k, takili=T); a.yap("ileri 400 cm"); m = son(a, "carpti"); dur_ += "çarptım" in m; ad_.add(m); kac.append(a.degme_suresi)
    bak("gözlerin görmediği alçak koltuğa değince durur", dur_ == n, f"{dur_}/{n}, dayalı kaldığı süre en çok {max(kac):.2f} sn, {sorted(ad_)}")
    for y, ad in ((548, "sol ön"), (352, "sağ ön")):
        s_ = [Araba(alcak(y, 95), 300, 450, 0, tohum=540 + k, takili=T) for k in range(n)]; [a.yap("ileri 400 cm") for a in s_]; d_ = sum(ad in son(a, "carpti") for a in s_)
        bak(f"köşesi değince yanı bilir: {ad}", d_ >= n * .9, f"{d_}/{n}")
    s_ = [Araba(alcak(), 700, 450, 0, tohum=580 + k, takili=T) for k in range(n)]; [a.yap("geri 300 cm") for a in s_]; bak("geri giderken değince arka der ve durur", all("arka" in son(a, "carpti") for a in s_), son(s_[0], "carpti"))
    a = Araba(bos(), 200, 450, 0, tohum=6, takili=T); a.baslat("ileri 100 cm")
    for i in range(30): a.adim(); a.darbe = 99
    bak("kalkıştaki sarsıntı çarpma sayılmaz", a.suruyor() and not son(a, "carpti")); a.darbe = 0; [a.adim() for _ in range(600)]; bak("sonra yolunu bitirir", a.olaylar[-1][1] == "bitti", son(a, "sonuc"))
    a = Araba(bos(), 450, 450, 0, tohum=9, takili=T); a.baslat("sol 180"); [a.adim() for _ in range(45)]; a.darbe = 99; [a.adim() for _ in range(500)]
    bak("dönerken değince geri çekilip dönüşü bitirir", "dönerken değdi: yan" in son(a, "carpti") and abs(a.gercek_aci - 180) < 8, f"{son(a, 'carpti')!r}, {a.gercek_aci:.0f}°")
    a = Araba(bos(), 450, 450, 0, tohum=10, takili=dict(anahtar=0, sarsinti=0)); a.yap("ileri 50 cm"); bak("ayar kapalıyken eskisi gibi gider", a.olaylar[-1][1] == "bitti", son(a, "sonuc"))


def giderken():
    print("giderken söylenen sözler")
    hizi = lambda a: (a.vs + a.vg) / 2; kos = lambda a, n: [a.adim() for _ in range(n)]
    a = Araba(bos(), 200, 450, 0, tohum=7); a.baslat("hiz yavas; gez"); kos(a, 250); v1 = hizi(a); a.baslat("hiz hizli"); kos(a, 100); v2 = hizi(a)
    bak("gezerken 'hızlan' hızlandırır, durdurmaz", a.suruyor() and v2 > v1 * 1.4, f"{v1:.0f} -> {v2:.0f} cm/sn")
    a.baslat("isik mavi"); kos(a, 3); bak("gezerken ışık yakmak durdurmaz", a.suruyor() and hizi(a) > v1 and a.olaylar[-1][1] == "isik")
    a.baslat("yapamam"); kos(a, 3); bak("gezerken 'yapamam' durdurmaz", a.suruyor() and hizi(a) > v1)
    def sure(a, komut): t = a.t; a.yap(komut, sonra=0); return a.t - t
    a = Araba(bos(), 100, 450, 0, tohum=8); a.yap("hiz yavas"); y = sure(a, "ileri 100 cm"); a.yap("hiz normal"); n1 = sure(a, "ileri 100 cm"); h = sure(a, "hiz hizli; ileri 100 cm"); n2 = sure(a, "ileri 100 cm")
    bak("tek başına söylenen hız kalır", y > n1 * 1.25, f"1 m: yavaş {y:.1f} sn, normal {n1:.1f} sn"); bak("işin içinde söylenen hız yalnız o işe yarar", h < n1 * .95 and abs(n2 - n1) < .25, f"hızlı {h:.1f} sn, sonraki {n2:.1f} sn")


class Ozet(C.Structure): _fields_ = [(k, C.c_int32) for k in ("mod", "adim", "n", "carpma", "engel", "sikisma", "esik", "hiz")] + [("kalan", C.c_float), ("x", C.c_float), ("y", C.c_float), ("durum", C.c_char * 48), ("neden", C.c_char * 96), ("prog", C.c_char * 96)]


def harita(n=40):
    """Arabanın kendi hesapladığı yer ile gerçek yeri: teker sayacı yok, hız ayarı (cm_sn) doğru ölçülmüş."""
    print("harita (arabanın kendi yeri)")
    def sapma(a, x0, y0, t0):
        o = Ozet(); D.hareket_ozet(a.h, C.byref(a.d), C.byref(o)); c, s_ = math.cos(t0), math.sin(t0); p, q = a.x - x0, a.y - y0
        return math.hypot(p * c + q * s_ - o.x, q * c - p * s_ - o.y), o
    ara = lambda oda, x, y, t, k: Araba(oda, x, y, t, tohum=900 + k, takili=dict(anahtar=0, sarsinti=1, yol=0), kaz=.9, olu=27, ayar=dict(cm_sn=27.9))
    e = []
    for k in range(n): a = ara(bos(), 450, 450, 37, k); a.yap("ileri 100 cm"); e.append(sapma(a, 450, 450, math.radians(37))[0])
    bak("bir metre ileri: kendi hesabı gerçeği tutar", max(e) < 12, f"en büyük fark {max(e):.1f} cm")
    e, g = [], []
    for k in range(n): a = ara(bos(), 450, 450, 37, k); a.yap("ileri 100 cm; sag 180; ileri 100 cm"); f, o = sapma(a, 450, 450, math.radians(37)); e.append(f); g.append(math.hypot(o.x, o.y))
    bak("gidip dönünce harita başlangıca döner", max(g) < 15 and max(e) < 25, f"haritada başlangıca en çok {max(g):.1f} cm, gerçekle fark en çok {max(e):.1f} cm")
    for sure in (30, 90, 180):
        e = []
        for k in range(16): o, x, y, t = rastgele_oda(k); a = ara(o, x, y, t, k); a.yap(f"gez {sure} sn", sure + 5); e.append(sapma(a, x, y, math.radians(t))[0])
        e.sort(); print(f"  bilgi  {sure} sn gezinti sonunda kendi hesabı ile gerçek yeri arasında ortanca {e[8]:.0f} cm, en çok {e[-1]:.0f} cm")


def rastgele_oda(tohum):
    r = random.Random(tohum); en, boy = r.uniform(280, 600), r.uniform(280, 500); kut, aya, alc = [], [], []
    for _ in range(r.randint(3, 6)):                          # koltuk, dolap: duvar dibinde ya da ortada
        a, b = r.uniform(20, 90), r.uniform(15, 45); kut.append((r.choice([a, en - a, r.uniform(a, en - a)]), r.choice([b, boy - b, r.uniform(b, boy - b)]), a, b, r.choice([0, 0, 0, 90, r.uniform(-20, 20)])))
    for _ in range(r.randint(1, 3)):                          # masa ya da sandalye: dört ince ayak
        x, y, a, b, t = r.uniform(60, en - 60), r.uniform(60, boy - 60), r.uniform(18, 60), r.uniform(18, 40), r.uniform(0, 90)
        aya += [(px, py, r.uniform(1.2, 2.5)) for px, py in Oda.kose((x, y, a, b, t))]
    if r.random() < .5: a, b = r.uniform(40, 80), r.uniform(15, 25); alc.append((r.uniform(a, en - a), boy - b, a, b, 0))
    o = Oda(en, boy, kut, aya, alc)
    for _ in range(3000):
        x, y, t = r.uniform(25, en - 25), r.uniform(25, boy - 25), r.uniform(0, 360)
        if not o.degen(x, y, math.radians(t), 25, 25, -25, 25): return o, x, y, t
    return rastgele_oda(tohum + 100000)


def gezinti(is_):
    tohum, sure, takili, kisa = is_
    o, x, y, t = rastgele_oda(tohum); a = Araba(o, x, y, t, tohum=tohum, takili=takili); a.patinaj = random.Random(tohum + 1).choice([0, 0, .5])
    neden = a.baslat(f"gez {sure} sn"); son, son_t, takilma, hucre = (a.x, a.y), 0, 0, set()
    while a.suruyor() and a.t < sure + 5:
        a.adim(); hucre.add((int(a.x // 25), int(a.y // 25)))
        if math.hypot(a.x - son[0], a.y - son[1]) > 12: son, son_t = (a.x, a.y), a.t
        takilma = max(takilma, a.t - son_t)
    son_olay = [q for q in a.olaylar if q[1] in ("durdu", "bitti")][-1:] or [("", neden or "?", "")]
    sayi = lambda k: sum(q[1] == k for q in a.olaylar)
    resim(a, f"cikti/gez_{kisa}_{tohum}.png")
    return dict(tohum=tohum, bitti=son_olay[0][1] == "bitti", son=son_olay[0][2], sure=a.t, degme=a.carpma, degme_sn=a.degme_suresi, anahtar=sayi("carpti"), engel=sayi("engel"), sikisti=sayi("sikisti"), takilma=takilma, yol=a.gercek_yol / 100, hucre=len(hucre))


KIP = dict(yeni=("çarpma anahtarlarıyla", {}), eski=("24 Aralık'taki araba (yalnız sağ göz)", dict(sol=0, anahtar=0, aci=0, yol=0)),
           anahtarsiz=("anahtarsız, sarsıntı da kapalı", dict(anahtar=0)), sarsinti=("anahtarsız, sarsıntıyla", dict(anahtar=0, sarsinti=1)),
           sayacsiz=("anahtarsız ve teker sayaçsız, sarsıntıyla", dict(anahtar=0, sarsinti=1, yol=0)), bugun=("anahtarsız ve teker sayaçsız, sarsıntı da kapalı", dict(anahtar=0, sarsinti=0, yol=0)))


def gez(n, isci):
    for kisa in [k for k in KIP if k in sys.argv] or KIP:
        ad, takili = KIP[kisa]
        with Pool(isci) as p: S = p.map(gezinti, [(k, 180, takili, kisa) for k in range(n)], chunksize=2)
        b = [q for q in S if q["bitti"]]; o = lambda k: sum(q[k] for q in S) / len(S)
        print(f"{ad}: {n} odada üç dakika. Sonuna kadar gezen {len(b)}/{n}; gövde değmesi ortalama {o('degme'):.1f} ({o('degme_sn'):.1f} sn), anahtar {o('anahtar'):.1f}, engel {o('engel'):.0f}, sıkışma {o('sikisti'):.1f}, en uzun yerinde kalma ortalama {o('takilma'):.1f} sn, yol {o('yol'):.0f} m")
        for q in sorted(S, key=lambda q: (q["bitti"], -q["takilma"]))[:8]: print("   ", q["tohum"], "bitti" if q["bitti"] else f"DURDU {q['sure']:.0f}. sn: {q['son']}", f"| yerinde {q['takilma']:.0f} sn, değme {q['degme']}, sıkışma {q['sikisti']}, yol {q['yol']:.0f} m")


if __name__ == "__main__":
    if sys.argv[1:2] == ["gez"]: gez(int(sys.argv[2]) if len(sys.argv) > 2 else 40, int(sys.argv[3]) if len(sys.argv) > 3 else 5)
    else:
        B = dict(kalip=kalip, donus=donus, mesafe=mesafe, refleks=refleks, ariza=ariza, sarsinti=sarsinti, giderken=giderken, harita=harita)
        for f in [B[k] for k in sys.argv[1:] if k in B] or B.values(): f()
        print("\nHATALI:", HATA) if HATA else print("\nhepsi geçti")
        sys.exit(bool(HATA))
