#!/usr/bin/env python3
"""Tek komutla maç analiz videosu. Yapay zeka kullanmaz: bu klasördeki betikleri sırayla çalıştırır.

Maç dosyası -> taktik tahtası + veri kartları -> golün 3D tekrarı -> tek MP4.
Sesini sonra eklersin: videoyu izlerken konuş, kaydı ikinci komutla ver.

Kullanım:
  python mac_videosu.py --ara "Fenerbahçe" [--lig 11]        # maç kimliğini bul (BSD, ücretsiz anahtar)
  python mac_videosu.py --mac 216076 -o fb_ts                  # BSD'den çek, videoyu yap
  python mac_videosu.py --dosya mac_verisi.json -o fb_ts       # kendi doldurduğun dosyadan
  python mac_videosu.py -o fb_ts --ses kaydim.m4a              # videoya kendi sesini ekle

Seçenekler:
  --tema isometric-25d | dark-cockpit | tactical-notebook   (varsayılan isometric-25d)
  --tekrar otomatik | hepsi | yok | <dakika>   3D tekrarı yapılacak gol. otomatik: maçın kırılma anı
                                       (kirilma_ani.py, golü olan ilk aday); hiçbir adayda gol yoksa
                                       tahtanın vurguladığı gol, yani odak takımın en yüksek xG'li golü.
                                       hepsi: maçın bütün golleri sırayla; her gol 12 saniye, kırılma anı tam
                                       uzunlukta (render uzun sürer: gol başına birkaç dakika).
                                       Dakika 46 ya da 90+5 gibi yazılır; o gol kurulamazsa komut durur.
  --tekrar-oyuncu <ad>                 aynı dakikada iki gol varsa golcü
  --odak-takim auto | home | away      şut haritası ve oran kartlarının takımı. auto: kazanan takım
  --marka "Kanal adın"                 sağ üstte görünen ad. Verilmezse ayarlar.json'daki "marka",
                                       o da yoksa boş kalır
  --isik oto | gece | aksam | gunduz   3D tekrarın ışığı. oto: golün atıldığı saatte güneş neredeyse o
                                       (maç dosyasında başlama saati yoksa gece)
  --hava oto | acik | parcali | bulutlu | yagmurlu   oto: maç dosyasındaki hava
  --saha-sesi var | yok                3D tekrarda tribün, vuruş, file ve gol sesi (hesapla üretilir, kayıt değil)
  --motor stadyum | eski               3D tekrarın görünümü. eski: v1.7'nin sade figürleri, hızlı render
  --kontrol                            render almadan kontrol kareleri çıkar ve dur
  --taslak                             hızlı, düşük kaliteli render (yüklemek için değil)

<proje> klasörüne yazılanlar:
  mac_verisi.json, taktik_senaryo.json
  kirilma_adaylari.json   kırılma anı adayları ve kaynaklı nedenleri (--tekrar otomatik)
  tahta/onizleme.html     tarayıcıda oynatılabilir önizleme
  tekrar3d/               3D tekrar projesi (--tekrar hepsi: her gol için tekrar3d_01_19, tekrar3d_02_53, …)
  mac_videosu.mp4         video (tahta sessiz, 3D tekrarda tribün sesi)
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
        import render_al  # ffmpeg yolunu render_al.py çözer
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


def ses_var_mi(ffmpeg, dosya):
    r = subprocess.run([ffmpeg, "-hide_banner", "-i", str(dosya)], capture_output=True)
    return b"Audio:" in r.stderr


def gecen(t0):
    s = int(round(time.time() - t0))
    return f"{s // 60} dk {s % 60} sn" if s >= 60 else f"{s} sn"


# ---------------- 3D tekrar için gol seçimi ----------------

def kirilma_golu(data, proje):
    """Kırılma anı adaylarından golü olan ilkini seçer; adayları proje klasörüne yazar.
    Yapay zeka yok: kirilma_ani.py skor, momentum ve xG değişimini kuralla puanlar."""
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
        return oner["dakika"].rstrip("'"), oner.get("oyuncu"), ["--kirilma", dosya, "--aday", a["sira"]]
    print("Kırılma adaylarında şut kaydı olan gol yok; tahtanın vurguladığı gol kullanılıyor.")
    return None


def tekrar_golu(data, secim, oyuncu=None, proje=None, odak_takim="auto"):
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
        odak = choose_focus_team(data, odak_takim)
        tercih = [a for a in adaylar if a[0].get("team") == odak] or adaylar
        olay, _ = max(tercih, key=lambda a: float(a[1].get("xg") or 0))
        dk, golcu = olay.get("minute"), olay.get("player")
    else:
        dk, golcu = secim, oyuncu
    return dk, golcu, ["--dakika", dk] + (["--oyuncu", golcu] if golcu else [])


def butun_goller(data, proje, odak_takim="auto"):
    """Şut noktası kayıtlı bütün goller, maç sırasıyla: [(dakika, golcü, tekrar3d argümanları)]. Kırılma anı tam uzunlukta."""
    from kirilma_ani import Mac, dk_yaz

    secilen = tekrar_golu(data, "otomatik", None, proje, odak_takim)
    mac, L = Mac(data), []
    for g in mac.akis:
        s = mac.golun_sutu(g["olay"])
        if not (s and isinstance(s.get("pos"), list) and len(s["pos"]) == 2):
            print(f"Atlandı: {dk_yaz(g['olay'])} golü, şut noktası kayıtlı değil.")
            continue
        dk, golcu = dk_yaz(g["olay"]).rstrip("'"), g["olay"].get("player")
        ana = secilen and str(secilen[0]).rstrip("'") == dk and (not secilen[1] or secilen[1] == golcu)
        L.append((dk, golcu, secilen[2] if ana else ["--dakika", dk, *(["--oyuncu", golcu] if golcu else []), "--kisa", len(L)]))
    return L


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
             "--odak-takim", args.odak_takim, *(["--marka", args.marka] if args.marka is not None else []),
             dur_hata=f"Eksikleri doldurmak için: python {SCRIPT_DIR / 'mac_verisi_dogrula.py'} {mac_dosyasi} --tamamla")
    tahta = proje / "tahta"
    calistir("derle.py", senaryo, "-o", tahta)
    print(f"Önizleme: {tahta / 'onizleme.html'}")

    baslik(3, "3D gol tekrarı")
    kur = ["--motor", args.motor, "--isik", args.isik, "--hava", args.hava]
    tekrarlar = []                                                        # kurulan 3D projelerin klasörleri, ekrana geliş sırasıyla
    if args.tekrar == "yok":
        print("İstenmedi (--tekrar yok).")
    else:
        data = json.loads(mac_dosyasi.read_text(encoding="utf-8"))
        if args.tekrar == "hepsi":
            if args.motor == "eski":
                sys.exit("HATA: --tekrar hepsi yalnız stadyum motoruyla çalışır.")
            goller = [(proje / f"tekrar3d_{i:02d}_{re.sub(r'[^0-9]+', '-', dk)}", dk, golcu, arg) for i, (dk, golcu, arg) in enumerate(butun_goller(data, proje, args.odak_takim), 1)]
        else:
            gol = tekrar_golu(data, args.tekrar, args.tekrar_oyuncu, proje, args.odak_takim)
            goller = [(proje / "tekrar3d", *gol)] if gol else []
        if not goller:
            print("Atlandı: şut noktası kayıtlı gol yok.")
        for klasor, dk, golcu, arg in goller:
            print(f"Seçilen gol: {dk}. dakika" + (f", {golcu}" if golcu else ""))
            if calistir("tekrar3d.py", mac_dosyasi, "-o", klasor, *arg, *kur, izin_ver=True) == 0:
                tekrarlar.append(klasor)
            elif args.tekrar not in ("otomatik", "hepsi"):
                sys.exit("\nDURDU: istediğin golün 3D tekrarı kurulamadı (neden yukarıda). Başka dakika ver, aynı dakikada iki gol "
                         "varsa --tekrar-oyuncu ekle ya da --tekrar yok ile tekrarsız devam et.")
            else:
                print(f"UYARI: {dk}. dakikanın 3D tekrarı kurulamadı, video onsuz devam ediyor.")

    if args.kontrol:
        baslik(4, "Kontrol kareleri (render yok)")
        calistir("render_al.py", tahta, "--snapshots", "auto")
        print(f"Tahta: {tahta / 'work' / 'kontrol_ozet.jpg'}")
        for tekrar in tekrarlar:
            sahne = json.loads((tekrar / "tekrar3d_sahne.json").read_text(encoding="utf-8"))
            calistir("render_al.py", tekrar, "--snapshots", sahne["kontrol_anlari"])
            print(f"3D tekrar: {tekrar / 'work' / 'kontrol_ozet.jpg'}")
        print(f"\nBitti ({gecen(t0)}). Render için aynı komutu --kontrol olmadan çalıştır.")
        return None

    baslik(4, "Render")
    taslak = ["--draft"] if args.taslak else []
    tahta_mp4 = tahta / "out" / "tahta.mp4"
    calistir("render_al.py", tahta, "--render", *taslak, "-o", tahta_mp4)
    bolumler = [(tahta_mp4, None)]                                        # (görüntü, ses)
    for i, tekrar in enumerate(tekrarlar, 1):
        if len(tekrarlar) > 1:
            print(f"--- 3D gol {i}/{len(tekrarlar)}: {tekrar.name} ({gecen(t0)} geçti)", flush=True)
        mp4 = tekrar / "out" / "tekrar3d.mp4"
        if calistir("render_al.py", tekrar, "--render", *taslak, "-o", mp4, izin_ver=True) != 0:
            print(f"UYARI: {tekrar.name} render'ı alınamadı, video onsuz.")
            continue
        saha = None
        if args.saha_sesi == "var" and args.motor == "stadyum":
            saha = tekrar / "out" / "saha_sesi.wav"
            if calistir("saha_sesi.py", tekrar / "tekrar3d_sahne.json", "-o", saha, izin_ver=True) != 0:
                print("UYARI: tribün sesi üretilemedi, bu tekrar sessiz.")
                saha = None
        bolumler.append((mp4, saha))

    baslik(5, "Birleştirme")
    ffmpeg = ffmpeg_bul()
    video = proje / "mac_videosu.mp4"
    sesli = any(w for _, w in bolumler)
    if len(bolumler) > 1:
        giris, filt, ad, n = [], [], "", len(bolumler)
        for i, (mp4, saha) in enumerate(bolumler):
            d = sure(ffmpeg, mp4)
            kis = GECIS if i < 2 else GECIS / 2                           # tahtadan 3D'ye yavaş, goller arasında hızlı kararma
            v = f"[{len(giris) // 2}:v]fps=30,scale=1920:1080,setsar=1"
            giris += ["-i", str(mp4)]
            if i:
                v += f",fade=t=in:st=0:d={kis:.3f}"
            if i < n - 1:
                cik = GECIS if i == 0 else GECIS / 2
                v += f",fade=t=out:st={max(0.0, d - cik):.3f}:d={cik:.3f}"
            filt.append(v + f"[v{i}]")
            ad += f"[v{i}]"
            if sesli:
                if saha:                                                  # her golün sesi kendi görüntüsü kadar; uçları yumuşak
                    ses_no = len(giris) // 2
                    giris += ["-i", str(saha)]
                    son = f",afade=t=out:st={max(0.0, d - 0.25):.3f}:d=0.25" if i < n - 1 else ""
                    filt.append(f"[{ses_no}:a]aresample=48000,aformat=sample_fmts=fltp:channel_layouts=stereo,apad,atrim=0:{d:.3f},asetpts=PTS-STARTPTS,afade=t=in:st=0:d=0.15{son}[a{i}]")
                else:
                    filt.append(f"anullsrc=r=48000:cl=stereo,atrim=0:{d:.3f},asetpts=PTS-STARTPTS,aformat=sample_fmts=fltp[a{i}]")
                ad += f"[a{i}]"
        filt.append(f"{ad}concat=n={n}:v=1:a={1 if sesli else 0}[v]" + ("[a]" if sesli else ""))
        ses = ["-map", "[a]", "-c:a", "aac", "-b:a", "192k", "-ar", "48000"] if sesli else []
        subprocess.run([ffmpeg, "-y", "-v", "error", *giris, "-filter_complex", ";".join(filt), "-map", "[v]", *ses,
                        "-c:v", "libx264", "-crf", "18", "-preset", "medium", "-pix_fmt", "yuv420p", "-r", "30",
                        "-movflags", "+faststart", str(video)], check=True)
    else:
        shutil.copy2(tahta_mp4, video)
    print(f"Video: {video} ({sure(ffmpeg, video):.1f} sn, " + (f"{len(bolumler) - 1} gol 3D, " if len(bolumler) > 2 else "") + ("3D tekrarda tribün sesi var" if sesli else "sessiz") + ")")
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
    if ses_var_mi(ffmpeg, video):                                        # 3D tekrarın tribün sesi: konuşurken kısılır, susunca açılır
        uzat = max(0.0, a - v + 0.5) if a > v else 0.0
        st = "aresample=48000,aformat=channel_layouts=stereo"
        filt = (f"[1:a]loudnorm=I=-14:TP=-1.5:LRA=11,{st},apad,asplit[k][kk];[0:a]volume=0.8,{st},apad[t];"
                "[t][kk]sidechaincompress=threshold=0.03:ratio=8:attack=20:release=450[amb];"
                f"[k][amb]amix=inputs=2:duration=first:normalize=0,alimiter=limit=0.84,atrim=0:{v + uzat:.3f}[a]")
        if uzat:
            filt += f";[0:v]tpad=stop_mode=clone:stop_duration={uzat:.3f}[v]"
            print(f"Ses videodan {a - v:.1f} sn uzun: son kare o kadar bekletildi.")
        komut = [ffmpeg, "-y", "-v", "error", "-i", str(video), "-i", str(ses), "-filter_complex", filt, "-map", "[v]" if uzat else "0:v:0", "-map", "[a]",
                 *(["-c:v", "libx264", "-crf", "18", "-preset", "medium", "-pix_fmt", "yuv420p"] if uzat else ["-c:v", "copy"])]
    elif a > v:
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
        description="Tek komutla maç analiz videosu (yapay zeka kullanmaz).",
        formatter_class=argparse.RawDescriptionHelpFormatter, epilog=__doc__.split("Kullanım:")[1])
    kaynak = ap.add_mutually_exclusive_group()
    kaynak.add_argument("--ara", help="takım adıyla biten maçları listele (BSD)")
    kaynak.add_argument("--mac", help="BSD maç kimliği (örnek 216076)")
    kaynak.add_argument("--dosya", help="hazır mac_verisi.json")
    ap.add_argument("--lig", type=int, help="--ara için lig (Trendyol Süper Lig = 11)")
    ap.add_argument("-o", "--proje", help="çıktı klasörü")
    ap.add_argument("--ses", help="videoya eklenecek kendi ses kaydın (wav, mp3, m4a...)")
    ap.add_argument("--tema", choices=TEMALAR, default="isometric-25d")
    ap.add_argument("--tekrar", default="otomatik", help="otomatik | hepsi | yok | golün dakikası (46 ya da 90+5)")
    ap.add_argument("--tekrar-oyuncu", help="aynı dakikada iki gol varsa golcü")
    ap.add_argument("--odak-takim", choices=["auto", "home", "away"], default="auto", help="kartların takımı (auto: kazanan)")
    ap.add_argument("--marka", help="sağ üstte görünen kanal adı (yoksa ayarlar.json'daki \"marka\")")
    ap.add_argument("--isik", choices=["oto", "gece", "aksam", "gunduz"], default="oto", help="3D tekrarın ışığı (oto: golün saatindeki güneş)")
    ap.add_argument("--hava", choices=["oto", "acik", "parcali", "bulutlu", "yagmurlu"], default="oto", help="3D tekrarın havası (oto: maç dosyasındaki)")
    ap.add_argument("--saha-sesi", choices=["var", "yok"], default="var", help="3D tekrarda hesapla üretilen tribün sesi")
    ap.add_argument("--motor", choices=["stadyum", "eski"], default="stadyum", help="3D tekrarın görünümü")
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
    if args.tekrar not in ("otomatik", "hepsi", "yok") and not re.fullmatch(r"\d+(\+\d+)?", args.tekrar):
        ap.error("--tekrar: otomatik, hepsi, yok ya da dakika (örnek 46 ya da 90+5)")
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
