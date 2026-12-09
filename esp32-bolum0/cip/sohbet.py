"""Çekim için sohbet ekranı: bilgisayardan yazılan satır karta gider, çipin cevabı renkli gösterilir. 8 Aralık 2026.
Masal modelinde metin canlı akar; evkomut modelinde JSON, LED'in rengi ve süre gösterilir.
"/" ile başlayan satırlar karta olduğu gibi gider (/model evkomut, /olc, /liste). Çıkış: Ctrl+C.
Kullanım (ESP-IDF python ortamı): python -I sohbet.py [--port COM3]
"""
import argparse
import os
import re
import sys
import time

import serial

sys.stdout.reconfigure(encoding="utf-8")
sys.stdin.reconfigure(encoding="utf-8")
os.system("")  # Windows konsolunda ANSI renklerini aç
ap = argparse.ArgumentParser()
ap.add_argument("--port", default="COM3")
a = ap.parse_args()

R = "\033[0m"
KALIN, GRI, SARI, CAMGOBEGI, YESIL = "\033[1m", "\033[90m", "\033[93m", "\033[96m", "\033[92m"
LED_RENK = {"kirmizi": "\033[41m", "yesil": "\033[42m", "mavi": "\033[44m", "mor": "\033[45m", "beyaz": "\033[47m"}
ISTEM = re.compile(r"\n([\w?]+)> $")

s = serial.Serial()
s.port, s.baudrate, s.timeout = a.port, 115200, 0.05
s.dtr = s.rts = False
s.open()


def gonder(satir, canli):
    s.write(satir.encode("utf-8") + b"\r")
    buf, yazilan, t0 = "", 0, time.time()
    while time.time() - t0 < 120:
        b = s.read(4096)
        if not b:
            continue
        buf += b.decode("utf-8", errors="replace").replace("\r", "")
        if canli:  # masal: ">>> " sonrasını canlı bas
            i = buf.find(">>> ")
            if i >= 0:
                govde = buf[i + 4:]
                kes = govde.find("\n[")
                yeni = govde[yazilan:kes if kes >= 0 else len(govde)]
                if yeni:
                    print(f"{KALIN}{yeni}{R}", end="", flush=True)
                    yazilan += len(yeni)
        if ISTEM.search(buf):
            break
    return buf


time.sleep(0.2)
s.read(65536)
b = gonder("/liste", False)  # etkin modeli istem satırından öğren
m = ISTEM.search(b)
model = m.group(1) if m else "?"
print(f"\n{KALIN}{CAMGOBEGI}  1 MB dil modeli · ESP32-S3 · internet yok · Wi-Fi kapalı{R}")
print(f"{GRI}  etkin model: {model}   (/model <ad> ile değiştir, /liste, /olc){R}\n")
try:
    while True:
        satir = input(f"{SARI}{KALIN}Sen ›{R} ").strip()
        if not satir:
            continue
        masal = not satir.startswith("/") and not model.startswith("evkomut")
        if masal:
            print(f"{CAMGOBEGI}Çip ›{R} ", end="", flush=True)
        y = gonder(satir, masal)
        m = ISTEM.search(y)
        if m:
            model = m.group(1)
        if satir.startswith("/"):
            print(f"{GRI}{ISTEM.sub('', y).split(chr(10), 1)[-1].strip()}{R}\n")
            continue
        if masal:
            ist = re.search(r"\[(\d+) yeni token, ([\d.]+) tok/s", y)
            print(f"\n{GRI}  {ist.group(1)} token · {ist.group(2)} token/sn{R}\n" if ist else "\n")
            continue
        js = re.search(r"^JSON: (.*)$", y, re.M)
        led = re.search(r"^LED: (.*?)(?: \||$)", y, re.M)
        sure = re.search(r"\[(\d+) ms", y)
        print(f"{CAMGOBEGI}Çip ›{R} {KALIN}{js.group(1) if js else '?'}{R}")
        if led:
            l = led.group(1)
            renk = next((k for k in LED_RENK if l.endswith(k)), None)
            kutu = f"{LED_RENK[renk]}      {R}" if renk and l.startswith("acik") else ("\033[40m      " + R)
            print(f"{YESIL}LED ›{R} {kutu} {l}")
        if sure:
            print(f"{GRI}  {sure.group(1)} ms{R}\n")
except (KeyboardInterrupt, EOFError):
    print()
finally:
    s.close()
