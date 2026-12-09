"""Çipe seri porttan komut gönderip yanıtı okur (bilgisayar tarafı yardımcı). 8 Aralık 2026.
Kart açıkken bağlanır; --sifirla verilirse kart yeniden başlatılır ve açılış çıktısı da okunur.
Her komuttan sonra istem satırı ("<model>> ") gelene kadar ya da --sure dolana kadar bekler.
Kullanım (ESP-IDF python ortamı, pyserial içinde):
  python -I seri_komut.py --port COM3 --sifirla "/liste" "Once upon a time" --kayit cikti.txt
"""
import argparse
import re
import sys
import time

import serial

sys.stdout.reconfigure(encoding="utf-8")
ap = argparse.ArgumentParser()
ap.add_argument("komutlar", nargs="*")
ap.add_argument("--port", default="COM3")
ap.add_argument("--sifirla", action="store_true")
ap.add_argument("--sure", type=float, default=180)
ap.add_argument("--kayit", default=None)
a = ap.parse_args()

ISTEM = re.compile(r"\n[\w?]+> $")
s = serial.Serial()
s.port, s.baudrate, s.timeout = a.port, 115200, 0.2
s.dtr = False
s.rts = False
s.open()
tum = []


def oku(sure):
    buf, t0 = "", time.time()
    while time.time() - t0 < sure:
        b = s.read(4096)
        if b:
            parca = b.decode("utf-8", errors="replace")
            buf += parca
            print(parca, end="", flush=True)
            if ISTEM.search(buf.replace("\r", "")):
                break
    tum.append(buf)
    return buf


if a.sifirla:
    s.rts = True   # EN düşük: yeniden başlat
    time.sleep(0.15)
    s.rts = False
    oku(25)
else:
    s.write(b"\r")
    oku(5)
for k in a.komutlar:
    s.write(k.encode("utf-8") + b"\r")
    oku(a.sure)
s.close()
if a.kayit:
    open(a.kayit, "w", encoding="utf-8").write("".join(tum).replace("\r", ""))
