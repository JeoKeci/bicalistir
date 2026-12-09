"""evkomut_tr: Türkçe ev komutu → JSON eğitim verisi üreteci (Video 7, Bölüm 0, Deney 1). 8 Aralık 2026, sürüm 2.
Şema test_seti/T2_komutlar.json ile aynı: oda, cihaz, islem, deger (deger yalnız islem=renk'te).

Sızıntı kuralı (test_seti/README.md, Kurallar 2): T2'nin 20 cümlesi eğitime girmez.
- Karşılaştırma büyük/küçük harf ve noktalamadan bağımsızdır (normalleştirilmiş metin).
- Normalleştirilmiş düzenleme uzaklığı 3 ya da daha az olan her cümle de elenir ("aç" → "açın" gibi önemsiz farklar).
- Her T2 cümlesine en yakın eğitim cümlesi ve uzaklığı sizinti_raporu.json'a yazılır.
- Aynı eleme "zor geliştirme" kümesine de uygulanır (veri_evkomut/zor_gelistirme.jsonl, 40 elle yazılmış cümle).
Geliştirme kararları "gelistirme" ve "zor" kümeleriyle verilir. T2 her son model için bir kez koşulur.

Sürüm 2 neden: sürüm 1 (yalnız kalıplar) 1.000. adımda geliştirme kümesinde %100, zor kümede %65 tuttu. Hatalar:
bileşik adlar ("mutfak ışığını"), başa/sona eklenen yan cümleler ("Hava çok sıcak, ..."), "yanmasın" gibi olumsuz fiiller,
"hepsini" / "bütün odaların" gibi tüm ev ifadeleri, dolgu sözcükleri ("artık", "acaba"), odanın yan cümlede geçmesi
("Banyoya giriyorum, ışığı yak"). Sürüm 2 bunları kalıplara ve yüzey çeşitlemesine ekler. Zor küme bu yüzden artık
yanlı bir geliştirme ölçüsüdür; tarafsız sınav T2'dir.

Biçim: "<komut> => <json>"; json sıkıştırılmış, anahtar sırası oda, cihaz, islem, deger.
Kelime parçalayıcı bu veriye özel eğitilir (SentencePiece BPE 512, ayarlar hazirla.py ile aynı).
Çıktı: egitim/veri_evkomut/{egitim.txt, gelistirme.jsonl, tok512_ev.model, tok512_ev.bin, train.bin, val.bin,
       sizinti_raporu.json, ozet.json}
Kullanım: python -I evkomut_uret.py
"""
import itertools
import json
import os
import random
import re
import sys
from pathlib import Path

import numpy as np
import sentencepiece as spm

sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, os.environ.get("LLAMA2C", "llama2.c"))  # karpathy/llama2.c klonu
from tokenizer import Tokenizer  # noqa: E402

HERE = Path(__file__).resolve().parent
OUT = HERE / "veri_evkomut"
OUT.mkdir(exist_ok=True)
T2 = json.loads((HERE.parent / "test_seti" / "T2_komutlar.json").read_text(encoding="utf-8"))
ZOR = [json.loads(s) for s in open(OUT / "zor_gelistirme.jsonl", encoding="utf-8")]
rng = random.Random(20261208)


# ---------- sözlük ----------
def O(nom, gen, loc, locadj, acc, dat, abl, comp=None):
    """yalın, ilgi (-ın), bulunma (-da), -daki, belirtme (-ı), yönelme (-a), ayrılma (-dan), bileşik ad önü"""
    return dict(nom=nom, gen=gen, loc=loc, locadj=locadj, acc=acc, dat=dat, abl=abl, comp=comp)


ODALAR = {
    "salon": [O("salon", "salonun", "salonda", "salondaki", "salonu", "salona", "salondan", "salon"),
              O("oturma odası", "oturma odasının", "oturma odasında", "oturma odasındaki", "oturma odasını",
                  "oturma odasına", "oturma odasından", "oturma odası")],
    "mutfak": [O("mutfak", "mutfağın", "mutfakta", "mutfaktaki", "mutfağı", "mutfağa", "mutfaktan", "mutfak")],
    "yatak_odasi": [O("yatak odası", "yatak odasının", "yatak odasında", "yatak odasındaki", "yatak odasını",
                        "yatak odasına", "yatak odasından", "yatak odası"),
                    O("yatak odam", "yatak odamın", "yatak odamda", "yatak odamdaki", "yatak odamı", "yatak odama",
                        "yatak odamdan")],
    "cocuk_odasi": [O("çocuk odası", "çocuk odasının", "çocuk odasında", "çocuk odasındaki", "çocuk odasını",
                        "çocuk odasına", "çocuk odasından", "çocuk odası"),
                    O("çocukların odası", "çocukların odasının", "çocukların odasında", "çocukların odasındaki",
                        "çocukların odasını", "çocukların odasına", "çocukların odasından")],
    "banyo": [O("banyo", "banyonun", "banyoda", "banyodaki", "banyoyu", "banyoya", "banyodan", "banyo")],
}


def cih(nom, acc, poss, possacc, placc, plpossacc, plgen):
    """yalın, belirtme, iyelik, iyelik+belirtme, çoğul belirtme, çoğul iyelik+belirtme, çoğul ilgi"""
    return dict(nom=nom, acc=acc, poss=poss, possacc=possacc, placc=placc, plpossacc=plpossacc, plgen=plgen)


CIHAZLAR = {
    "isik": [cih("ışık", "ışığı", "ışığı", "ışığını", "ışıkları", "ışıklarını", "ışıkların"),
             cih("lamba", "lambayı", "lambası", "lambasını", "lambaları", "lambalarını", "lambaların")],
    "klima": [cih("klima", "klimayı", "kliması", "klimasını", "klimaları", "klimalarını", "klimaların")],
    "perde": [cih("perde", "perdeyi", "perdesi", "perdesini", "perdeleri", "perdelerini", "perdelerin")],
}
FIIL = {  # nesneli emir ve rica biçimleri
    ("isik", "ac"): ["aç", "yak", "açar mısın", "yakar mısın", "açabilir misin", "yakabilir misin", "açıver", "yakıver", "yaksana"],
    ("isik", "kapat"): ["kapat", "söndür", "kapa", "kapatır mısın", "söndürür müsün", "kapatabilir misin",
                        "söndürebilir misin", "kapatıver", "söndürsene"],
    ("klima", "ac"): ["aç", "çalıştır", "açar mısın", "çalıştırır mısın", "açabilir misin", "çalıştırsana"],
    ("klima", "kapat"): ["kapat", "kapa", "durdur", "kapatır mısın", "kapatabilir misin", "kapatsana"],
    ("perde", "ac"): ["aç", "açar mısın", "açabilir misin", "açıver", "açsana"],
    ("perde", "kapat"): ["kapat", "kapa", "kapatır mısın", "kapatabilir misin", "kapatıver", "kapatsana"],
}
NESNESIZ = {  # "salonun ışığı yansın" türü
    ("isik", "ac"): ["yansın", "açılsın", "sönmesin"], ("isik", "kapat"): ["sönsün", "kapansın", "yanmasın", "açık kalmasın"],
    ("klima", "ac"): ["açılsın", "çalışsın"], ("klima", "kapat"): ["kapansın", "dursun", "çalışmasın", "açık kalmasın"],
    ("perde", "ac"): ["açılsın", "kapalı kalmasın"], ("perde", "kapat"): ["kapansın", "açık kalmasın"],
}
DURUM = {  # tuzak: cümlede durum sözcüğü, istenen tersi. (durum, istek fiilleri)
    "kapat": [("açık kalmış", ["kapatır mısın", "kapat", "kapatsana"]), ("hâlâ açık", ["kapat", "kapatır mısın"]),
              ("açık duruyor", ["kapat", "kapatabilir misin"]), ("açık", ["kapat", "kapatır mısın"])],
    "ac": [("kapalı kalmış", ["açar mısın", "aç", "açsana"]), ("hâlâ kapalı", ["aç", "açar mısın"]),
           ("kapalı duruyor", ["aç", "açabilir misin"]), ("kapalı", ["aç", "açar mısın"])],
}
CALISIYOR = {"kapat": ("çalışıyor", ["kapat", "kapatır mısın", "durdur"]), "ac": ("çalışmıyor", ["aç", "çalıştır", "açar mısın"])}
YANIYOR = {"kapat": ("yanıyor", ["söndür", "söndürür müsün", "kapat"]), "ac": ("yanmıyor", ["yak", "yakar mısın", "aç"])}
BIRAKMA = {"kapat": ("açık bırakma", ["kapat", "kapatır mısın"]), "ac": ("kapalı bırakma", ["aç", "açar mısın"])}
AMAC = {  # amaç yan cümlesi; içinde başka cihaz sözcüğü geçebilir ("perdeyi aç da ışık girsin")
    ("perde", "ac"): ["aç da ışık girsin", "aç da güneş girsin", "aç da içerisi aydınlansın"],
    ("perde", "kapat"): ["kapat da ışık girmesin", "kapat da güneş vurmasın", "kapat da dışarıdan görünmesin"],
    ("isik", "ac"): ["yak da göreyim", "aç da kitap okuyayım"],
    ("isik", "kapat"): ["söndür de uyuyayım", "kapat da film izleyelim"],
    ("klima", "ac"): ["aç da serinleyelim", "çalıştır da oda ısınsın"],
    ("klima", "kapat"): ["kapat da üşümeyelim", "kapat da elektrik yanmasın"],
}
ODA_BAGLAM = ["{dat} giriyorum", "{dat} geçiyorum", "{dat} gidiyorum", "{abl} çıkıyorum", "{loc} oturuyorum",
              "{loc} çalışıyorum", "{loc} kitap okuyorum", "{loc} bekliyorum"]
RENK = {"kirmizi": ("kırmızı", "kırmızıya"), "yesil": ("yeşil", "yeşile"), "mavi": ("mavi", "maviye"),
        "mor": ("mor", "mora"), "beyaz": ("beyaz", "beyaza")}
RENK_FIIL = ["{r} yap", "{rd} çevir", "{r} yapar mısın", "{rd} çevirir misin", "{r} renge çevir", "{rd} geçir",
             "{rd} boya", "{r} renkte yak", "{r} yapsana"]
TUM_EV = [  # nesne kalıbı (cihaz biçimleriyle doldurulur)
    "evdeki bütün {placc}", "bütün evin {plpossacc}", "tüm evdeki {placc}", "evin bütün {plpossacc}", "bütün {placc}",
    "tüm {placc}", "her yerdeki {placc}", "evdeki tüm {placc}", "{plgen} hepsini", "evdeki {plgen} hepsini",
    "bütün odaların {plpossacc}", "tüm odalardaki {placc}", "her odanın {possacc}", "bütün odalardaki {placc}",
    "evin tamamındaki {placc}",
]


def js(oda, cihaz, islem, deger=None):
    d = {"oda": oda, "cihaz": cihaz, "islem": islem}
    if deger:
        d["deger"] = deger
    return json.dumps(d, ensure_ascii=False, separators=(",", ":"))


def uret():
    ornek = []  # (komut, json)

    def ekle(k, *a):
        ornek.append((re.sub(r"\s+", " ", k).strip(), js(*a)))

    for (cihaz, islem), fiiller in FIIL.items():
        for oda_ad, oda_bic in ODALAR.items():
            for o, c in itertools.product(oda_bic, CIHAZLAR[cihaz]):
                J = (oda_ad, cihaz, islem)
                for v in fiiller:
                    ekle(f"{o['gen']} {c['possacc']} {v}", *J)
                    ekle(f"{o['locadj']} {c['acc']} {v}", *J)
                    ekle(f"{o['loc']} {c['acc']} {v}", *J)
                    ekle(f"{o['gen']} {c['plpossacc']} {v}", *J)
                    ekle(f"{o['locadj']} {c['placc']} {v}", *J)
                    ekle(f"{c['acc']} {v}, {o['locadj']}", *J)                     # devrik
                    ekle(f"{v} {o['gen']} {c['possacc']}", *J)                     # devrik
                    if o["comp"]:                                                  # bileşik ad: "mutfak ışığını"
                        ekle(f"{o['comp']} {c['possacc']} {v}", *J)
                        ekle(f"{o['comp']} {c['plpossacc']} {v}", *J)
                for v in rng.sample(fiiller, 2):                                   # devrik, -dakini / -dakileri
                    ekle(f"{c['acc']} {v}, {o['locadj']}ni", *J)
                    ekle(f"{c['placc']} {v}, {o['locadj']}leri", *J)
                for v in NESNESIZ[(cihaz, islem)]:
                    ekle(f"{o['gen']} {c['poss']} {v}", *J)
                    ekle(f"{o['loc']} {c['nom']} {v}", *J)
                    ekle(f"{o['locadj']} {c['nom']} {v}", *J)
                    if o["comp"]:
                        ekle(f"{o['comp']} {c['poss']} {v}", *J)
                for durum, istekler in DURUM[islem]:                               # tuzak: durum sözcüğü
                    for v in istekler:
                        ekle(f"{o['loc']} {c['nom']} {durum}, {v}", *J)
                        ekle(f"{o['gen']} {c['poss']} {durum}, {v}", *J)
                ekstra = [YANIYOR[islem]] if cihaz == "isik" else [CALISIYOR[islem]] if cihaz == "klima" else []
                for durum, istekler in ekstra:
                    for v in istekler:
                        ekle(f"{o['gen']} {c['poss']} {durum}, {v}", *J)
                        ekle(f"{o['loc']} {c['nom']} {durum}, {v}", *J)
                durum, istekler = BIRAKMA[islem]                                   # "açık bırakma, kapat"
                for v in istekler:
                    ekle(f"{o['gen']} {c['possacc']} {durum}, {v}", *J)
                    ekle(f"{o['locadj']} {c['acc']} {durum}, {v}", *J)
                for v in AMAC[(cihaz, islem)]:                                     # amaç yan cümlesi
                    ekle(f"{o['gen']} {c['possacc']} {v}", *J)
                    ekle(f"{o['locadj']} {c['acc']} {v}", *J)
                for kal in rng.sample(ODA_BAGLAM, 3):                              # oda yan cümlede
                    bag = kal.format(**o)
                    for v in rng.sample(fiiller, 2):
                        ekle(f"{bag}, {c['acc']} {v}", *J)
                        ekle(f"{bag}, {c['placc']} {v}", *J)
            if cihaz == "isik":                                                     # "salonu yak"
                for o in oda_bic:
                    for v in (["yak", "aydınlat", "yakar mısın"] if islem == "ac" else ["söndür", "karart", "söndürür müsün"]):
                        ekle(f"{o['acc']} {v}", oda_ad, cihaz, islem)
        for kalip in TUM_EV:                                                        # bütün ev
            for c in CIHAZLAR[cihaz]:
                for v in fiiller:
                    ekle(f"{kalip.format(**c)} {v}", "tum_ev", cihaz, islem)
            for v in rng.sample(fiiller, 2):
                ekle(f"{CIHAZLAR[cihaz][0]['placc']} {v}, hepsini", "tum_ev", cihaz, islem)
    for deger, (r, rd) in RENK.items():                                             # renk (yalnız ışık)
        for oda_ad, oda_bic in ODALAR.items():
            for o, c in itertools.product(oda_bic, CIHAZLAR["isik"]):
                J = (oda_ad, "isik", "renk", deger)
                for kalip in RENK_FIIL:
                    v = kalip.format(r=r, rd=rd)
                    ekle(f"{o['gen']} {c['possacc']} {v}", *J)
                    ekle(f"{o['locadj']} {c['acc']} {v}", *J)
                    ekle(f"{o['gen']} {c['plpossacc']} {v}", *J)
                    ekle(f"{v} {o['gen']} {c['possacc']}", *J)
                    if o["comp"]:
                        ekle(f"{o['comp']} {c['possacc']} {v}", *J)
                for v in (f"{r} olsun", f"{r} yansın", f"{r} renk olsun"):
                    ekle(f"{o['gen']} {c['poss']} {v}", *J)
                    ekle(f"{o['loc']} {c['nom']} {v}", *J)
                    ekle(f"{o['locadj']} {c['nom']} {v}", *J)
                for olumsuz in ("kapatma", "söndürme"):                               # tuzak: olumsuzluk
                    ekle(f"{o['gen']} {c['possacc']} {olumsuz}, {r} yap", *J)
                    ekle(f"{o['locadj']} {c['acc']} {olumsuz}, {rd} çevir", *J)
                for baska, (r2, rd2) in RENK.items():                                # tuzak: "kırmızı değil, mavi"
                    if baska != deger:
                        ekle(f"{o['gen']} {c['possacc']} {r2} değil, {r} yap", *J)
                        ekle(f"{o['gen']} {c['possacc']} {r2} yapma, {r} yap", *J)
                for kal in rng.sample(ODA_BAGLAM, 2):                               # oda yan cümlede
                    ekle(f"{kal.format(**o)}, {c['acc']} {r} yap", *J)
            for o in oda_bic:
                ekle(f"{o['acc']} {r} yap", oda_ad, "isik", "renk", deger)
        for kalip in TUM_EV:
            for c in CIHAZLAR["isik"]:
                for k2 in RENK_FIIL:
                    ekle(f"{kalip.format(**c)} {k2.format(r=r, rd=rd)}", "tum_ev", "isik", "renk", deger)
    return list(dict.fromkeys(ornek))  # sırayı koruyarak tekilleştir


# ---------- yüzey çeşitlemesi ----------
BUYUK = {"i": "İ", "ı": "I", "ç": "Ç", "ğ": "Ğ", "ö": "Ö", "ş": "Ş", "ü": "Ü"}
EMIR = {"aç", "yak", "kapat", "söndür", "kapa", "çalıştır", "durdur", "yap", "çevir", "geçir", "aydınlat", "karart",
        "açıver", "yakıver", "kapatıver", "boya"}
ON_DOLGU = ["bir", "hemen", "şimdi", "biraz", "şunu"]
RENK_SOZ = {x for ikili in RENK.values() for x in ikili} | {"renge", "renkte"}  # renk ile fiil arasına dolgu girmesin
SON_DOLGU = ["artık", "hemen", "bakalım", "şimdi", "lütfen", "hadi"]
SORU_SON = ["acaba", "lütfen"]
BAGLAM_ON = ["hava çok sıcak", "hava soğudu", "üşüdüm", "çok sıcakladım", "akşam oldu", "sabah oldu", "gece oldu",
             "misafir geliyor", "misafirler geldi", "uyuyacağım", "yatmaya gidiyorum", "kitap okuyacağım",
             "film izleyeceğiz", "parti var", "eve geldim", "dışarı çıkıyorum", "evden çıkıyorum", "çocuklar uyudu",
             "bebek uyuyor", "çok karanlık", "gözümü alıyor", "toplantım var", "biraz dinleneceğim", "işim bitti",
             "geldik", "hadi bakalım", "tamam", "bak şimdi", "bir şey diyeceğim"]
BAGLAM_SON = ["üşüdüm", "çok sıcak", "gözümü alıyor", "yatıyorum", "uyuyacağım", "çıkıyorum", "misafir var",
              "karanlık oldu", "teşekkürler", "sağ ol", "çok sıcakladım"]


def buyut(s):
    return BUYUK.get(s[0], s[0].upper()) + s[1:]


def norm(s):
    s = s.replace("I", "ı").replace("İ", "i").lower()
    s = re.sub(r"[.,!?;:'\"]", " ", s)
    return re.sub(r"\s+", " ", s).strip()


def cesitle(k, adet=3):
    """Taban cümleden en çok adet+1 yüzey biçimi: düz hâli, dolgu sözcüğü, yan cümle, nezaket, büyük harf, noktalama."""
    soru = bool(re.search(r"\b(mısın|misin|musun|müsün)\b", k))
    out = {k}
    for _ in range(adet):
        s = k
        w = s.split()
        z = rng.random()
        if not soru and w[-1] in EMIR and z < 0.3 and (len(w) < 2 or w[-2] not in RENK_SOZ):
            s = " ".join(w[:-1] + [rng.choice(ON_DOLGU), w[-1]])
        elif z < 0.55 and not s.endswith("lütfen"):
            s = s + " " + rng.choice(SORU_SON if soru else SON_DOLGU)
        z = rng.random()
        if z < 0.3:
            s = rng.choice(BAGLAM_ON) + ", " + s
        elif z < 0.45:
            s = s + ", " + rng.choice(BAGLAM_SON)
        elif z < 0.55 and "lütfen" not in s:
            s = ("rica etsem " if soru else "lütfen ") + s
        out.add(s)
    sonuc = []
    for s in sorted(out):
        if rng.random() < 0.7:
            s = buyut(s)
        p = rng.random()
        s += "?" if soru and p < 0.5 else "." if p < 0.15 else "!" if (not soru and p < 0.25) else ""
        sonuc.append(s)
    return sonuc


# ---------- düzenleme uzaklığı (numpy, bütün cümlelere birden) ----------
def kodla(cumleler):
    L = max(map(len, cumleler))
    kodlar = np.full((L, len(cumleler)), -1, dtype=np.int32)  # sütun başına bir cümle
    for n, s in enumerate(cumleler):
        kodlar[:len(s), n] = [ord(ch) for ch in s]
    return kodlar, np.array([len(s) for s in cumleler])


def lev_hepsi(t, kodlar, uz):
    L, N = kodlar.shape
    onceki = np.repeat(np.arange(L + 1, dtype=np.int32)[:, None], N, axis=1)
    for i, ch in enumerate(t, 1):
        en_iyi = np.minimum(onceki[:-1] + (kodlar != ord(ch)), onceki[1:] + 1)
        simdi = np.empty_like(onceki)
        simdi[0] = i
        for j in range(1, L + 1):
            np.minimum(en_iyi[j - 1], simdi[j - 1] + 1, out=simdi[j])
        onceki = simdi
    return onceki[uz, np.arange(N)]


def main():
    taban = uret()
    n_taban = len(taban)
    print("taban cümle:", n_taban)
    rng.shuffle(taban)
    egitim = [(s, j) for k, j in taban[1000:] for s in cesitle(k)]
    gelistirme = [(rng.choice(cesitle(k)), j) for k, j in taban[:1000]]
    # sızıntı elemesi yüzey düzeyinde: T2'ye ve zor kümeye normalleştirilmiş uzaklığı 3 ya da daha az olan her cümle çıkar
    hepsi = egitim + gelistirme
    n_egt = len(egitim)
    kodlar, uz = kodla([norm(s) for s, _ in hepsi])
    rapor, elenen, zor_elenen = [], set(), 0
    for c in T2["komutlar"]:
        d = lev_hepsi(norm(c["tr"]), kodlar, uz)
        yakin = np.where(d <= 3)[0].tolist()
        elenen.update(yakin)
        rapor.append({"no": c["no"], "t2": c["tr"], "beklenen_json": js(**c["beklenen"]),
                      "elenen_yakin_sayisi": len(yakin), "elenenler": [hepsi[i][0] for i in yakin[:12]]})
    for z in ZOR:
        yakin = np.where(lev_hepsi(norm(z["komut"]), kodlar, uz) <= 3)[0].tolist()
        zor_elenen += len(set(yakin) - elenen)
        elenen.update(yakin)
    egitim = [x for n, x in enumerate(hepsi[:n_egt]) if n not in elenen]
    gelistirme = [x for n, x in enumerate(hepsi[n_egt:], n_egt) if n not in elenen]
    rng.shuffle(egitim)
    yasak = {norm(c["tr"]) for c in T2["komutlar"]} | {norm(z["komut"]) for z in ZOR}
    assert not any(norm(s) in yasak for s, _ in egitim + gelistirme)
    # her T2 cümlesine en yakın eğitim cümlesi (son eğitim kümesi üzerinde)
    kodlar, uz = kodla([norm(s) for s, _ in egitim])
    for r in rapor:
        d = lev_hepsi(norm(r["t2"]), kodlar, uz)
        i = int(np.argmin(d))
        r["en_yakin_egitim"], r["en_yakin_json"], r["uzaklik"] = egitim[i][0], egitim[i][1], int(d[i])
    (OUT / "sizinti_raporu.json").write_text(json.dumps(rapor, ensure_ascii=False, indent=1), encoding="utf-8")
    (OUT / "egitim.txt").write_text("".join(f"{s} => {j}\n" for s, j in egitim), encoding="utf-8")
    with open(OUT / "gelistirme.jsonl", "w", encoding="utf-8") as f:
        for s, j in gelistirme:
            f.write(json.dumps({"komut": s, "json": j}, ensure_ascii=False) + "\n")
    # kelime parçalayıcı
    prefix = str(OUT / "tok512_ev")
    spm.SentencePieceTrainer.train(input=str(OUT / "egitim.txt"), model_prefix=prefix, model_type="bpe", vocab_size=512,
                                   self_test_sample_size=0, input_format="text", character_coverage=1.0,
                                   num_threads=os.cpu_count(), split_digits=True, allow_whitespace_only_pieces=True,
                                   byte_fallback=True, unk_surface=r" \342\201\207 ", normalization_rule_name="identity")
    tok = Tokenizer(prefix + ".model")
    tok.export()
    ozet = {"surum": 2, "taban_cumle": n_taban, "sizinti_elenen_yuzey": len(elenen), "zor_kume_icin_ayrica_elenen": zor_elenen,
            "egitim_ornek": len(egitim), "gelistirme_ornek": len(gelistirme)}
    for ad, kume in (("train.bin", egitim), ("val.bin", gelistirme)):
        dizi = np.concatenate([np.array(tok.encode(f"{s} => {j}", bos=True, eos=False), dtype=np.uint16) for s, j in kume])
        dizi.tofile(OUT / ad)
        ozet[ad] = {"ornek": len(kume), "token": int(dizi.size), "ornek_basi_token": round(dizi.size / len(kume), 1)}
    ozet["dagilim"] = {k: sum(1 for _, j in egitim if f'"islem":"{k}"' in j) for k in ("ac", "kapat", "renk")}
    ozet["ornekler"] = [f"{s} => {j}" for s, j in rng.sample(egitim, 40)]
    (OUT / "ozet.json").write_text(json.dumps(ozet, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps({k: v for k, v in ozet.items() if k != "ornekler"}, ensure_ascii=False, indent=1))
    for x in ozet["ornekler"]:
        print("  ", x)
    print("\nT2'ye en yakın eğitim cümleleri:")
    for r in rapor:
        print(f'{r["no"]:2d} [{r["uzaklik"]}] {r["t2"]}  <-  {r["en_yakin_egitim"]}  (elenen yakın: {r["elenen_yakin_sayisi"]})')


main()
