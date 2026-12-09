"""ESPectre (native) kartına Wi-Fi bilgisini Improv Serial ile verir.

Ağ adı ve şifre ekrana yazılmaz, hiçbir dosyaya kaydedilmez; yalnız seri kablodan karta gider.
Kart bağlandıktan sonra yalnız kartın yerel IP adresi cihaz.json'a yazılır.

Bağlantı: ESPectre'nin ESP32-S3 sürümü konsolu kartın kendi USB'sinden (USB-OTG yazan giriş,
Windows'ta "USB JTAG/serial debug unit") veriyor; USB-UART girişinden Improv cevap vermez.

Kullanım (ESP-IDF'in Python'uyla; pyserial orada kurulu):
  python improv_wifi.py COM5 --durum [--yeniden]  Improv durumunu ve kartın kaydını gösterir
  python improv_wifi.py COM5                      ağ adını ve şifreyi gizli sorar, karta gönderir, IP'yi yazar

Improv Serial protokolü: https://www.improv-wifi.com/serial/
"""
import argparse
import getpass
import json
import re
import sys
import time
from pathlib import Path

import serial

sys.stdout.reconfigure(encoding="utf-8")

BASLIK = b"IMPROV"
SURUM = 1
TIP_DURUM, TIP_HATA, TIP_RPC, TIP_SONUC = 0x01, 0x02, 0x03, 0x04
RPC_WIFI, RPC_DURUM_SOR, RPC_CIHAZ_BILGI = 0x01, 0x02, 0x03

DURUMLAR = {
    0x01: "yetki bekliyor",
    0x02: "hazır, Wi-Fi bilgisi bekliyor",
    0x03: "ağa bağlanıyor",
    0x04: "bağlandı",
}
HATALAR = {
    0x00: None,
    0x01: "geçersiz paket",
    0x02: "bilinmeyen komut",
    0x03: "ağa bağlanamadı (ad ya da şifre yanlış olabilir; ağ 2,4 GHz olmalı)",
    0x04: "yetki yok",
    0xFF: "bilinmeyen hata",
}

BURASI = Path(__file__).resolve().parent


def paket(tip: int, veri: bytes) -> bytes:
    govde = BASLIK + bytes([SURUM, tip, len(veri)]) + veri
    return govde + bytes([sum(govde) & 0xFF, 0x0A])


def rpc(komut: int, veri: bytes = b"") -> bytes:
    return paket(TIP_RPC, bytes([komut, len(veri)]) + veri)


def sonuc_metinleri(veri: bytes) -> tuple[int, list[str]]:
    """RPC sonucu: [komut, toplam_uzunluk, (uzunluk, metin)*]."""
    komut = veri[0]
    metinler, i = [], 2
    while i < len(veri):
        n = veri[i]
        metinler.append(veri[i + 1 : i + 1 + n].decode("utf-8", "replace"))
        i += 1 + n
    return komut, metinler


class Okuyucu:
    """Seri akıştan Improv paketlerini ayıklar; aradaki metni (kayıt satırları) ayrıca toplar."""

    def __init__(self, ser: serial.Serial):
        self.ser = ser
        self.tampon = bytearray()
        self.metin = bytearray()

    def oku(self, sure: float, dur=None) -> list[tuple[int, bytes]]:
        bitis = time.monotonic() + sure
        paketler = []
        while time.monotonic() < bitis:
            parca = self.ser.read(self.ser.in_waiting or 1)
            if parca:
                self.tampon += parca
                paketler += self._ayikla()
                if dur and any(dur(t, v) for t, v in paketler):
                    break
        return paketler

    def _ayikla(self) -> list[tuple[int, bytes]]:
        cikan = []
        while True:
            i = self.tampon.find(BASLIK)
            if i < 0:
                sakla = len(BASLIK) - 1  # bölünmüş başlık için sonu tut
                if len(self.tampon) > sakla:
                    self.metin += self.tampon[:-sakla]
                    del self.tampon[:-sakla]
                return cikan
            self.metin += self.tampon[:i]
            del self.tampon[:i]
            if len(self.tampon) < 9:
                return cikan
            surum, tip, uz = self.tampon[6], self.tampon[7], self.tampon[8]
            if len(self.tampon) < 10 + uz:
                return cikan
            veri = bytes(self.tampon[9 : 9 + uz])
            if surum == SURUM and (sum(self.tampon[: 9 + uz]) & 0xFF) == self.tampon[9 + uz]:
                cikan.append((tip, veri))
                del self.tampon[: 10 + uz]
            else:
                self.metin += self.tampon[:1]
                del self.tampon[:1]

    def satirlar(self) -> list[str]:
        s = self.metin.decode("utf-8", "replace").replace("\r", "")
        self.metin.clear()
        return [x for x in s.split("\n") if x.strip()]


def ac(port: str) -> serial.Serial:
    ser = serial.Serial()
    ser.port, ser.baudrate, ser.timeout = port, 115200, 0.05
    ser.dtr = False  # IO0 yüksek kalsın: normal açılış
    ser.rts = False
    ser.open()
    return ser


def anlat(paketler: list[tuple[int, bytes]]) -> None:
    for tip, veri in paketler:
        if tip == TIP_DURUM and veri:
            print(f"  Improv durumu: {DURUMLAR.get(veri[0], hex(veri[0]))}")
        elif tip == TIP_HATA and veri and veri[0]:
            print(f"  Improv hatası: {HATALAR.get(veri[0], hex(veri[0]))}")
        elif tip == TIP_SONUC and veri:
            komut, metinler = sonuc_metinleri(veri)
            if komut == RPC_CIHAZ_BILGI:
                print("  Cihaz bilgisi: " + " · ".join(metinler))
            else:
                ip = re.search(r"(\d{1,3}(?:\.\d{1,3}){3})", " ".join(metinler))
                if ip:
                    ip_kaydet(ip.group(1))
                    print(f"  Kartın yerel adresi: {ip.group(1)} (cihaz.json'a yazdım)")
                else:
                    print(f"  Sonuç (komut {komut}): {len(metinler)} metin, IP yok")


def ip_kaydet(ip: str) -> None:
    kayit = {"ip": ip, "port": 62587, "kayit": time.strftime("%Y-%m-%d %H:%M:%S")}
    (BURASI / "cihaz.json").write_text(json.dumps(kayit, ensure_ascii=False, indent=1), encoding="utf-8")


def yeniden_baslat(ser: serial.Serial) -> None:
    """RTS ile yeniden başlatır. Windows'un usbser.sys sürücüsü yalnız RTS değişince denetim
    isteğini göndermediği için DTR aynı değerle yeniden yazılır (esptool da böyle yapar)."""
    ser.rts = True
    ser.dtr = ser.dtr
    time.sleep(0.15)
    ser.rts = False
    ser.dtr = ser.dtr


def durum(port: str, yeniden: bool) -> None:
    ser = ac(port)
    if yeniden:
        yeniden_baslat(ser)
        ser.close()  # USB-Serial/JTAG yeniden başlayınca USB bağlantısı kopup geri gelir
        for _ in range(40):
            time.sleep(0.25)
            try:
                ser = ac(port)
                break
            except serial.SerialException:
                continue
    with ser:
        oku = Okuyucu(ser)
        oku.oku(6.0 if yeniden else 1.0)
        print("--- Kartın kaydı (son 40 satır) ---")
        for satir in oku.satirlar()[-40:]:
            print("  " + satir[:160])
        ser.write(rpc(RPC_DURUM_SOR))
        ser.write(rpc(RPC_CIHAZ_BILGI))
        print("--- Improv ---")
        anlat(oku.oku(3.0))
        oku.satirlar()


TESHIS = [  # ESP-IDF Wi-Fi kopma nedenleri -> kullanıcıya ipucu
    (("NO_AP_FOUND_W_COMPATIBLE", "AUTHMODE_THRESHOLD", "reason=210", "reason=211", "reason: 210", "reason: 211"),
     "Modemin güvenlik ayarı kartla uyumsuz görünüyor (ör. yalnız WPA3)."),
    (("NO_AP_FOUND", "reason=201", "reason: 201", "reason 201"),
     "Ağ bulunamadı: ağ adı yanlış yazılmış olabilir ya da ağ yalnız 5 GHz."),
    (("HANDSHAKE", "AUTH_FAIL", "MIC_FAILURE", "reason=15", "reason=202", "reason=204", "reason: 15",
      "reason: 202", "reason: 204", "reason 15", "reason 202", "reason 204", "wrong password"),
     "Şifre yanlış görünüyor."),
]
ANAHTAR = ("reason", "fail", "error", "disconnect", "timeout", "auth", "no_ap", "handshake", "wrong", "denied")


def gizli_iki_kez(soru: str) -> str:
    while True:
        a = getpass.getpass(f"{soru}: ")
        b = getpass.getpass(f"{soru} (tekrar): ")
        if a == b:
            return a
        print("  İkisi aynı değil; bir daha yaz.")


def kur(port: str) -> int:
    print("Wi-Fi ağ adını ve şifresini yaz. Yazdıkların ekranda görünmez; bu normal.")
    print("Yanlış yazmaya karşı her birini iki kez soruyorum. Büyük-küçük harf ve boşluk önemli.")
    ssid = gizli_iki_kez("Ağ adı (SSID)").strip()
    if not ssid:
        print("Ağ adı boş; çıkıyorum.")
        return 1
    sifre = gizli_iki_kez("Şifre")
    print(f"  Ağ adı {len(ssid)} karakter, şifre {len(sifre)} karakter.")
    a, s = ssid.encode("utf-8"), sifre.encode("utf-8")
    if len(a) > 32 or len(s) > 64:
        print("Ağ adı en çok 32, şifre en çok 64 bayt olabilir.")
        return 1
    gizle = [x for x in (ssid, sifre) if x]
    with ac(port) as ser:
        oku = Okuyucu(ser)
        ser.write(rpc(RPC_DURUM_SOR))
        oku.oku(1.5)
        oku.satirlar()  # eski kayıtları at
        print("Karta gönderiyorum, bağlanmasını bekliyorum (en çok 90 sn)...")
        ser.write(rpc(RPC_WIFI, bytes([len(a)]) + a + bytes([len(s)]) + s))
        del a, s
        baglaniyordu = {"evet": False}

        def bitti(t, v):
            if t == TIP_DURUM and v:
                if v[0] == 0x03:
                    baglaniyordu["evet"] = True
                elif v[0] == 0x02 and baglaniyordu["evet"]:
                    return True  # bağlanmayı denedi, olmadı, yeniden bilgi bekliyor
            return (t == TIP_SONUC and v and v[0] == RPC_WIFI) or (t == TIP_HATA and v and v[0] != 0)

        baslangic = time.monotonic()
        paketler = oku.oku(90.0, dur=bitti)
        sure = time.monotonic() - baslangic
        kayit = oku.satirlar()
    del ssid, sifre
    for tip, veri in paketler:
        if tip == TIP_SONUC and veri and veri[0] == RPC_WIFI:
            _, metinler = sonuc_metinleri(veri)
            ip = re.search(r"(\d{1,3}(?:\.\d{1,3}){3})", " ".join(metinler))
            if not ip:
                print("Bağlandı, ama kartın verdiği adreste IP bulamadım.")
                return 3
            ip_kaydet(ip.group(1))
            print(f"Tamam: kart {sure:.0f} sn'de ağa bağlandı. Yerel adresi {ip.group(1)} (cihaz.json'a yazdım).")
            return 0
    hata = [v[0] for t, v in paketler if t == TIP_HATA and v and v[0]]
    son = [DURUMLAR.get(v[0]) for t, v in paketler if t == TIP_DURUM and v]
    print(f"Olmadı ({sure:.0f} sn). " + ("Improv hatası: " + (HATALAR.get(hata[-1]) or hex(hata[-1])) if hata
                                        else "Son durum: " + (son[-1] if son else "cevap yok")))
    # Teşhis: kartın kaydından yalnız ilgili satırlar; ağ adı ve şifre maskelenir.
    ham = "\n".join(kayit)
    for isaretler, ipucu in TESHIS:
        if any(i.lower() in ham.lower() for i in isaretler):
            print("Olası neden: " + ipucu)
            break
    secili = [x for x in kayit if any(k in x.lower() for k in ANAHTAR)][-12:]
    if secili:
        print("Kartın kaydından ilgili satırlar (ağ adı ve şifre gizlendi):")
        for x in secili:
            for g in gizle:
                x = x.replace(g, "<gizli>")
            x = re.sub(r"([0-9a-fA-F]{2}:){5}[0-9a-fA-F]{2}", "<mac>", x)
            print("  " + x[:160])
    return 2 if hata else 4


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("port")
    ap.add_argument("--durum", action="store_true")
    ap.add_argument("--yeniden", action="store_true", help="--durum ile: önce kartı yeniden başlat")
    a = ap.parse_args()
    if a.durum:
        durum(a.port, a.yeniden)
    else:
        sys.exit(kur(a.port))
