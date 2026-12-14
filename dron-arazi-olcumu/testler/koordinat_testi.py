"""koordinat.py için bilinen değerlerle test.  Çalıştır: python testler/koordinat_testi.py

1. EPSG Guidance Note 7-2'nin Transversal Merkator örneği (OSGB 1936 / British National Grid):
   50°30'K, 0°30'D -> E 577274,99  N 69740,50 (yayımlanan değerler, santime yuvarlı).
2. Wikipedia'daki UTM örneği: CN Kulesi 43°38'33,24"K 79°23'13,7"B -> UTM 17: 630084 D, 4833438 K (metreye yuvarlı).
3. Gidiş-dönüş: ileri + geri dönüşüm, dilim kenarına kadar mikrometre altında kapanmalı.
4. Aynı orta meridyen: UTM 36N -> TM33 yalnız ölçek farkıdır (0,9996); elipsoit farkı (WGS84 / GRS80) milimetrenin altında.
"""
import math
import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from koordinat import TM, donustur, sistem, tm3, utm  # noqa: E402

sys.stdout.reconfigure(encoding="utf-8")
hatalar = []


def kontrol(ad, kosul, ayrinti):
    print(f"{'TAMAM' if kosul else 'HATA '}  {ad}: {ayrinti}")
    if not kosul:
        hatalar.append(ad)


# 1. EPSG GN 7-2
bng = TM("OSGB36 BNG", 27700, -2.0, 0.9996012717, 400000.0, -100000.0, (6377563.396, 1 / 299.3249646),
         baslangic_enlemi=49.0)
e, n = bng.ileri(50.5, 0.5)
kontrol("EPSG 7-2 ileri", abs(e - 577274.99) < 0.015 and abs(n - 69740.50) < 0.015, f"E {e:.3f}  N {n:.3f}")
en, bo = bng.geri(577274.99, 69740.50)
kontrol("EPSG 7-2 geri", abs(en - 50.5) < 2e-7 and abs(bo - 0.5) < 2e-7, f"{en:.8f}  {bo:.8f}")

# 2. CN Kulesi
e, n = utm(17).ileri(43 + 38 / 60 + 33.24 / 3600, -(79 + 23 / 60 + 13.7 / 3600))
kontrol("CN Kulesi UTM 17N", abs(e - 630084) < 1 and abs(n - 4833438) < 1, f"E {e:.2f}  N {n:.2f}")

# 3. Gidiş-dönüş (Türkiye enlemleri, orta meridyenden 4,5 dereceye kadar)
rnd = random.Random(7)
en_buyuk = 0.0
for s in (utm(35), utm(36), utm(37), tm3(30), tm3(33), tm3(42)):
    for _ in range(400):
        enlem, boylam = rnd.uniform(35, 43), s.lon0 + rnd.uniform(-4.5, 4.5)
        e, n = s.ileri(enlem, boylam)
        e2, n2 = s.ileri(*s.geri(e, n))
        en_buyuk = max(en_buyuk, math.hypot(e2 - e, n2 - n))
kontrol("Gidiş-dönüş", en_buyuk < 1e-6, f"en büyük kapanma {en_buyuk * 1e6:.4f} mikrometre")

# 4. UTM 36N -> TM33: ölçek ilişkisi
en_buyuk = 0.0
u, t = utm(36), tm3(33)
for _ in range(400):
    e, n = u.ileri(rnd.uniform(36, 42), rnd.uniform(31.5, 34.5))
    y, x = donustur(u, t, e, n)
    en_buyuk = max(en_buyuk, math.hypot(y - (500000 + (e - 500000) / 0.9996), x - n / 0.9996))
kontrol("UTM36N -> TM33 ölçek", en_buyuk < 5e-4, f"ölçek formülünden en büyük fark {en_buyuk * 1000:.3f} mm")

# 5. Sistem adları
for ad, epsg in (("TM33", 5255), ("tm 30", 5254), ("EPSG:5259", 5259), ("UTM36N", 32636), ("WGS84 UTM 36N", 32636),
                 ("EPSG:32635", 32635), ("utm 36s", 32736)):
    kontrol(f"sistem({ad!r})", sistem(ad).epsg == epsg, sistem(ad).ad)

print("\nSONUÇ:", "hepsi geçti" if not hatalar else f"{len(hatalar)} hata: {hatalar}")
sys.exit(1 if hatalar else 0)
