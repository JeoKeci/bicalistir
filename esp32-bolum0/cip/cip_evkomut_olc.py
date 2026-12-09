"""Çipteki evkomut modelini ölçer: cümleleri seri porttan tek tek gönderir, çipin JSON'unu beklenenle karşılaştırır. 8 Aralık 2026.
Ölçüler test_seti/README.md T2 ile aynı: (a) geçerli JSON yüzdesi, (b) tam doğru yüzdesi; ek olarak alan doğruluğu ve süre.
--kume t2  : 20 sabit T2 komutu. Her son model için bir kez; ham çıktılar sonuclar/b0/ altına yazılır.
--kume zor : 40 cümlelik zor geliştirme kümesi (T2 değil); çıktılar olcumler/ altına.
--kume gemini : Gemini'nin bağımsız 49 komutu (bagimsiz_test/, ek ölçüm). Her son model için bir kez; sonuclar/b0/ altına.
--pc       : aynı cümlelerde bilgisayardaki (PyTorch) çıktılar; verilirse çip ile birebir karşılaştırılır (taşıma doğrulaması).
Kullanım (ESP-IDF python ortamı):
  python -I cip_evkomut_olc.py --model evkomut --kume zor [--pc ../egitim/ciktilar/evkomut/zor_son.json]
"""
import argparse
import datetime
import json
import re
import sys
import time
from pathlib import Path

import serial

sys.stdout.reconfigure(encoding="utf-8")
HERE = Path(__file__).resolve().parent
VIDEO = HERE.parent  # paketin kökü (esp32-bolum0)
ap = argparse.ArgumentParser()
ap.add_argument("--port", default="COM3")
ap.add_argument("--model", required=True, help="paketteki model adı")
ap.add_argument("--kume", choices=["t2", "zor", "gemini"], required=True)
ap.add_argument("--pc", default=None, help="bilgisayar çıktıları (evkomut_test.py'nin T2 json'u ya da aynı biçimde liste)")
a = ap.parse_args()

if a.kume == "t2":
    t2 = json.loads((VIDEO / "test_seti" / "T2_komutlar.json").read_text(encoding="utf-8"))
    ornekler = [{"no": c["no"], "komut": c["tr"], "beklenen": c["beklenen"]} for c in t2["komutlar"]]
elif a.kume == "gemini":
    ornekler = [json.loads(s) for s in open(VIDEO / "bagimsiz_test" / "evkomut_gemini_donmus.jsonl", encoding="utf-8")]
    ornekler = [{"no": o["no"], "tur": o["tur"], "komut": o["komut"], "beklenen": o["beklenen"]} for o in ornekler]
else:
    ornekler = [json.loads(s) for s in open(VIDEO / "egitim" / "veri_evkomut" / "zor_gelistirme.jsonl", encoding="utf-8")]
    ornekler = [{"no": i + 1, "komut": o["komut"], "beklenen": json.loads(o["json"])} for i, o in enumerate(ornekler)]

ISTEM = re.compile(r"\n[\w?]+> $")
s = serial.Serial()
s.port, s.baudrate, s.timeout = a.port, 115200, 0.2
s.dtr = s.rts = False
s.open()


def gonder(satir, sure=30):
    s.write(satir.encode("utf-8") + b"\r")
    buf, t0 = "", time.time()
    while time.time() - t0 < sure:
        b = s.read(4096)
        if b:
            buf += b.decode("utf-8", errors="replace")
            if ISTEM.search(buf.replace("\r", "")):
                break
    return buf.replace("\r", "")


s.write(b"\r")
time.sleep(0.5)
s.read(65536)
yanit = gonder(f"/model {a.model}")
if f"Model: {a.model}" not in yanit:
    raise SystemExit(f"model yüklenemedi:\n{yanit}")
sonuc = []
for o in ornekler:
    y = gonder(o["komut"])
    m = re.search(r"^JSON: (.*)$", y, re.M)
    sure = re.search(r"\[(\d+) ms, (\d+) token\]", y)
    cikti = m.group(1).strip() if m else ""
    try:
        d = json.loads(cikti)
        gecerli = isinstance(d, dict)
    except Exception:
        d, gecerli = None, False
    dogru = gecerli and d == o["beklenen"]
    sonuc.append({**o, "cikti": cikti, "gecerli_json": gecerli, "tam_dogru": dogru,
                  "ms": int(sure.group(1)) if sure else None, "led": (re.search(r"^LED: (.*?)( \||$)", y, re.M) or [None, None])[1]})
    print(f'{o["no"]:2d} {"✅" if dogru else "❌"} {o["komut"]}  →  {cikti}  [{sonuc[-1]["ms"]} ms]', flush=True)
s.close()
n = len(sonuc)
alan = {k: round(100 * sum(1 for r in sonuc if r["gecerli_json"] and json.loads(r["cikti"]).get(k) == r["beklenen"].get(k)) / n, 1)
        for k in ("oda", "cihaz", "islem", "deger")}
sureler = [r["ms"] for r in sonuc if r["ms"]]
ozet = {"n": n, "gecerli_json_yuzde": round(100 * sum(r["gecerli_json"] for r in sonuc) / n, 1),
        "tam_dogru_yuzde": round(100 * sum(r["tam_dogru"] for r in sonuc) / n, 1), "alan_dogruluk_yuzde": alan,
        "ortalama_ms": round(sum(sureler) / len(sureler)) if sureler else None}
if a.pc:
    pc = json.loads(Path(a.pc).read_text(encoding="utf-8"))
    pc = {x["komut"]: x["cikti"] for x in (pc["ciktilar"] if isinstance(pc, dict) else pc)}
    ayni = sum(1 for r in sonuc if pc.get(r["komut"]) == r["cikti"])
    ozet["pc_ile_ayni_cikti"] = f"{ayni}/{n}"
if a.kume == "gemini":  # tür başına ve eğitimde olmayan komutlar (en yakın eğitim cümlesine uzaklık > 3)
    rapor = json.loads((VIDEO / "bagimsiz_test" / "denetim_raporu.json").read_text(encoding="utf-8"))
    uzak = {y["no"]: y["egitim"]["uzaklik"] for y in rapor["yakinlik"]}
    turler = {}
    for r in sonuc:
        turler.setdefault(r["tur"], []).append(r["tam_dogru"])
    ozet["tur_basina_tam_dogru"] = {k: f"{sum(v)}/{len(v)}" for k, v in turler.items()}
    yeni = [r["tam_dogru"] for r in sonuc if uzak[r["no"]] > 3]
    eski = [r["tam_dogru"] for r in sonuc if uzak[r["no"]] <= 3]
    ozet["egitimde_olmayan_tam_dogru"] = f"{sum(yeni)}/{len(yeni)}"
    ozet["egitimde_olan_ya_da_cok_yakin_tam_dogru"] = f"{sum(eski)}/{len(eski)}"
print(ozet)
hedef = (VIDEO / "sonuclar" / "b0") if a.kume in ("t2", "gemini") else (HERE / "olcumler")
hedef.mkdir(parents=True, exist_ok=True)
onek = {"t2": "T2", "zor": "zor", "gemini": "EK_gemini"}[a.kume]
ad = f"{onek}_evkomut_cip_{datetime.date.today().isoformat()}_{a.model}.json"
(hedef / ad).write_text(json.dumps({
    "aciklama": "Çipte ölçüm (ESP32-S3, internet yok, Wi-Fi/Bluetooth başlatılmadı). Açgözlü çözme (sıcaklık 0), en çok 48 token.",
    "model": a.model, "tarih": datetime.datetime.now().isoformat(timespec="seconds"), "ozet": ozet, "ciktilar": sonuc},
    ensure_ascii=False, indent=1), encoding="utf-8")
print("kaydedildi:", hedef / ad)
