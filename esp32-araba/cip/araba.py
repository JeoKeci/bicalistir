"""Araba yazılımına seri porttan komut gönderir, cevabı basar (Video 17, 25 Aralık 2026, Claude). masa.py'nin bu yazılıma uyanı.
Kullanım (ESP-IDF python'u):  python -I araba.py "i2c"  "duyu 3"  "s iki metre ilerle"  [--sn 6] [--port COM3]
  Birden çok komut sırayla gider; her biri 'araba> ' istemi gelene ya da --sn dolana kadar beklenir.
  python -I araba.py --dinle --sn 20        yalnız dinler
Port açılırken DTR/RTS düşük tutulur: kart yeniden başlamaz."""
import argparse
import sys
import time

import serial

sys.stdout.reconfigure(encoding="utf-8")
ap = argparse.ArgumentParser()
ap.add_argument("komut", nargs="*")
ap.add_argument("--port", default="COM3")
ap.add_argument("--sn", type=float, default=6.0)
ap.add_argument("--dinle", action="store_true")
a = ap.parse_args()
s = serial.Serial()
s.port, s.baudrate, s.timeout = a.port, 115200, 0.05
s.dtr = s.rts = False
s.open()
try:
    s.reset_input_buffer()
    for k in a.komut or [""]:
        if k: s.write((k + "\r").encode("utf-8"))
        b, son = b"", time.time() + a.sn
        while time.time() < son:
            y = s.read(512); b += y
            if a.dinle and y: print(y.decode("utf-8", errors="replace").replace("\r", ""), end="", flush=True)   # dinlerken anında yaz: durdurulunca kayıt kaybolmasın
            if not a.dinle and k and b.rstrip().endswith(b"araba>"): break
        if not a.dinle: print(b.decode("utf-8", errors="replace").replace("\r", "").replace("araba> ", "").strip() or "(cevap yok)", flush=True)
finally:
    s.close()
