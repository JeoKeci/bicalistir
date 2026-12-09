"""Gemini'nin yazdığı bağımsız ev komutu kümesini denetler. 8 Aralık 2026. MODELİ ÇALIŞTIRMAZ.
1) Biçim ve şema: alan sırası, değerler, renk yalnız ışıkta, deger yalnız renkte, tekrar, 'yazim' türünde Türkçe karakter.
2) Dağılım: görev dosyasındaki alt sınırlar (bagimsiz_test/GOREV_gemini_evkomut.md).
3) Yakınlık: her cümlenin eğitim, geliştirme, zor ve T2 kümelerindeki en yakın cümlesi
   (evkomut_uret.py ile aynı metin düzeltme + Levenshtein; sızıntı eşiği 3 karakter).
Kullanım: python -I bagimsiz_denetle.py  → ../bagimsiz_test/denetim_raporu.json
"""
import json
import re
import sys
from collections import Counter
from pathlib import Path

import numpy as np

sys.stdout.reconfigure(encoding="utf-8")
HERE = Path(__file__).resolve().parent
KOK = HERE.parent
DOSYA = KOK / "bagimsiz_test" / "evkomut_gemini.jsonl"
RAPOR = KOK / "bagimsiz_test" / "denetim_raporu.json"
T2 = json.loads((KOK / "test_seti" / "T2_komutlar.json").read_text(encoding="utf-8"))
SEMA = T2["sema"]
TURLER = ["dogrudan", "kibar", "gunluk", "dolayli", "yazim"]
TR_HARF = set("çğıöşüÇĞİÖŞÜâîûÂÎÛ")
ESIK = 3


def norm(s):  # evkomut_uret.py ile aynı
    s = s.replace("I", "ı").replace("İ", "i").lower()
    s = re.sub(r"[.,!?;:'\"]", " ", s)
    return re.sub(r"\s+", " ", s).strip()


def kodla(cumleler):  # evkomut_uret.py ile aynı
    L = max(map(len, cumleler))
    kodlar = np.full((L, len(cumleler)), -1, dtype=np.int32)
    for n, s in enumerate(cumleler):
        kodlar[:len(s), n] = [ord(ch) for ch in s]
    return kodlar, np.array([len(s) for s in cumleler])


def lev_hepsi(t, kodlar, uz):  # evkomut_uret.py ile aynı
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


satirlar = [json.loads(s) for s in DOSYA.read_text(encoding="utf-8").splitlines() if s.strip()]

# 1) Biçim ve şema
hatalar = []
for i, r in enumerate(satirlar, 1):
    if list(r) != ["no", "tur", "komut", "beklenen"]:
        hatalar.append((i, f"alan sırası {list(r)}"))
        continue
    if r["no"] != i:
        hatalar.append((i, f"no={r['no']}"))
    if r["tur"] not in TURLER:
        hatalar.append((i, f"tur={r['tur']}"))
    b = r["beklenen"]
    anahtar = ["oda", "cihaz", "islem"] + (["deger"] if b.get("islem") == "renk" else [])
    if list(b) != anahtar:
        hatalar.append((i, f"beklenen anahtarları {list(b)}"))
    for k, v in b.items():
        if v not in SEMA.get(k, []):
            hatalar.append((i, f"şema dışı {k}={v}"))
    if b.get("islem") == "renk" and b.get("cihaz") != "isik":
        hatalar.append((i, "renk yalnız ışıkta"))
    if r["tur"] == "yazim" and set(r["komut"]) & TR_HARF:
        hatalar.append((i, "yazim türünde Türkçe karakter"))
    if "\n" in r["komut"] or not r["komut"].strip():
        hatalar.append((i, "komut tek satır değil ya da boş"))
tekrar = [k for k, n in Counter(norm(r["komut"]) for r in satirlar).items() if n > 1]

# 2) Dağılım
B = [r["beklenen"] for r in satirlar]
sayim = {
    "toplam": len(satirlar),
    "tur": dict(Counter(r["tur"] for r in satirlar)),
    "oda": dict(Counter(b["oda"] for b in B)),
    "cihaz": dict(Counter(b["cihaz"] for b in B)),
    "islem": dict(Counter(b["islem"] for b in B)),
    "deger": dict(Counter(b["deger"] for b in B if "deger" in b)),
}
sinirlar = {
    "toplam 50": sayim["toplam"] == 50,
    "her türden 10": all(sayim["tur"].get(t) == 10 for t in TURLER),
    "her oda ≥ 5": all(sayim["oda"].get(o, 0) >= 5 for o in SEMA["oda"]),
    "isik ≥ 25": sayim["cihaz"].get("isik", 0) >= 25,
    "klima ≥ 10": sayim["cihaz"].get("klima", 0) >= 10,
    "perde ≥ 10": sayim["cihaz"].get("perde", 0) >= 10,
    "renk ≥ 10": sayim["islem"].get("renk", 0) >= 10,
    "her renk ≥ 2": all(sayim["deger"].get(d, 0) >= 2 for d in SEMA["deger"]),
}

# 3) Yakınlık
egitim = [s.split(" => ")[0] for s in (HERE / "veri_evkomut" / "egitim.txt").read_text(encoding="utf-8").splitlines() if " => " in s]
gelistirme = [json.loads(s)["komut"] for s in open(HERE / "veri_evkomut" / "gelistirme.jsonl", encoding="utf-8")]
zor = [json.loads(s)["komut"] for s in open(HERE / "veri_evkomut" / "zor_gelistirme.jsonl", encoding="utf-8")]
t2 = [c["tr"] for c in T2["komutlar"]]
hazir = {}
for ad, liste in {"egitim": egitim, "gelistirme": gelistirme, "zor": zor, "t2": t2}.items():
    tekil = sorted({norm(s) for s in liste})
    hazir[ad] = (*kodla(tekil), tekil)
yakinlik = []
for r in satirlar:
    t = norm(r["komut"])
    satir = {"no": r["no"], "tur": r["tur"], "komut": r["komut"]}
    for ad, (kodlar, uz, tekil) in hazir.items():
        d = lev_hepsi(t, kodlar, uz)
        j = int(d.argmin())
        satir[ad] = {"uzaklik": int(d[j]), "en_yakin": tekil[j]}
    yakinlik.append(satir)
    print(f"{r['no']:>2} {r['tur']:<8} eğitim {satir['egitim']['uzaklik']:>2} · T2 {satir['t2']['uzaklik']:>2} · zor {satir['zor']['uzaklik']:>2}"
          f" | {r['komut']}  ~  {satir['egitim']['en_yakin']}")
ozet_yakin = {ad: {"birebir": sum(s[ad]["uzaklik"] == 0 for s in yakinlik),
                   f"esik_{ESIK}_ve_alti": sum(s[ad]["uzaklik"] <= ESIK for s in yakinlik)} for ad in hazir}

rapor = {"aciklama": "Gemini'nin bağımsız ev komutu kümesinin denetimi. Model çalıştırılmadı. 8 Aralık 2026.",
         "dosya": str(DOSYA.relative_to(KOK)), "kume_boyutlari": {ad: len(v[2]) for ad, v in hazir.items()},
         "bicim_hatalari": hatalar, "tekrar": tekrar, "sayim": sayim, "alt_sinirlar": sinirlar,
         "yakinlik_ozet": ozet_yakin, "yakinlik": yakinlik}
RAPOR.write_text(json.dumps(rapor, ensure_ascii=False, indent=1), encoding="utf-8")
print("\nbiçim hataları:", hatalar or "yok", "| tekrar:", tekrar or "yok")
print("sayım:", json.dumps(sayim, ensure_ascii=False))
print("alt sınırlar:", sinirlar)
print("yakınlık özeti:", ozet_yakin, "| tekil küme boyutları:", rapor["kume_boyutlari"])
