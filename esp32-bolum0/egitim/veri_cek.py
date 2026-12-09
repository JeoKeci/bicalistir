"""Türkçe masal verisini çeker: esat-krky/TinyStories_Turkish (CDLA-Sharing-1.0), Hugging Face satır servisi üzerinden.
Kullanıcı onayı: "ok indir" (8 Aralık 2026). Arrow okuyucu (pyarrow) kurulu olmadığı için aynı veri satır servisinden JSON
olarak çekilir. 200.000 eğitim + 5.000 doğrulama masalı.
İlk deneme 17.200. satırda 8 yeniden denemeden sonra düştü ve elde edilenler kayboldu (her şey sonda yazılıyordu).
Bu sürüm her sayfayı (100 masal) ayrı dosyaya yazar: yarıda kalırsa yeniden çalıştırınca kaldığı yerden devam eder.
3 paralel bağlantı; hata başına artan bekleme (en çok 60 sn, 30 deneme); her hata kodu sayılır.
Çıktı: $TINYSTORIES_TR/{train,val}.jsonl ({"text": ...} satırları) ve KAYNAK.txt.
Kullanım: python -I veri_cek.py
"""
import os
import json
import random
import shutil
import sys
import time
import urllib.error
import urllib.request
from collections import Counter
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
sys.stderr.reconfigure(encoding="utf-8")
OUT = Path(os.environ.get("TINYSTORIES_TR", "veri/TinyStories_Turkish"))
ONBELLEK = OUT / "_sayfalar"
ONBELLEK.mkdir(parents=True, exist_ok=True)
URL = "https://datasets-server.huggingface.co/rows?dataset=esat-krky/TinyStories_Turkish&config=default&split={split}&offset={off}&length=100"
UA = {"User-Agent": "Mozilla/5.0"}
hatalar = Counter()


def sayfa(split, off):
    yol = ONBELLEK / f"{split}_{off:07d}.json"
    if yol.exists():
        return 0
    for deneme in range(30):
        try:
            r = urllib.request.urlopen(urllib.request.Request(URL.format(split=split, off=off), headers=UA), timeout=60)
            metinler = [x["row"]["text"] for x in json.loads(r.read())["rows"]]
            gecici = yol.with_suffix(".tmp")
            gecici.write_text(json.dumps(metinler, ensure_ascii=False), encoding="utf-8")
            gecici.replace(yol)
            return 1
        except urllib.error.HTTPError as e:
            hatalar[f"HTTP {e.code}"] += 1
        except Exception as e:  # zaman aşımı, bağlantı kopması
            hatalar[type(e).__name__] += 1
        time.sleep(min(60, 2 ** min(deneme, 6)) + random.random())
    raise RuntimeError(f"{split} {off} alınamadı (30 deneme)")


def cek(split, adet, dosya):
    t0 = time.time()
    offsetler = list(range(0, adet, 100))
    yeni = 0
    with ThreadPoolExecutor(3) as ex:
        isler = [ex.submit(sayfa, split, o) for o in offsetler]
        for i, f in enumerate(as_completed(isler)):
            yeni += f.result()
            if (i + 1) % 100 == 0:
                print(f"{split}: {i + 1}/{len(offsetler)} sayfa  {time.time() - t0:.0f} sn  hatalar {dict(hatalar)}", flush=True)
    n = 0
    with open(OUT / dosya, "w", encoding="utf-8") as f:
        for off in offsetler:
            for m in json.loads((ONBELLEK / f"{split}_{off:07d}.json").read_text(encoding="utf-8")):
                f.write(json.dumps({"text": m}, ensure_ascii=False) + "\n")
                n += 1
    print(f"{split}: {n} masal -> {OUT / dosya} ({time.time() - t0:.0f} sn, bu çalışmada {yeni} yeni sayfa)", flush=True)
    return n


nt = cek("train", 200_000, "train.jsonl")
nv = cek("validation", 5_000, "val.jsonl")
(OUT / "KAYNAK.txt").write_text(
    "Kaynak: https://huggingface.co/datasets/esat-krky/TinyStories_Turkish (TinyStories'in Türkçe çevirisi)\n"
    "Özgün veri: TinyStories, Ronen Eldan ve Yuanzhi Li (2023)\n"
    "Lisans: CDLA-Sharing-1.0 (veri değiştirilip paylaşılırsa aynı lisansla; model eğitimi serbest)\n"
    f"Çekiliş: 8 Aralık 2026, Hugging Face satır servisi; eğitim {nt} (ilk 200.000 satır), doğrulama {nv} (ilk 5.000 satır)\n"
    "Kullanıcı onayı: 'ok indir' (8 Aralık 2026)\n", encoding="utf-8")
shutil.rmtree(ONBELLEK)  # bu betiğin kendi ara dosyaları; JSONL'ler yazıldıktan sonra gereksiz
print("bitti; yeniden deneme sayıları:", dict(hatalar))
