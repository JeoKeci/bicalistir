"""Çipteki masal modelinde T1 masalları ve T5 hız ölçümü. 8 Aralık 2026.
T1 (test_seti/README.md): başlangıç "Bir gün Tekir", 200 yeni token, sıcaklık 0,8, top-p 0,9, 3 örnek.
  Tohum --tohum ile başlar; çip her üretimden sonra tohumu bir artırır (1, 2, 3).
T5 hız: /olc → aynı başlangıçla 3 üretim, ortalama tok/s.
Kullanım (ESP-IDF python ortamı): python -I cip_masal_olc.py --model tekir
Çıktı: sonuclar/b0/T1_masal_cip_<tarih>_<model>.json (ham metinler; puanlama ayrı yapılır)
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
ap.add_argument("--tohum", type=int, default=1)
ap.add_argument("--adet", type=int, default=3)
ap.add_argument("--baslangic", default="Bir gün Tekir")
a = ap.parse_args()

ISTEM = re.compile(r"\n[\w?]+> $")
s = serial.Serial()
s.port, s.baudrate, s.timeout = a.port, 115200, 0.2
s.dtr = s.rts = False
s.open()


def gonder(satir, sure=120):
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
gonder(f"/tohum {a.tohum}")
ornekler = []
for _ in range(a.adet):
    y = gonder(a.baslangic)
    m = re.search(r">>> (.*?)\n\[(\d+) yeni token, ([\d.]+) tok/s, tohum (\d+)\]", y, re.S)
    if not m:
        raise SystemExit(f"beklenmeyen çıktı:\n{y}")
    ornekler.append({"tohum": int(m.group(4)), "yeni_token": int(m.group(2)), "tok_s": float(m.group(3)), "metin": m.group(1).strip()})
    print(f'--- tohum {m.group(4)} | {m.group(2)} token | {m.group(3)} tok/s\n{m.group(1).strip()}\n', flush=True)
y = gonder("/olc", sure=300)
m = re.search(r"OLCUM: 3 calistirma ortalamasi ([\d.]+) tok/s", y)
hiz = float(m.group(1)) if m else None
print("T5 hız (3 çalıştırma ortalaması):", hiz, "tok/s")
s.close()
hedef = VIDEO / "sonuclar" / "b0"
hedef.mkdir(parents=True, exist_ok=True)
ad = f"T1_masal_cip_{datetime.date.today().isoformat()}_{a.model}.json"
(hedef / ad).write_text(json.dumps({
    "aciklama": "T1 masalları ve T5 hızı çipte (ESP32-S3, internet yok, Wi-Fi/Bluetooth başlatılmadı). Ham metin; puanlama ayrı.",
    "model": a.model, "tarih": datetime.datetime.now().isoformat(timespec="seconds"),
    "ayar": {"baslangic": a.baslangic, "yeni_token": 200, "sicaklik": 0.8, "top_p": 0.9, "ilk_tohum": a.tohum},
    "ornekler": ornekler, "T5_hiz_tok_s_3_ortalama": hiz, "olc_ham": y.strip()},
    ensure_ascii=False, indent=1), encoding="utf-8")
print("kaydedildi:", hedef / ad)
