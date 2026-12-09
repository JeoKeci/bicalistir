"""Ham Wi-Fi verisi (CSI) şelalesi: kartın her Wi-Fi paketinde ölçtüğü 56 alt kanalın gücü.

ESPectre Direct HTTP: GET /espectre/v1/csi (Origin başlığı gerekir). Bu akış açıkken ESPectre'nin
kendi hareket algılaması duraklar (docs/API.md); akış kapanınca kart yeniden ayar yapar.

Kayıt biçimi (3.2.2'de ölçerek çözüldü, 9 Aralık 2026; capabilities: record_version 8,
frame_prefix_bytes 60):
  her kayıt 252 bayt = 60 bayt önek + 192 bayt yük
  önek: "ESPR" | protokol 1 | kayıt sürümü 8 | önek uzunluğu u16=60 | 16 bayt oturum kimliği |
        sıra u64 @24 | yük uzunluğu u32 @32 (=192) | sayaç u32 @36 | 40..59 sıfır
  yük:  0..15 "SC" alt başlığı (64 alt kanal, 128 bayt CSI) | 16..63 alıcı bilgisi |
        64..191 = 128 bayt CSI: 64 alt kanal × (Q, I) int8 (Espressif sırası)
  64 alt kanalın 0-3 ve 61-63 numaraları boş (koruma), 32 numara DC; dolu olanlar 4..60, DC hariç = 56.

Kullanım (sistem Python'u, yalnız standart kütüphane):
  python csi_selale.py            canlı şelale + ham kayıt (sonuclar/b0/radar/csi_<zaman>.bin)
Tuşlar: V = ekran kaydı başlat/durdur, Boşluk = işaret, Esc = çıkış (akış kapanır, kart yeniden ayar yapar).
"""
import os
import collections
import json
import math
import struct
import subprocess
import sys
import threading
import time
import tkinter as tk
import urllib.request
from datetime import datetime
from pathlib import Path

if sys.stdout:
    sys.stdout.reconfigure(encoding="utf-8")

BURASI = Path(__file__).resolve().parent
KLASOR = BURASI / "kayitlar"
FFMPEG = os.environ.get("FFMPEG", "ffmpeg")
PENCERE_ADI = "CSI Selale"
KAYIT = 252
DOLU = [k for k in range(4, 61) if k != 32]  # 56 alt kanal
SUTUN_HZ = 25  # şelalede saniyede sütun (100 paket/sn -> 4 paketin ortalaması)
SUTUN = 580  # ~23 sn (2 px genişlikle 1160 px)
GEN, YUK = 1280, 720


def _renk(x: float) -> str:
    """0..1 -> koyu laciverten turuncu-sarıya (ısı haritası)."""
    x = max(0.0, min(1.0, x))
    duraklar = [(0.0, (8, 10, 30)), (0.35, (40, 30, 120)), (0.6, (200, 50, 90)),
                (0.8, (255, 140, 30)), (1.0, (255, 240, 150))]
    for (a, ca), (b, cb) in zip(duraklar, duraklar[1:]):
        if x <= b:
            t = (x - a) / (b - a)
            return "#%02x%02x%02x" % tuple(int(ca[i] + (cb[i] - ca[i]) * t) for i in range(3))
    return "#fff096"


LUT = [_renk(i / 255) for i in range(256)]


def renk(x: float) -> str:
    return LUT[max(0, min(255, int(x * 255)))]


class Selale:
    def __init__(self, ip):
        self.url = f"http://{ip}:62587/espectre/v1/csi"
        KLASOR.mkdir(parents=True, exist_ok=True)
        damga = datetime.now().strftime("%Y%m%d_%H%M%S")
        self.ham_yolu = KLASOR / f"csi_{damga}.bin"
        self.zaman_yolu = KLASOR / f"csi_{damga}_zaman.csv"
        self.video_yolu = KLASOR / f"csi_{damga}_ekran.mp4"
        self.kilit = threading.Lock()
        self.sutunlar = collections.deque(maxlen=SUTUN)  # her biri 56 genlik
        self.dalga = collections.deque(maxlen=SUTUN)  # sütun başına değişim ölçüsü
        self.taban = None  # alt kanal başına yavaş ortalama (oda boşken)
        self.paket = 0
        self.durum = "Karta bağlanıyor..."
        self.kapan = threading.Event()
        self.ffmpeg = None
        self.isaret_sn = -9.0

    def akis(self):
        rq = urllib.request.Request(self.url)
        rq.add_header("Origin", "https://espectre.dev")
        try:
            with urllib.request.urlopen(rq, timeout=10) as r, open(self.ham_yolu, "wb") as ham, \
                    open(self.zaman_yolu, "w", encoding="utf-8") as zf:
                zf.write("pc_saat,pc_sn,sira\n")
                t0 = time.monotonic()
                tampon = bytearray()
                biriken = []
                son_sutun = time.monotonic()
                self.durum = ""
                while not self.kapan.is_set():
                    parca = r.read1(65536)
                    if not parca:
                        self.durum = "Akış kapandı"
                        break
                    ham.write(parca)
                    tampon += parca
                    while len(tampon) >= KAYIT:
                        if tampon[:4] != b"ESPR":  # hizayı yeniden bul
                            i = tampon.find(b"ESPR", 1)
                            del tampon[: (i if i > 0 else len(tampon))]
                            continue
                        kayit = bytes(tampon[:KAYIT])
                        del tampon[:KAYIT]
                        sira = struct.unpack_from("<Q", kayit, 24)[0]
                        zf.write(f"{datetime.now().isoformat(timespec='milliseconds')},"
                                 f"{time.monotonic() - t0:.3f},{sira}\n")
                        csi = struct.unpack_from("<128b", kayit, 124)
                        biriken.append([math.hypot(csi[2 * k], csi[2 * k + 1]) for k in DOLU])
                        self.paket += 1
                    if biriken and time.monotonic() - son_sutun >= 1.0 / SUTUN_HZ:
                        n = len(biriken)
                        sutun = [sum(p[i] for p in biriken) / n for i in range(len(DOLU))]
                        biriken.clear()
                        son_sutun = time.monotonic()
                        self.sutun_ekle(sutun)
        except Exception as e:  # noqa: BLE001
            self.durum = f"Akış hatası: {type(e).__name__} {str(e)[:80]}"

    def sutun_ekle(self, sutun):
        if self.taban is None:
            self.taban = list(sutun)
        # değişim: alt kanalların tabana göre ortalama göreli sapması (bizim ölçümüz, ESPectre'nin değil)
        sapma = sum(abs(a - b) / (b + 1.0) for a, b in zip(sutun, self.taban)) / len(sutun)
        self.taban = [0.995 * b + 0.005 * a for a, b in zip(sutun, self.taban)]
        with self.kilit:
            self.sutunlar.append(sutun)
            self.dalga.append(sapma)

    def calistir(self):
        try:
            import ctypes
            ctypes.windll.shcore.SetProcessDpiAwareness(1)
        except Exception:  # noqa: BLE001
            pass
        self.kok = tk.Tk()
        self.kok.title(PENCERE_ADI)
        self.kok.geometry(f"{GEN}x{YUK}+60+60")
        self.kok.resizable(False, False)
        self.tuval = tk.Canvas(self.kok, width=GEN, height=YUK, bg="#0d0f14", highlightthickness=0)
        self.tuval.pack()
        self.resim = tk.PhotoImage(width=SUTUN, height=len(DOLU))
        self.buyuk = None
        self.kok.bind("<Escape>", lambda e: self.kapat())
        self.kok.bind("<space>", lambda e: setattr(self, "isaret_sn", time.monotonic()))
        self.kok.bind("<KeyPress-v>", lambda e: self.kayit_degistir())
        self.kok.bind("<KeyPress-V>", lambda e: self.kayit_degistir())
        self.kok.protocol("WM_DELETE_WINDOW", self.kapat)
        threading.Thread(target=self.akis, daemon=True).start()
        self.ciz()
        self.kok.mainloop()

    def kayit_degistir(self):
        if self.ffmpeg and self.ffmpeg.poll() is None:
            self.ffmpeg.communicate(b"q", timeout=10)
            self.ffmpeg = None
        else:
            self.ffmpeg = subprocess.Popen(
                [FFMPEG, "-y", "-loglevel", "error", "-f", "gdigrab", "-framerate", "30",
                 "-i", f"title={PENCERE_ADI}", "-c:v", "libx264", "-preset", "veryfast", "-crf", "18",
                 "-pix_fmt", "yuv420p", str(self.video_yolu)],
                stdin=subprocess.PIPE, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))

    def kapat(self):
        self.kapan.set()
        if self.ffmpeg and self.ffmpeg.poll() is None:
            try:
                self.ffmpeg.communicate(b"q", timeout=10)
            except Exception:  # noqa: BLE001
                self.ffmpeg.kill()
        self.kok.destroy()

    def ciz(self):
        c = self.tuval
        c.delete("yazi")
        with self.kilit:
            sutunlar = list(self.sutunlar)
            dalga = list(self.dalga)
        x0, y0, w, h = 70, 120, 1160, 448  # şelale alanı (56 satır x 8 px)
        if sutunlar:
            ust = sorted(v for s in sutunlar[-125:] for v in s)[int(0.98 * len(sutunlar[-125:]) * len(DOLU)) - 1] or 1.0
            satirlar = []
            for i in range(len(DOLU) - 1, -1, -1):  # üstte yüksek alt kanal
                renkler = ["#0d0f14"] * (SUTUN - len(sutunlar)) + [renk(s[i] / ust) for s in sutunlar]
                satirlar.append("{" + " ".join(renkler) + "}")
            self.resim.put(" ".join(satirlar), to=(0, 0))
            self.buyuk = self.resim.zoom(2, 8)
            c.delete("selale")
            c.create_image(x0, y0, anchor="nw", image=self.buyuk, tags="selale")
        c.create_text(40, 40, anchor="w", text="Wi-Fi'ın içi: 56 alt kanalın gücü", fill="#e8ecf2",
                      font=("Segoe UI Semibold", 24), tags="yazi")
        c.create_text(40, 76, anchor="w", text="ESP32-S3 · her Wi-Fi paketinde ölçülen ham veri (CSI) · "
                      "soldan sağa son 23 sn", fill="#8b95a7", font=("Segoe UI", 14), tags="yazi")
        su_an = datetime.now()
        c.create_text(GEN - 40, 40, anchor="e", text=su_an.strftime("%H:%M:%S") + f".{su_an.microsecond // 100000}",
                      fill="#e8ecf2", font=("Consolas", 26, "bold"), tags="yazi")
        c.create_text(GEN - 40, 76, anchor="e", text=f"{self.paket:,} paket".replace(",", "."),
                      fill="#8b95a7", font=("Segoe UI", 13), tags="yazi")
        c.create_text(x0 - 12, y0 + 6, anchor="e", text="+28", fill="#8b95a7", font=("Segoe UI", 11), tags="yazi")
        c.create_text(x0 - 12, y0 + h - 6, anchor="e", text="-28", fill="#8b95a7", font=("Segoe UI", 11), tags="yazi")
        # alt: değişim ölçüsü (bizim, ham veriden)
        gy0, gy1 = 600, 690
        c.create_text(x0, gy0 - 14, anchor="w", text="Ham veride dalgalanma (bizim ölçümümüz)",
                      fill="#8b95a7", font=("Segoe UI", 12), tags="yazi")
        if len(dalga) >= 2:
            tepe = max(max(dalga), 0.05)
            n0 = SUTUN - len(dalga)
            pts = []
            for j, v in enumerate(dalga):
                pts += [x0 + (n0 + j) * w / SUTUN, gy1 - v / tepe * (gy1 - gy0)]
            c.create_line(*pts, fill="#ff8a1f", width=2, tags="yazi")
        if self.durum:
            c.create_text(GEN / 2, y0 + h / 2, text=self.durum, fill="#e8ecf2", font=("Segoe UI", 20), tags="yazi")
        if self.ffmpeg and self.ffmpeg.poll() is None:
            c.create_text(GEN - 40, YUK - 12, anchor="e", text="● kayıt", fill="#ff3b30", font=("Segoe UI", 11),
                          tags="yazi")
        if time.monotonic() - self.isaret_sn < 0.5:
            c.create_rectangle(0, 0, GEN, YUK, outline="#ffffff", width=14, tags="yazi")
        self.kok.after(100, self.ciz)


if __name__ == "__main__":
    ip = sys.argv[1] if len(sys.argv) > 1 else json.loads((BURASI / "cihaz.json").read_text(encoding="utf-8"))["ip"]
    Selale(ip).calistir()
