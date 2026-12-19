#!/usr/bin/env python3
"""Tek komutla maç analiz videosu. Yapay zekâ kullanmaz: bu klasördeki betikleri sırayla çalıştırır.

Maç dosyası -> taktik tahtası + veri kartları -> golün 3D tekrarı -> tek MP4.
Sesini sonra eklersin: videoyu izlerken konuş, kaydı ikinci komutla ver.

Kullanım:
  python mac_videosu.py --ara "Fenerbahçe" [--lig 11]        # maç kimliğini bul (BSD, ücretsiz anahtar)
  python mac_videosu.py --mac 216076 -o fb_ts                  # BSD'den çek, videoyu yap
  python mac_videosu.py --dosya mac_verisi.json -o fb_ts       # kendi doldurduğun dosyadan
  python mac_videosu.py -o fb_ts --ses kaydim.m4a              # videoya kendi sesini ekle

Seçenekler:
  --tema isometric-25d | dark-cockpit | tactical-notebook   (varsayılan isometric-25d)
  --tekrar otomatik | yok | <dakika>   3D tekrarı yapılacak gol. otomatik: maçın kırılma anı
                                       (kirilma_ani.py, golü olan ilk aday); hiçbir adayda gol yoksa
                                       tahtanın vurguladığı gol, yani odak takımın en yüksek xG'li golü.
  --tekrar-oyuncu <ad>                 aynı dakikada iki gol varsa golcü
  --kontrol                            render almadan kontrol kareleri çıkar ve dur
  --taslak                             hızlı, düşük kaliteli render (yüklemek için değil)

<proje> klasörüne yazılanlar:
  mac_verisi.json, taktik_senaryo.json
  kirilma_adaylari.json   kırılma anı adayları ve kaynaklı nedenleri (--tekrar otomatik)
  tahta/onizleme.html     tarayıcıda oynatılabilir önizleme
  tekrar3d/               3D tekrar projesi
  mac_videosu.mp4         sessiz video (tahta + 3D tekrar)
  mac_videosu_sesli.mp4   --ses verilince

BSD anahtarı (yalnız --ara ve --mac için): https://sports.bzzoiro.com/ adresinden ücretsiz alınır.
BZZOIRO_API_KEY ortam değişkenine ya da ayarlar.json dosyasına ("bzzoiro_api_key") yazılır.
ayarlar.json çalışma klasöründe, skill klasöründe ya da paket kökünde olabilir. Anahtar ekrana basılmaz.
"""

import argparse
import json
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(SCRIPT_DIR))

for _s in (sys.stdout, sys.stderr):
    try:
        _s.reconfigure(encoding="utf-8", errors="replace", line_buffering=True)
    except Exception:
        pass

TEMALAR = ["isometric-25d", "dark-cockpit", "tactical-notebook"]
TEKRAR_KONTROL_ANLARI = "1,4.4,5.6,6.6,8.4,10.5"
GECIS = 0.35  # tahtadan 3D tekrara geçişte kararma (sn)


# ---------------- yardımcılar ----------------

def baslik(no, metin):
    print(f"\n=== {no}. {metin}", flush=True)


def calistir(betik, *argumanlar, dur_hata="", izin_ver=False):
    """Kardeş betiği aynı Python'la çalıştırır. Hata verirse dur_hata ile çıkar (izin_ver: geri dön)."""
    komut = [sys.executable, str(SCRIPT_DIR / betik), *[str(a) for a in argumanlar]]
    rc = subprocess.run(komut).returncode
    if rc != 0 and not izin_ver:
        sys.exit(f"\nDURDU: {betik} hata verdi (çıkış {rc}). {dur_hata}".rstrip())
    return rc


def ffmpeg_bul():
    try:
        import ayarlar  # taşınabilir paket (ayarlar.json, TAKTIK_FFMPEG, PATH)
        return str(ayarlar.ffmpeg_yolu())
    except ImportError:
        pass
    try:
        import render_al  # CtrlZ reposu (Recut/machine_paths.py)
        try:
            sys.path.insert(0, str(render_al.find_recut_dir()))
        except Exception:
            pass
        return str(render_al.ffmpeg_yolu())
    except (ImportError, AttributeError):
        pass
    bulunan = shutil.which("ffmpeg")
    if bulunan:
        return bulunan
    sys.exit("HATA: ffmpeg bulunamadı. Kurulum rehberindeki FFmpeg adımına bak.")


def sure(ffmpeg, dosya):
    """Medya süresi (sn). ffprobe gerektirmez: ffmpeg'in bilgi satırından okunur."""
    r = subprocess.run([ffmpeg, "-hide_banner", "-i", str(dosya)], capture_output=True)
    m = re.search(r"Duration:\s*(\d+):(\d+):(\d+(?:\.\d+)?)", r.stderr.decode("utf-8", "replace"))
    if not m:
        sys.exit(f"HATA: süre okunamadı: {dosya}")
    return int(m.group(1)) * 3600 + int(m.group(2)) * 60 + float(m.group(3))


def gecen(t0):
    s = int(round(time.time() - t0))
    return f"{s // 60} dk {s % 60} sn" if s >= 60 else f"{s} sn"


# ---------------- 3D tekrar için gol seçimi ----------------

def kirilma_golu(data, proje):
    """Kırılma anı adaylarından golü olan ilkini seçer; adayları proje klasörüne yazar.
    Yapay zekâ yok: kirilma_ani.py skor, momentum ve xG değişimini kuralla puanlar."""
    from kirilma_ani import bul

    k = bul(data)
    dosya = proje / "kirilma_adaylari.json"
    dosya.write_text(json.dumps(k, ensure_ascii=False, indent=2), encoding="utf-8")
    for a in k["adaylar"]:
        oner = a.get("tekrar_onerisi")
        if not oner:
            continue
        print(f"Kırılma anı: {a['dakika']} · {a['baslik']} (aday {a['sira']}/{len(k['adaylar'])})")
        for n in a["nedenler"]:
            if n.get("ekrana_uygun"):
                print(f"  - {n['metin']}")
        print(f"  Tüm adaylar ve nedenleri: {dosya}")
        return oner["sut"]["minute"], oner.get("oyuncu"), ["--kirilma", dosya, "--aday", a["sira"]]
    print("Kırılma adaylarında şut kaydı olan gol yok; tahtanın vurguladığı gol kullanılıyor.")
    return None


def tekrar_golu(data, secim, oyuncu=None, proje=None):
    """(dakika, golcü, tekrar3d argümanları) ya da None.
    'otomatik': kırılma anı golü; o yoksa tahtanın vurguladığı gol (odak takımın en yüksek xG'li golü)."""
    from kirilma_ani import Mac
    from mac_senaryo_uret import choose_focus_team

    if secim == "otomatik" and proje is not None:
        k = kirilma_golu(data, proje)
        if k:
            return k
    mac = Mac(data)
    adaylar = []
    for g in mac.akis:
        s = mac.golun_sutu(g["olay"])
        if s and isinstance(s.get("pos"), list) and len(s["pos"]) == 2:
            adaylar.append((g["olay"], s))
    if secim == "otomatik":
        if not adaylar:
            return None
        odak = choose_focus_team(data)
        tercih = [a for a in adaylar if a[0].get("team") == odak] or adaylar
        olay, _ = max(tercih, key=lambda a: float(a[1].get("xg") or 0))
        dk, golcu = olay.get("minute"), olay.get("player")
    else:
        dk, golcu = int(secim), oyuncu
    return dk, golcu, ["--dakika", dk] + (["--oyuncu", golcu] if golcu else [])


# ---------------- video ----------------

def video_yap(args, proje):
    t0 = time.time()
    proje.mkdir(parents=True, exist_ok=True)
    mac_dosyasi = proje / "mac_verisi.json"

    baslik(1, "Maç dosyası")
    if args.mac:
        calistir("kaynak_bzzoiro.py", "--event-id", args.mac, "-o", mac_dosyasi,
                 dur_hata="BSD anahtarını ve maç kimliğini kontrol et.")
    else:
        kaynak = Path(args.dosya).resolve()
        if not kaynak.is_file():
            sys.exit(f"HATA: dosya yok: {kaynak}")
        if kaynak != mac_dosyasi.resolve():
            shutil.copy2(kaynak, mac_dosyasi)
        print(f"Kullanılan dosya: {mac_dosyasi}")

    baslik(2, "Tahta ve veri kartları")
    senaryo = proje / "taktik_senaryo.json"
    calistir("mac_senaryo_uret.py", mac_dosyasi, "-o", senaryo, "--theme", args.tema, "--aspect", "16:9",
             dur_hata=f"Eksikleri doldurmak için: python {SCRIPT_DIR / 'mac_verisi_dogrula.py'} {mac_dosyasi} --tamamla")
    tahta = proje / "tahta"
    calistir("derle.py", senaryo, "-o", tahta)
    print(f"Önizleme: {tahta / 'onizleme.html'}")

    baslik(3, "3D gol tekrarı")
    tekrar = proje / "tekrar3d"
    tekrar_var = False
    if args.tekrar == "yok":
        print("İstenmedi (--tekrar yok).")
    else:
        data = json.loads(mac_dosyasi.read_text(encoding="utf-8"))
        gol = tekrar_golu(data, args.tekrar, args.tekrar_oyuncu, proje)
        if not gol:
            print("Atlandı: şut noktası kayıtlı gol yok.")
        else:
            dk, golcu, arg = gol
            print(f"Seçilen gol: {dk}. dakika" + (f", {golcu}" if golcu else ""))
            rc = calistir("tekrar3d.py", mac_dosyasi, "-o", tekrar, *arg, izin_ver=True)
            if rc == 0:
                tekrar_var = True
            else:
                print("UYARI: 3D tekrar kurulamadı, video tekrarsız devam ediyor.")

    if args.kontrol:
        baslik(4, "Kontrol kareleri (render yok)")
        calistir("render_al.py", tahta, "--snapshots", "auto")
        print(f"Tahta: {tahta / 'work' / 'kontrol_ozet.jpg'}")
        if tekrar_var:
            calistir("render_al.py", tekrar, "--snapshots", TEKRAR_KONTROL_ANLARI)
            print(f"3D tekrar: {tekrar / 'work' / 'kontrol_ozet.jpg'}")
        print(f"\nBitti ({gecen(t0)}). Render için aynı komutu --kontrol olmadan çalıştır.")
        return None

    baslik(4, "Render")
    taslak = ["--draft"] if args.taslak else []
    tahta_mp4 = tahta / "out" / "tahta.mp4"
    calistir("render_al.py", tahta, "--render", *taslak, "-o", tahta_mp4)
    tekrar_mp4 = None
    if tekrar_var:
        tekrar_mp4 = tekrar / "out" / "tekrar3d.mp4"
        rc = calistir("render_al.py", tekrar, "--render", *taslak, "-o", tekrar_mp4, izin_ver=True)
        if rc != 0:
            print("UYARI: 3D tekrarın render'ı alınamadı, video tekrarsız.")
            tekrar_mp4 = None

    baslik(5, "Birleştirme")
    ffmpeg = ffmpeg_bul()
    video = proje / "mac_videosu.mp4"
    if tekrar_mp4:
        d0 = sure(ffmpeg, tahta_mp4)
        norm = "fps=30,scale=1920:1080,setsar=1"
        filt = (f"[0:v]{norm},fade=t=out:st={max(0.0, d0 - GECIS):.3f}:d={GECIS}[a];"
                f"[1:v]{norm},fade=t=in:st=0:d={GECIS}[b];[a][b]concat=n=2:v=1:a=0[v]")
        subprocess.run([ffmpeg, "-y", "-v", "error", "-i", str(tahta_mp4), "-i", str(tekrar_mp4),
                        "-filter_complex", filt, "-map", "[v]", "-c:v", "libx264", "-crf", "18",
                        "-preset", "medium", "-pix_fmt", "yuv420p", "-r", "30", "-movflags", "+faststart",
                        str(video)], check=True)
    else:
        shutil.copy2(tahta_mp4, video)
    print(f"Video: {video} ({sure(ffmpeg, video):.1f} sn, sessiz)")
    print(f"Toplam süre: {gecen(t0)}")
    return video


def ses_ekle(proje, ses):
    ffmpeg = ffmpeg_bul()
    video = proje / "mac_videosu.mp4"
    if not video.is_file():
        sys.exit(f"HATA: önce videoyu yap: {video} yok.")
    ses = Path(ses).resolve()
    if not ses.is_file():
        sys.exit(f"HATA: ses dosyası yok: {ses}")
    baslik("Ses", "Kendi sesini ekle")
    v, a = sure(ffmpeg, video), sure(ffmpeg, ses)
    cikti = proje / "mac_videosu_sesli.mp4"
    ses_filtre = "loudnorm=I=-14:TP=-1.5:LRA=11,apad"
    if a > v:
        # Ses videodan uzunsa son kare bekler; konuşman kesilmez.
        uzat = a - v + 0.5
        komut = [ffmpeg, "-y", "-v", "error", "-i", str(video), "-i", str(ses),
                 "-filter_complex", f"[0:v]tpad=stop_mode=clone:stop_duration={uzat:.3f}[v];[1:a]{ses_filtre}[a]",
                 "-map", "[v]", "-map", "[a]", "-c:v", "libx264", "-crf", "18", "-preset", "medium",
                 "-pix_fmt", "yuv420p"]
        print(f"Ses videodan {a - v:.1f} sn uzun: son kare o kadar bekletildi.")
    else:
        komut = [ffmpeg, "-y", "-v", "error", "-i", str(video), "-i", str(ses),
                 "-map", "0:v:0", "-map", "1:a:0", "-c:v", "copy", "-af", ses_filtre]
    komut += ["-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-shortest", "-movflags", "+faststart", str(cikti)]
    subprocess.run(komut, check=True)
    print(f"Sesli video: {cikti} ({sure(ffmpeg, cikti):.1f} sn, ses -14 LUFS)")
    return cikti


def main():
    ap = argparse.ArgumentParser(
        description="Tek komutla maç analiz videosu (yapay zekâ kullanmaz).",
        formatter_class=argparse.RawDescriptionHelpFormatter, epilog=__doc__.split("Kullanım:")[1])
    kaynak = ap.add_mutually_exclusive_group()
    kaynak.add_argument("--ara", help="takım adıyla biten maçları listele (BSD)")
    kaynak.add_argument("--mac", help="BSD maç kimliği (örnek 216076)")
    kaynak.add_argument("--dosya", help="hazır mac_verisi.json")
    ap.add_argument("--lig", type=int, help="--ara için lig (Trendyol Süper Lig = 11)")
    ap.add_argument("-o", "--proje", help="çıktı klasörü")
    ap.add_argument("--ses", help="videoya eklenecek kendi ses kaydın (wav, mp3, m4a...)")
    ap.add_argument("--tema", choices=TEMALAR, default="isometric-25d")
    ap.add_argument("--tekrar", default="otomatik", help="otomatik | yok | golün dakikası")
    ap.add_argument("--tekrar-oyuncu", help="aynı dakikada iki gol varsa golcü")
    ap.add_argument("--kontrol", action="store_true", help="render yok, kontrol kareleri")
    ap.add_argument("--taslak", action="store_true", help="hızlı taslak render")
    args = ap.parse_args()

    if args.ara:
        arg = ["--ara", args.ara] + (["--lig", args.lig] if args.lig else [])
        calistir("kaynak_bzzoiro.py", *arg, dur_hata="BSD anahtarını kontrol et.")
        print("\nSonraki adım: python mac_videosu.py --mac <ID> -o <klasör>")
        return
    if not args.proje:
        ap.error("-o <klasör> gerekli")
    if args.tekrar not in ("otomatik", "yok") and not args.tekrar.isdigit():
        ap.error("--tekrar: otomatik, yok ya da dakika (örnek 46)")
    proje = Path(args.proje).resolve()

    if args.mac or args.dosya:
        video = video_yap(args, proje)
        if video is None:
            return
        if not args.ses:
            print("\nSıradaki adım: videoyu aç, izlerken maçı kendi sesinle anlat ve kaydet. Sonra:")
            print(f'  python "{Path(__file__).resolve()}" -o "{proje}" --ses <kaydın>')
            return
    elif not args.ses:
        ap.error("--mac, --dosya ya da --ses gerekli")
    ses_ekle(proje, args.ses)


if __name__ == "__main__":
    main()
