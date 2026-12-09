"""0 TL Yerel Dikey Video Üreticisi (1080x1920, 30fps, FFmpeg + Pillow).

Kiralık VPS olmadan, kendi bilgisayarınızda:
  1) Ses kaynağını alır (yerel klonlanmış WAV, kendi mikrofon kaydınız veya ücretsiz edge-tts)
  2) Gerçek ses dalga enerjisini analiz eder (ekrandaki çubuklar canlı konuşmaya göre hareket eder)
  3) Modern karanlık-editoryal dikey (9:16) animasyonlu kartlar, ilerleme çubuğu ve zamanlı altyazılarla
     doğrudan FFmpeg'e aktararak saniyeler içinde MP4 üretir.

Kullanım:
  python video_uret.py --haber ornek_haber.json --wav ses.wav --cikti out/duyuru.mp4
  python video_uret.py --haber ornek_haber.json --motor edge --cikti out/duyuru.mp4
"""
from __future__ import annotations

import argparse
import json
import math
import os
import shutil
import subprocess
import sys
import time
import wave
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

W, H = 1080, 1920
FPS = 30

# Renk paleti (yüksek kontrast editoryal karanlık tema)
BG_TOP = (12, 16, 28)
BG_BOT = (20, 28, 48)
CARD_BG = (24, 34, 58)
CARD_BORDER = (56, 78, 122)
ACCENT = (56, 189, 248)       # Açık camgöbeği
ACCENT_GREEN = (34, 197, 94)  # 0 TL vurgusu
TEXT_MAIN = (248, 250, 252)
TEXT_MUTED = (148, 163, 184)
CAPTION_BG = (10, 14, 24)


def font_bul(boyut: int, kalin: bool = False) -> ImageFont.FreeTypeFont:
    adaylar = (
        [
            r"C:\Windows\Fonts\segoeuib.ttf",
            r"C:\Windows\Fonts\arialbd.ttf",
            "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        ]
        if kalin
        else [
            r"C:\Windows\Fonts\segoeui.ttf",
            r"C:\Windows\Fonts\arial.ttf",
            "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        ]
    )
    for yol in adaylar:
        if os.path.exists(yol):
            return ImageFont.truetype(yol, boyut)
    return ImageFont.load_default()


def ffmpeg_bul(ozel: str = "") -> str:
    if ozel and os.path.exists(ozel):
        return ozel
    bulunan = shutil.which("ffmpeg")
    if bulunan:
        return bulunan
    raise SystemExit("FFmpeg bulunamadı. PATH'e ekleyin veya --ffmpeg ile yolunu verin.")


def wav_analiz(wav_yolu: Path, fps: int = FPS) -> tuple[float, list[float]]:
    """WAV süresini ve kare başına normalize RMS ses enerjisini (0.0-1.0) çıkarır."""
    with wave.open(str(wav_yolu), "rb") as wf:
        ch = wf.getnchannels()
        sw = wf.getsampwidth()
        sr = wf.getframerate()
        nframes = wf.getnframes()
        raw = wf.readframes(nframes)

    sure = nframes / float(sr)
    toplam_kare = max(1, int(math.ceil(sure * fps)))

    if sw != 2:
        # 16-bit PCM değilse FFmpeg ile geçici 16-bit mono WAV'a çevrilmesi gerekir
        return sure, [0.35] * toplam_kare

    import array
    ornekler = array.array("h")
    ornekler.frombytes(raw)
    if ch > 1:
        ornekler = ornekler[::ch]

    kare_ornek = max(1, sr // fps)
    enerjiler = []
    for i in range(toplam_kare):
        bas = i * kare_ornek
        bit = min(len(ornekler), bas + kare_ornek)
        if bas >= bit:
            enerjiler.append(0.0)
            continue
        dilim = ornekler[bas:bit]
        # Hız için her 8. örnekten RMS hesapla
        alt = dilim[::8] or dilim
        rms = math.sqrt(sum(x * x for x in alt) / len(alt)) / 32768.0
        enerjiler.append(rms)

    tepe = max(enerjiler) if enerjiler else 1.0
    if tepe < 1e-5:
        tepe = 1.0
    # Yumuşatma (smoothing)
    norm = [min(1.0, (e / tepe) ** 0.7) for e in enerjiler]
    yumusak = []
    onceki = 0.0
    for v in norm:
        onceki = 0.55 * v + 0.45 * onceki
        yumusak.append(onceki)
    return sure, yumusak


def satirlara_bol(draw: ImageDraw.ImageDraw, metin: str, font: ImageFont.FreeTypeFont, maks_genislik: int) -> list[str]:
    kelimeler = metin.split()
    satirlar, mevcut = [], ""
    for k in kelimeler:
        aday = f"{mevcut} {k}".strip()
        if draw.textlength(aday, font=font) <= maks_genislik:
            mevcut = aday
        else:
            if mevcut:
                satirlar.append(mevcut)
            mevcut = k
    if mevcut:
        satirlar.append(mevcut)
    return satirlar


def arka_plan_olustur() -> Image.Image:
    """Dikey gradyan + hafif teknik ızgara taban görüntüsü (bir kez üretilir)."""
    img = Image.new("RGB", (W, H), BG_TOP)
    draw = ImageDraw.Draw(img)
    for y in range(H):
        t = y / float(H - 1)
        r = int(BG_TOP[0] + (BG_BOT[0] - BG_TOP[0]) * t)
        g = int(BG_TOP[1] + (BG_BOT[1] - BG_TOP[1]) * t)
        b = int(BG_TOP[2] + (BG_BOT[2] - BG_TOP[2]) * t)
        draw.line([(0, y), (W, y)], fill=(r, g, b))
    # İnce grid çizgileri
    grid_renk = (30, 42, 68)
    for x in range(0, W, 90):
        draw.line([(x, 0), (x, H)], fill=grid_renk, width=1)
    for y in range(0, H, 90):
        draw.line([(0, y), (W, y)], fill=grid_renk, width=1)
    return img


def cumle_zamanla(cumleler: list[str], toplam_sure: float) -> list[tuple[float, float, str]]:
    """Cümleleri karakter uzunluğuna göre orantılı zaman dilimlerine böler."""
    temiz = [c.strip() for c in cumleler if c.strip()]
    if not temiz:
        return [(0.0, toplam_sure, "")]
    agirliklar = [max(8, len(c)) for c in temiz]
    toplam = sum(agirliklar)
    dilimler = []
    t = 0.0
    for c, a in zip(temiz, agirliklar):
        dt = toplam_sure * (a / toplam)
        dilimler.append((t, t + dt, c))
        t += dt
    return dilimler


def kare_ciz(
    taban: Image.Image,
    kare_no: int,
    toplam_kare: int,
    enerji: float,
    haber: dict,
    aktif_cumle: str,
    aktif_madde_idx: int,
    fontlar: dict,
) -> bytes:
    img = taban.copy()
    draw = ImageDraw.Draw(img)
    ilerleme = kare_no / float(max(1, toplam_kare - 1))
    t_sn = kare_no / float(FPS)

    # Üst ilerleme çubuğu
    draw.rectangle([(0, 0), (W, 12)], fill=(30, 41, 59))
    draw.rectangle([(0, 0), (int(W * ilerleme), 12)], fill=ACCENT)

    # Üst rozetler (Sol: kaynak · Sağ: 0 TL YEREL)
    kaynak_etiket = f"YENİ DUYURU · {haber.get('kaynak', 'RESMİ KAYNAK').upper()}"
    rozet_w = min(650, max(360, int(draw.textlength(kaynak_etiket, font=fontlar["rozet"]) + 56)))
    draw.rounded_rectangle([(64, 72), (64 + rozet_w, 134)], radius=18, fill=(22, 46, 74), outline=ACCENT, width=2)
    draw.text((92, 88), kaynak_etiket, font=fontlar["rozet"], fill=ACCENT)

    draw.rounded_rectangle([(740, 72), (1016, 134)], radius=18, fill=(16, 56, 36), outline=ACCENT_GREEN, width=2)
    draw.text((776, 88), "0 TL · YEREL", font=fontlar["rozet"], fill=ACCENT_GREEN)

    # Ana Başlık Kartı (hafif giriş animasyonu)
    giris = min(1.0, t_sn / 0.45)
    kayma_y = int((1.0 - giris) * 40)
    baslik_satir = satirlara_bol(draw, haber["baslik"], fontlar["baslik"], W - 140)[:4]
    y_bas = 190 + kayma_y
    for s in baslik_satir:
        draw.text((68, y_bas), s, font=fontlar["baslik"], fill=TEXT_MAIN)
        y_bas += 76

    # Alt çizgi ve kaynak bağlantısı
    draw.rectangle([(68, y_bas + 12), (260, y_bas + 18)], fill=ACCENT)
    kisa_url = haber.get("url", "").replace("https://", "").replace("http://", "")[:56]
    if kisa_url:
        draw.text((68, y_bas + 34), kisa_url, font=fontlar["alt"], fill=TEXT_MUTED)

    # Öne Çıkan Maddeler Kartı
    maddeler = haber.get("maddeler") or []
    kart_ust = max(440, y_bas + 96)
    for idx, madde in enumerate(maddeler[:3]):
        aktif = idx == aktif_madde_idx
        y0 = kart_ust + idx * 175
        y1 = y0 + 148
        k_bg = (30, 48, 82) if aktif else CARD_BG
        k_kenar = ACCENT if aktif else CARD_BORDER
        draw.rounded_rectangle([(64, y0), (W - 64, y1)], radius=24, fill=k_bg, outline=k_kenar, width=3 if aktif else 2)
        # Numara dairesi
        draw.ellipse([(96, y0 + 44), (156, y0 + 104)], fill=ACCENT if aktif else (45, 62, 96))
        draw.text((117, y0 + 54), str(idx + 1), font=fontlar["madde_no"], fill=(10, 14, 24) if aktif else TEXT_MAIN)
        satirlar = satirlara_bol(draw, madde, fontlar["madde"], W - 280)[:2]
        my = y0 + (48 if len(satirlar) == 1 else 30)
        for s in satirlar:
            draw.text((184, my), s, font=fontlar["madde"], fill=TEXT_MAIN if aktif else TEXT_MUTED)
            my += 44

    # Canlı Ses Dalgası (konuşma enerjisine tepki verir)
    dalga_merkez_y = 1170
    cubuk_sayisi = 32
    bas_x = 124
    aralik = 26
    for i in range(cubuk_sayisi):
        faz = math.sin(t_sn * 9.0 + i * 0.55) * 0.5 + 0.5
        zarf = math.sin((i + 0.5) / cubuk_sayisi * math.pi)
        yukseklik = int(14 + (110 * enerji * (0.45 + 0.55 * faz) * zarf))
        x = bas_x + i * aralik
        renk = ACCENT if i % 3 != 0 else ACCENT_GREEN
        draw.rounded_rectangle(
            [(x, dalga_merkez_y - yukseklik), (x + 14, dalga_merkez_y + yukseklik)],
            radius=7,
            fill=renk,
        )

    # Alt Zamanlı Altyazı Kutusu
    if aktif_cumle:
        alt_satirlar = satirlara_bol(draw, aktif_cumle, fontlar["altyazi"], W - 180)[:3]
        kutu_h = 46 + len(alt_satirlar) * 56
        kutu_y0 = 1380
        draw.rounded_rectangle(
            [(60, kutu_y0), (W - 60, kutu_y0 + kutu_h)],
            radius=24,
            fill=CAPTION_BG,
            outline=(51, 65, 85),
            width=2,
        )
        cy = kutu_y0 + 24
        for s in alt_satirlar:
            tw = draw.textlength(s, font=fontlar["altyazi"])
            draw.text(((W - tw) / 2, cy), s, font=fontlar["altyazi"], fill=TEXT_MAIN)
            cy += 56

    # Alt bilgi şeridi
    alt_bilgi = f"{haber.get('tarih', '')}  ·  Kendi Bilgisayarında Üretildi · Sunucu: 0 TL"
    tw = draw.textlength(alt_bilgi, font=fontlar["alt"])
    draw.text(((W - tw) / 2, 1810), alt_bilgi, font=fontlar["alt"], fill=TEXT_MUTED)

    return img.tobytes()


def wav_pcm16_yap(ffmpeg: str, girdi: Path, cikti: Path) -> Path:
    cmd = [
        ffmpeg, "-y", "-loglevel", "error",
        "-i", str(girdi),
        "-ac", "1", "-ar", "24000", "-sample_fmt", "s16",
        "-af", "loudnorm=I=-16:TP=-1.5:LRA=11",
        str(cikti),
    ]
    subprocess.run(cmd, check=True)
    return cikti


def edge_tts_uret(metin: str, cikti_mp3: Path, ses: str = "tr-TR-AhmetNeural") -> None:
    cmd = [sys.executable, "-m", "edge_tts", "--voice", ses, "--text", metin, "--write-media", str(cikti_mp3)]
    subprocess.run(cmd, check=True)


def main() -> int:
    ap = argparse.ArgumentParser(description="0 TL Yerel Dikey Video Üreticisi")
    ap.add_argument("--haber", required=True, help="Haber/duyuru JSON dosyası")
    ap.add_argument("--wav", default="", help="Hazır ses dosyası (yerel ses klonu veya kendi kaydınız)")
    ap.add_argument("--zamanlar", default="", help="Opsiyonel cümle zamanları JSON dosyası (start/end/text)")
    ap.add_argument("--motor", choices=["wav", "edge"], default="wav", help="Ses kaynağı: wav (yerel klon) veya edge (ücretsiz TTS)")
    ap.add_argument("--cikti", default="out/duyuru.mp4", help="Çıktı MP4 yolu")
    ap.add_argument("--ffmpeg", default="", help="Özel FFmpeg yolu")
    args = ap.parse_args()

    t0 = time.perf_counter()
    ffmpeg = ffmpeg_bul(args.ffmpeg)
    haber = json.loads(Path(args.haber).read_text(encoding="utf-8"))
    cikti = Path(args.cikti)
    cikti.parent.mkdir(parents=True, exist_ok=True)

    gecici_wav = cikti.parent / "_norm_ses.wav"
    if args.motor == "edge":
        gecici_mp3 = cikti.parent / "_edge.mp3"
        edge_tts_uret(haber["metin"], gecici_mp3)
        wav_pcm16_yap(ffmpeg, gecici_mp3, gecici_wav)
        gecici_mp3.unlink(missing_ok=True)
    else:
        if not args.wav or not os.path.exists(args.wav):
            raise SystemExit("--motor wav seçiliyken geçerli bir --wav dosyası verin.")
        wav_pcm16_yap(ffmpeg, Path(args.wav), gecici_wav)

    sure, enerjiler = wav_analiz(gecici_wav, FPS)
    toplam_kare = len(enerjiler)
    if args.zamanlar and os.path.exists(args.zamanlar):
        ham_z = json.loads(Path(args.zamanlar).read_text(encoding="utf-8"))
        dilimler = []
        for item in ham_z:
            b, s, txt = float(item["start"]), float(item["end"]), item["text"].strip()
            if len(txt) > 115 and "," in txt:
                p1, p2 = txt.split(",", 1)
                oran = len(p1) / float(max(1, len(txt)))
                orta = b + (s - b) * oran
                dilimler.append((b, orta, p1.strip() + ","))
                dilimler.append((orta, s, p2.strip()))
            else:
                dilimler.append((b, s, txt))
    else:
        cumleler = haber.get("cumleler") or [c.strip() for c in haber.get("metin", "").replace("!", ".").replace("?", ".").split(".") if c.strip()]
        dilimler = cumle_zamanla(cumleler, sure)
    madde_sayisi = max(1, len(haber.get("maddeler") or []))

    fontlar = {
        "rozet": font_bul(28, kalin=True),
        "baslik": font_bul(58, kalin=True),
        "madde_no": font_bul(34, kalin=True),
        "madde": font_bul(34, kalin=False),
        "altyazi": font_bul(40, kalin=True),
        "alt": font_bul(26, kalin=False),
    }
    taban = arka_plan_olustur()

    cmd = [
        ffmpeg, "-y", "-loglevel", "error",
        "-f", "rawvideo", "-vcodec", "rawvideo",
        "-s", f"{W}x{H}", "-pix_fmt", "rgb24", "-r", str(FPS),
        "-i", "-",
        "-i", str(gecici_wav),
        "-c:v", "libx264", "-preset", "medium", "-crf", "20", "-pix_fmt", "yuv420p",
        "-c:a", "aac", "-b:a", "192k",
        "-shortest", "-movflags", "+faststart",
        str(cikti),
    ]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    assert proc.stdin is not None

    for k in range(toplam_kare):
        t_sn = k / float(FPS)
        aktif_cumle = ""
        for b, s, c in dilimler:
            if b <= t_sn <= s:
                aktif_cumle = c
                break
        aktif_madde = min(madde_sayisi - 1, int((k / float(max(1, toplam_kare))) * madde_sayisi))
        ham = kare_ciz(taban, k, toplam_kare, enerjiler[k], haber, aktif_cumle, aktif_madde, fontlar)
        proc.stdin.write(ham)

    proc.stdin.close()
    rc = proc.wait()
    gecici_wav.unlink(missing_ok=True)
    if rc != 0:
        raise SystemExit(f"FFmpeg hata kodu: {rc}")

    gecen = time.perf_counter() - t0
    boyut_mb = cikti.stat().st_size / (1024 * 1024)
    print(f"[TAMAM] Video: {cikti} | Süre: {sure:.1f} sn ({toplam_kare} kare) | Render: {gecen:.2f} sn | Boyut: {boyut_mb:.2f} MB")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
