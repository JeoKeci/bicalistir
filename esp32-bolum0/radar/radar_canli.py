"""Wi-Fi radarı canlı ekranı ve kaydı (ESPectre native, Direct HTTP).

Karttan gelen hareket olaylarını (SSE: GET /espectre/v1/events) canlı grafikte gösterir ve her olayı
CSV'ye yazar. Dış internet ayrıca yoklanır; kablo çekilince ekranda "YOK" görünür.
Ağ adı, şifre ve kartın adresi ekranda gösterilmez.

Kullanım (sistem Python'u, yalnız standart kütüphane):
  python radar_canli.py                 cihaz.json'daki IP'ye bağlanır
  python radar_canli.py --kaydet        ayrıca pencereyi ffmpeg ile videoya kaydeder (pencere kapanınca biter)
Tuşlar: V = ekran kaydını başlat/durdur, Boşluk = CSV'ye işaret, K = yeniden kalibrasyon, Esc = çıkış.

Kaynak: ESPectre Direct HTTP API (docs/API.md): taban http://<ip>:62587/espectre/v1,
olay akışı /events ("motion": timestamp_ms, state, score), eşik /sensing'de.
"""
import os
import argparse
import collections
import csv
import json
import socket
import ssl
import subprocess
import sys
import threading
import time
import tkinter as tk
import urllib.error
import urllib.request
from datetime import datetime
from pathlib import Path

if sys.stdout:  # pythonw ile konsol yok
    sys.stdout.reconfigure(encoding="utf-8")

BURASI = Path(__file__).resolve().parent
KAYIT_KLASORU = BURASI / "kayitlar"
FFMPEG = os.environ.get("FFMPEG", "ffmpeg")
PENCERE_ADI = "WiFi Radari"  # ffmpeg gdigrab başlığı ASCII olsun
PORT = 62587
GENISLIK, YUKSEKLIK = 1280, 720
PENCERE_SN = 30.0
TLS = ssl.create_default_context()

RENK = {
    "zemin": "#0d0f14",
    "panel": "#151922",
    "izgara": "#232a36",
    "yazi": "#e8ecf2",
    "soluk": "#8b95a7",
    "cizgi": "#ff8a1f",
    "esik": "#c9d1dd",
    "sakin": "#2fbf71",
    "hareket": "#ff3b30",
}


class Durum:
    def __init__(self):
        self.kilit = threading.Lock()
        self.olaylar = collections.deque(maxlen=2000)  # (pc_sn, skor, durum)
        self.esik = None
        self.kalibrasyon = None
        self.hazir = None
        self.bagli = False
        self.internet = None
        self.mesaj = "Karta bağlanıyor..."
        self.son_olay_sn = 0.0
        self.isaret_sn = -99.0


def istek(taban, yol, yontem="GET", govde=None, origin=None, zaman_asimi=5):
    veri = json.dumps(govde).encode() if govde is not None else None
    rq = urllib.request.Request(taban + yol, data=veri, method=yontem)
    if veri is not None:
        rq.add_header("Content-Type", "application/json")
    if origin:
        rq.add_header("Origin", origin)
    return urllib.request.urlopen(rq, timeout=zaman_asimi)


class Radar:
    def __init__(self, ip, kaydet):
        self.taban = f"http://{ip}:{PORT}/espectre/v1"
        # Kart Origin başlığı istiyor ("Origin required"); ESPectre'nin kendi izleme sayfasının kökeni:
        self.origin = "https://espectre.dev"
        self.d = Durum()
        self.kapan = threading.Event()
        KAYIT_KLASORU.mkdir(parents=True, exist_ok=True)
        damga = datetime.now().strftime("%Y%m%d_%H%M%S")
        self.csv_yolu = KAYIT_KLASORU / f"radar_{damga}.csv"
        self.olay_yolu = KAYIT_KLASORU / f"radar_{damga}_olaylar.txt"
        self.csv_dosya = open(self.csv_yolu, "w", newline="", encoding="utf-8")
        self.csv = csv.writer(self.csv_dosya)
        self.csv.writerow(["pc_saat", "pc_sn", "cihaz_ms", "durum", "skor", "esik", "internet", "not"])
        self.olay_dosya = open(self.olay_yolu, "w", encoding="utf-8")
        self.t0 = time.monotonic()
        self.video_yolu = KAYIT_KLASORU / f"radar_{damga}_ekran.mp4"
        self.kaydet_basta = kaydet
        self.ffmpeg = None

    # ---- kayıt -------------------------------------------------------------
    def yaz(self, cihaz_ms, durum, skor, not_=""):
        simdi = time.monotonic() - self.t0
        self.csv.writerow([
            datetime.now().isoformat(timespec="milliseconds"), f"{simdi:.3f}", cihaz_ms, durum,
            f"{skor:.6f}" if isinstance(skor, (int, float)) else skor,
            "" if self.d.esik is None else self.d.esik,
            {True: 1, False: 0, None: ""}[self.d.internet], not_,
        ])
        self.csv_dosya.flush()

    def olay_yaz(self, metin):
        self.olay_dosya.write(f"{datetime.now().isoformat(timespec='milliseconds')} {metin}\n")
        self.olay_dosya.flush()

    # ---- ağ ----------------------------------------------------------------
    def sensing_oku(self):
        try:
            with istek(self.taban, "/sensing", origin=self.origin) as r:
                s = json.load(r)
            with self.d.kilit:
                self.d.esik = s.get("threshold")
                self.d.kalibrasyon = s.get("calibrating")
                self.d.hazir = s.get("ready")
            alanlar = {k: s.get(k) for k in ("enabled", "ready", "calibrating", "mode", "detector",
                                              "threshold", "motion_on_hits", "motion_off_hits",
                                              "traffic_generator_mode", "csi_target_pps")}
            self.olay_yaz("sensing " + json.dumps(alanlar, ensure_ascii=False))
        except Exception as e:  # noqa: BLE001
            self.olay_yaz(f"sensing okunamadı: {e}")

    def akis(self):
        while not self.kapan.is_set():
            try:
                self.sensing_oku()
                rq = urllib.request.Request(self.taban + "/events")
                rq.add_header("Accept", "text/event-stream")
                if self.origin:
                    rq.add_header("Origin", self.origin)
                with urllib.request.urlopen(rq, timeout=15) as r:
                    with self.d.kilit:
                        self.d.bagli, self.d.mesaj = True, ""
                    self.olay_yaz("akış açıldı")
                    olay_adi, veri = None, []
                    for ham in r:
                        if self.kapan.is_set():
                            return
                        satir = ham.decode("utf-8", "replace").rstrip("\r\n")
                        if not satir:
                            if veri:
                                self.isle(olay_adi or "message", "\n".join(veri))
                            olay_adi, veri = None, []
                        elif satir.startswith(":"):
                            continue  # kalp atışı
                        elif satir.startswith("event:"):
                            olay_adi = satir[6:].strip()
                        elif satir.startswith("data:"):
                            veri.append(satir[5:].strip())
            except urllib.error.HTTPError as e:
                self.kopuk(f"HTTP {e.code}")
            except Exception as e:  # noqa: BLE001
                self.kopuk(type(e).__name__)
            self.kapan.wait(2.0)

    def kopuk(self, neden):
        with self.d.kilit:
            self.d.bagli = False
            self.d.mesaj = f"Karta bağlanılamıyor ({neden}); yeniden deneniyor"
        self.olay_yaz(f"akış koptu: {neden}")

    def isle(self, ad, veri):
        try:
            j = json.loads(veri)
        except json.JSONDecodeError:
            return
        if ad == "motion":
            skor = float(j.get("score", 0.0))
            durum = j.get("state", "")
            with self.d.kilit:
                self.d.olaylar.append((time.monotonic() - self.t0, skor, durum))
                self.d.son_olay_sn = time.monotonic()
            self.yaz(j.get("timestamp_ms", ""), durum, skor)
        elif ad == "sensing":
            with self.d.kilit:
                self.d.esik = j.get("threshold", self.d.esik)
                self.d.kalibrasyon = j.get("calibrating", self.d.kalibrasyon)
                self.d.hazir = j.get("ready", self.d.hazir)
            self.olay_yaz("sensing olayı " + json.dumps(
                {k: j.get(k) for k in ("ready", "calibrating", "threshold", "detector")}, ensure_ascii=False))
        elif ad in ("fault", "health"):
            self.olay_yaz(f"{ad} " + json.dumps(j, ensure_ascii=False)[:300])
        else:
            self.olay_yaz(ad)  # wifi/device olaylarının içeriği yazılmaz (ağ adı geçebilir)

    @staticmethod
    def internet_var() -> bool:
        """Gerçek internet: Cloudflare'e doğrulanmış TLS + /cdn-cgi/trace yanıtı.
        Yalnız TCP bağlantısı yetmez: kablo çekikken modem ya da bilgisayardaki güvenlik yazılımı
        bağlantıyı kendisi kabul edebiliyor (9 Aralık 2026'da yaşandı: rozet hep VAR kaldı)."""
        istek_metni = b"GET /cdn-cgi/trace HTTP/1.1\r\nHost: one.one.one.one\r\nConnection: close\r\n\r\n"
        for ip in ("1.1.1.1", "1.0.0.1"):
            try:
                with socket.create_connection((ip, 443), timeout=3) as ham:
                    with TLS.wrap_socket(ham, server_hostname="one.one.one.one") as t:
                        t.settimeout(3)
                        t.sendall(istek_metni)
                        yanit = b""
                        while len(yanit) < 4096:
                            parca = t.recv(4096)
                            if not parca:
                                break
                            yanit += parca
                        if yanit.startswith(b"HTTP/1.1 200") and b"fl=" in yanit:
                            return True
            except (OSError, ssl.SSLError):
                pass
        return False

    def internet_yokla(self):
        while not self.kapan.is_set():
            ok = self.internet_var()
            with self.d.kilit:
                onceki, self.d.internet = self.d.internet, ok
            if onceki is not ok:
                self.olay_yaz(f"dış internet {'VAR' if ok else 'YOK'}")
                self.yaz("", "", "", f"internet_{'var' if ok else 'yok'}")
            self.kapan.wait(2.0)

    def kalibre_et(self):
        def is_():
            try:
                with istek(self.taban, "/sensing/calibrations", "POST", origin=self.origin) as r:
                    self.olay_yaz(f"kalibrasyon istendi: HTTP {r.status}")
            except urllib.error.HTTPError as e:
                self.olay_yaz(f"kalibrasyon: HTTP {e.code}")
            except Exception as e:  # noqa: BLE001
                self.olay_yaz(f"kalibrasyon hatası: {e}")
        threading.Thread(target=is_, daemon=True).start()

    # ---- ekran -------------------------------------------------------------
    def calistir(self):
        try:
            import ctypes
            ctypes.windll.shcore.SetProcessDpiAwareness(1)
        except Exception:  # noqa: BLE001
            pass
        self.kok = tk.Tk()
        self.kok.title(PENCERE_ADI)
        self.kok.geometry(f"{GENISLIK}x{YUKSEKLIK}+40+40")
        self.kok.configure(bg=RENK["zemin"])
        self.kok.resizable(False, False)
        self.tuval = tk.Canvas(self.kok, width=GENISLIK, height=YUKSEKLIK, bg=RENK["zemin"],
                               highlightthickness=0)
        self.tuval.pack()
        self.kok.bind("<space>", lambda e: self.isaret())
        self.kok.bind("<KeyPress-k>", lambda e: self.kalibre_et())
        self.kok.bind("<KeyPress-K>", lambda e: self.kalibre_et())
        self.kok.bind("<Escape>", lambda e: self.kapat())
        self.kok.bind("<KeyPress-v>", lambda e: self.kayit_degistir())
        self.kok.bind("<KeyPress-V>", lambda e: self.kayit_degistir())
        self.kok.protocol("WM_DELETE_WINDOW", self.kapat)
        threading.Thread(target=self.akis, daemon=True).start()
        threading.Thread(target=self.internet_yokla, daemon=True).start()
        if self.kaydet_basta:
            self.kok.after(1500, self.kaydi_baslat)
        self.ciz()
        self.kok.mainloop()

    def isaret(self):
        with self.d.kilit:
            self.d.isaret_sn = time.monotonic()
        self.yaz("", "", "", "isaret")
        self.olay_yaz("işaret (boşluk tuşu)")

    def kaydi_baslat(self):
        self.kayit_no = getattr(self, "kayit_no", 0) + 1
        yol = self.video_yolu.with_name(self.video_yolu.stem + f"_{self.kayit_no}.mp4")
        self.ffmpeg = subprocess.Popen(
            [FFMPEG, "-y", "-loglevel", "error", "-f", "gdigrab", "-framerate", "30",
             "-i", f"title={PENCERE_ADI}", "-c:v", "libx264", "-preset", "veryfast", "-crf", "18",
             "-pix_fmt", "yuv420p", str(yol)],
            stdin=subprocess.PIPE, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        self.yaz("", "", "", f"ekran_kaydi_basladi_{self.kayit_no}")
        self.olay_yaz(f"ekran kaydı başladı: {yol.name}")

    def kaydi_durdur(self):
        if self.ffmpeg and self.ffmpeg.poll() is None:
            try:
                self.ffmpeg.communicate(b"q", timeout=10)
            except Exception:  # noqa: BLE001
                self.ffmpeg.kill()
            self.yaz("", "", "", f"ekran_kaydi_bitti_{self.kayit_no}")
            self.olay_yaz("ekran kaydı bitti")
        self.ffmpeg = None

    def kayit_degistir(self):
        if self.ffmpeg and self.ffmpeg.poll() is None:
            self.kaydi_durdur()
        else:
            self.kaydi_baslat()

    def kapat(self):
        self.kapan.set()
        self.kaydi_durdur()
        self.csv_dosya.close()
        self.olay_dosya.close()
        self.kok.destroy()

    def ciz(self):
        c = self.tuval
        c.delete("all")
        with self.d.kilit:
            olaylar = list(self.d.olaylar)
            esik, kal, bagli, internet = self.d.esik, self.d.kalibrasyon, self.d.bagli, self.d.internet
            mesaj, isaret_sn = self.d.mesaj, self.d.isaret_sn
        simdi = time.monotonic() - self.t0
        son_durum = olaylar[-1][2] if olaylar else ""
        son_skor = olaylar[-1][1] if olaylar else None
        hareket = son_durum == "motion"

        # Başlık satırı
        c.create_text(40, 38, anchor="w", text="Wi-Fi Radarı", fill=RENK["yazi"], font=("Segoe UI Semibold", 26))
        c.create_text(40, 72, anchor="w", text="ESP32-S3 · ESPectre · kamera yok, yalnız Wi-Fi dalgası",
                      fill=RENK["soluk"], font=("Segoe UI", 15))
        # Saat: telefon çekimini bu pencereyle eşlemek için (çekim başında ekranı 1-2 sn çek)
        su_an = datetime.now()
        c.create_text(770, 52, text=su_an.strftime("%H:%M:%S") + f".{su_an.microsecond // 100000}",
                      fill=RENK["yazi"], font=("Consolas", 30, "bold"))
        # Dış internet rozeti
        if internet is None:
            r_metin, r_renk = "Dış internet: ?", RENK["soluk"]
        elif internet:
            r_metin, r_renk = "Dış internet: VAR", RENK["sakin"]
        else:
            r_metin, r_renk = "Dış internet: YOK", RENK["hareket"]
        c.create_rectangle(GENISLIK - 330, 22, GENISLIK - 40, 82, fill=RENK["panel"], outline=r_renk, width=2)
        c.create_text(GENISLIK - 185, 52, text=r_metin, fill=r_renk, font=("Segoe UI Semibold", 18))

        # Durum bandı
        if not bagli:
            b_metin, b_renk = mesaj or "Karta bağlanıyor...", RENK["soluk"]
        elif kal:
            b_metin, b_renk = "KALİBRASYON · odada kıpırdama", RENK["esik"]
        elif hareket:
            b_metin, b_renk = "HAREKET VAR", RENK["hareket"]
        else:
            b_metin, b_renk = "SAKİN", RENK["sakin"]
        c.create_rectangle(40, 104, GENISLIK - 40, 196, fill=RENK["panel"], outline="")
        c.create_rectangle(40, 104, 52, 196, fill=b_renk, outline="")
        c.create_text(78, 150, anchor="w", text=b_metin, fill=b_renk, font=("Segoe UI Black", 40))
        if son_skor is not None:
            c.create_text(GENISLIK - 64, 150, anchor="e", text=f"skor {son_skor:.3f}",
                          fill=RENK["yazi"], font=("Consolas", 24))

        # Grafik
        x0, y0, x1, y1 = 90, 230, GENISLIK - 40, YUKSEKLIK - 60
        c.create_rectangle(x0, y0, x1, y1, outline=RENK["izgara"])
        gorunen = [(t, s) for t, s, _ in olaylar if t >= simdi - PENCERE_SN]
        tepe = max([s for _, s in gorunen] + [(esik or 0) * 2.2, 0.02])
        tepe *= 1.12

        def X(t):
            return x1 - (simdi - t) / PENCERE_SN * (x1 - x0)

        def Y(s):
            return y1 - min(s, tepe) / tepe * (y1 - y0)

        for i in range(1, 6):  # zaman ızgarası, 5 sn arayla
            xx = x1 - i * (x1 - x0) / 6
            c.create_line(xx, y0, xx, y1, fill=RENK["izgara"])
            c.create_text(xx, y1 + 18, text=f"-{i * 5} sn", fill=RENK["soluk"], font=("Segoe UI", 12))
        c.create_text(x1, y1 + 18, anchor="e", text="şimdi", fill=RENK["soluk"], font=("Segoe UI", 12))
        c.create_text(x0 - 12, y0, anchor="e", text=f"{tepe:.2f}", fill=RENK["soluk"], font=("Segoe UI", 12))
        c.create_text(x0 - 12, y1, anchor="e", text="0", fill=RENK["soluk"], font=("Segoe UI", 12))
        if esik:
            ye = Y(esik)
            c.create_line(x0, ye, x1, ye, fill=RENK["esik"], dash=(8, 6), width=2)
            c.create_text(x0 + 8, ye - 12, anchor="w", text=f"eşik {esik:.3f}", fill=RENK["esik"],
                          font=("Segoe UI", 13))
        if len(gorunen) >= 2:
            noktalar = []
            for t, s in gorunen:
                noktalar += [X(t), Y(s)]
            c.create_line(*noktalar, fill=RENK["cizgi"], width=3, smooth=False)
        if self.ffmpeg and self.ffmpeg.poll() is None:
            c.create_text(GENISLIK - 40, YUKSEKLIK - 14, anchor="e", text="● kayıt", fill=RENK["hareket"],
                          font=("Segoe UI", 11))
        if isaret_sn > 0 and time.monotonic() - isaret_sn < 0.5:
            c.create_rectangle(0, 0, GENISLIK, YUKSEKLIK, outline="#ffffff", width=14)
        self.kok.after(50, self.ciz)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--ip")
    ap.add_argument("--kaydet", action="store_true")
    a = ap.parse_args()
    ip = a.ip or json.loads((BURASI / "cihaz.json").read_text(encoding="utf-8"))["ip"]
    r = Radar(ip, a.kaydet)
    if sys.stdout:
        print(f"CSV: {r.csv_yolu}")
    r.calistir()
