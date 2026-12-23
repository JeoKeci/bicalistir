"""Futbol Taktik Masasi — tasinabilir arac, model ve ayar cozucu.

Oncelik sirasi (yuksekten dusuge):
  1. Komut satiri bayragi (--ayar <dosya>, --model <klasor>)
  2. Ortam degiskenleri (TAKTIK_AYARLAR, TAKTIK_PYTHON, TAKTIK_FFMPEG, TAKTIK_FFPROBE,
     TAKTIK_WHISPER_MODEL, TAKTIK_MODELLER_KLASORU, TAKTIK_HF_KOMUT, TAKTIK_HF_BICIM,
     TAKTIK_HF_WORKERS, TAKTIK_HF_TELEMETRI_KAPALI)
  3. ayarlar.json dosyasi (sirasiyla: calisma klasoru -> skill klasoru -> ust klasor ->
     ~/.futbol-taktik-masasi/ayarlar.json)
  4. Sistem PATH ve varsayilan degerler (npx --yes hyperframes@0.9.25)

Kurulum dogrulama:
  python scripts/ayarlar.py --kontrol
  python scripts/ayarlar.py --ayar /yol/ayarlar.json --kontrol
"""

import argparse
import importlib.metadata as importlib_metadata
import json
import os
import shlex
import shutil
import sys
from pathlib import Path

SKILL_DIR = Path(__file__).resolve().parent.parent

MODEL_ADLARI = {
    "turbo": "faster-whisper-large-v3-turbo",
    "small": "faster-whisper-small",
}
VARSAYILAN_MODEL_SIRA = ("faster-whisper-large-v3-turbo", "faster-whisper-small")
VARSAYILAN_HF_KOMUT = ["npx", "--yes", "hyperframes@0.9.25"]

# HyperFrames 0.9.25 telemetri ve otomatik guncelleme kapama degiskenleri
SAFE_HF_ENV = {
    "HYPERFRAMES_NO_TELEMETRY": "1",
    "DO_NOT_TRACK": "1",
    "HYPERFRAMES_NO_UPDATE_CHECK": "1",
    "HYPERFRAMES_NO_AUTO_INSTALL": "1",
    "HYPERFRAMES_NO_OPTIONAL_INSTALL": "1",
    "HYPERFRAMES_SKIP_SKILLS": "1",
}


def utf8_konsol():
    """Windows cp1254 dahil konsollarda Turkce karakter yazimini guvenli yapar."""
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass


def _yol_coz(deger, baz_dir=None):
    """~ acilimi ve goreli yollarin ayar dosyasina gore cozulmesi."""
    p = Path(str(deger).strip()).expanduser()
    if not p.is_absolute() and baz_dir is not None:
        return (baz_dir / p).resolve()
    return p


def _dis_tirnak_sil(tok):
    if len(tok) >= 2 and tok[0] == tok[-1] and tok[0] in ('"', "'"):
        return tok[1:-1]
    return tok


def _komut_bol(deger):
    """Liste veya metin bicimindeki komutu guvenli arguman listesine cevirir."""
    if isinstance(deger, list):
        return [str(x).strip() for x in deger if str(x).strip()]
    s = str(deger or "").strip()
    if not s:
        return []
    if s.startswith("["):
        try:
            parsed = json.loads(s)
            if isinstance(parsed, list):
                return [str(x).strip() for x in parsed if str(x).strip()]
        except json.JSONDecodeError:
            pass
    parcalar = shlex.split(s, posix=(os.name != "nt"))
    return [_dis_tirnak_sil(p) for p in parcalar if p.strip()]


def _calistirilabilir_bul(isim_veya_yol, baz_dir=None):
    """Dosya yoluysa varligini denetler; adsa PATH uzerinde (.exe/.cmd dahil) arar."""
    s = str(isim_veya_yol).strip()
    if not s:
        return None
    yol_gibi = ("/" in s) or ("\\" in s) or (len(s) >= 2 and s[1] == ":") or s.startswith((".", "~"))
    if yol_gibi:
        p = _yol_coz(s, baz_dir)
        return str(p) if p.is_file() else None
    found = shutil.which(s)
    if found:
        return found
    if baz_dir is not None:
        p = (baz_dir / s).resolve()
        if p.is_file():
            return str(p)
    return None


def _bool_oku(deger, varsayilan=True):
    if deger is None:
        return varsayilan
    if isinstance(deger, bool):
        return deger
    s = str(deger).strip().lower()
    if s in ("1", "true", "evet", "yes", "acik", "on"):
        return True
    if s in ("0", "false", "hayir", "no", "kapali", "off"):
        return False
    return varsayilan


def yukle(ayar_yolu=None):
    """ayarlar.json dosyasini bulup yukler; yoksa bos sozluk doner.

    Donus: {"veri": dict, "dosya": Path | None, "baz_dir": Path | None}
    """
    hedef = None
    kaynak = None
    if ayar_yolu:
        hedef = Path(ayar_yolu).expanduser().resolve()
        kaynak = "--ayar"
    elif os.environ.get("TAKTIK_AYARLAR", "").strip():
        hedef = Path(os.environ["TAKTIK_AYARLAR"].strip()).expanduser().resolve()
        kaynak = "TAKTIK_AYARLAR"

    if hedef is not None:
        if not hedef.is_file():
            sys.exit(
                f"HATA: {kaynak} ile belirtilen ayar dosyasi bulunamadi: {hedef}\n"
                f"  Ornek sablonu (ayarlar.ornek.json) kopyalayip yolun dogru oldugunu kontrol edin."
            )
    else:
        adaylar = [
            Path.cwd() / "ayarlar.json",
            SKILL_DIR / "ayarlar.json",
            SKILL_DIR.parent / "ayarlar.json",
            Path.home() / ".futbol-taktik-masasi" / "ayarlar.json",
        ]
        for aday in adaylar:
            if aday.is_file():
                hedef = aday.resolve()
                break

    if hedef is None:
        return {"veri": {}, "dosya": None, "baz_dir": None}

    try:
        ham = json.loads(hedef.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        sys.exit(
            f"HATA: Ayar dosyasi gecersiz JSON ({hedef}, satir {exc.lineno}, sutun {exc.colno}): {exc.msg}"
        )
    if not isinstance(ham, dict):
        sys.exit(f"HATA: Ayar dosyasi bir JSON nesnesi ({{...}}) olmali: {hedef}")

    veri = {k: v for k, v in ham.items() if not str(k).startswith("_")}
    return {"veri": veri, "dosya": hedef, "baz_dir": hedef.parent}


def python_yolu(baglam=None):
    """Ayarlarda veya ortamda belirtilen Python yolu; yoksa calisan yorumlayici."""
    baglam = baglam or yukle()
    env_py = os.environ.get("TAKTIK_PYTHON", "").strip()
    if env_py:
        bul = _calistirilabilir_bul(env_py)
        if bul:
            return bul
    cfg_py = str(baglam["veri"].get("python", "") or "").strip()
    if cfg_py:
        bul = _calistirilabilir_bul(cfg_py, baglam["baz_dir"])
        if bul:
            return bul
    return sys.executable


def ffmpeg_yolu(baglam=None, zorunlu=True):
    """ffmpeg calistirilabilir dosyasini bulur."""
    baglam = baglam or yukle()
    env_val = os.environ.get("TAKTIK_FFMPEG", "").strip()
    if env_val:
        bul = _calistirilabilir_bul(env_val)
        if bul:
            return bul
        if zorunlu:
            sys.exit(
                f"HATA: TAKTIK_FFMPEG ile verilen dosya bulunamadi: {env_val}\n"
                f"  Gecerli bir ffmpeg yolu verin veya ortam degiskenini kaldirip PATH kullanin."
            )
        return None

    cfg_val = str(baglam["veri"].get("ffmpeg", "") or "").strip()
    if cfg_val:
        bul = _calistirilabilir_bul(cfg_val, baglam["baz_dir"])
        if bul:
            return bul
        if zorunlu:
            sys.exit(
                f"HATA: ayarlar.json icindeki 'ffmpeg' yolu bulunamadi: {cfg_val}\n"
                f"  Dosya: {baglam['dosya']}\n"
                f"  Dogru ffmpeg yolunu yazin veya PATH kullanmak icin alani bos (\"\") birakin."
            )
        return None

    found = shutil.which("ffmpeg")
    if found:
        return found

    if zorunlu:
        sys.exit(
            "HATA: ffmpeg bulunamadi.\n"
            "  Cozum:\n"
            "    1. FFmpeg kurup sistem PATH'ine ekleyin (Windows: winget install Gyan.FFmpeg),\n"
            "    2. Veya ayarlar.json icinde \"ffmpeg\" alanina tam yolu yazin,\n"
            "    3. Veya TAKTIK_FFMPEG ortam degiskenini ayarlayin.\n"
            "  Ayrintilar icin README.md dosyasina bakin."
        )
    return None


def ffprobe_yolu(baglam=None, zorunlu=False):
    """ffprobe yolunu bulur; verilmediyse ffmpeg'in yanindaki klasorde arar."""
    baglam = baglam or yukle()
    env_val = os.environ.get("TAKTIK_FFPROBE", "").strip()
    if env_val:
        bul = _calistirilabilir_bul(env_val)
        if bul:
            return bul
        if zorunlu:
            sys.exit(f"HATA: TAKTIK_FFPROBE ile verilen dosya bulunamadi: {env_val}")
        return None

    cfg_val = str(baglam["veri"].get("ffprobe", "") or "").strip()
    if cfg_val:
        bul = _calistirilabilir_bul(cfg_val, baglam["baz_dir"])
        if bul:
            return bul
        if zorunlu:
            sys.exit(f"HATA: ayarlar.json icindeki 'ffprobe' yolu bulunamadi: {cfg_val}")
        return None

    # ffmpeg bulunduysa ayni bin klasorundeki ffprobe'u dene
    ff = ffmpeg_yolu(baglam, zorunlu=False)
    if ff:
        ff_dir = Path(ff).resolve().parent
        for ad in ("ffprobe.exe", "ffprobe"):
            aday = ff_dir / ad
            if aday.is_file():
                return str(aday)

    found = shutil.which("ffprobe")
    if found:
        return found

    if zorunlu:
        sys.exit(
            "HATA: ffprobe bulunamadi.\n"
            "  FFmpeg paketinin yaninda gelir; ayarlar.json icinde \"ffprobe\" veya \"ffmpeg\" yolunu verin "
            "ya da TAKTIK_FFPROBE / PATH kullanin."
        )
    return None


def whisper_model_klasoru(baglam=None, secim=None, zorunlu=True):
    """model.bin iceren yerel faster-whisper model klasorunu bulur."""
    baglam = baglam or yukle()
    veri = baglam["veri"]
    baz = baglam["baz_dir"]

    kokler = []
    if os.environ.get("TAKTIK_MODELLER_KLASORU", "").strip():
        kokler.append(Path(os.environ["TAKTIK_MODELLER_KLASORU"].strip()).expanduser())
    if str(veri.get("modeller_klasoru", "") or "").strip():
        kokler.append(_yol_coz(veri["modeller_klasoru"], baz))

    tek_model_yollari = []
    if os.environ.get("TAKTIK_WHISPER_MODEL", "").strip():
        tek_model_yollari.append(Path(os.environ["TAKTIK_WHISPER_MODEL"].strip()).expanduser())
    if str(veri.get("whisper_model", "") or "").strip():
        tek_model_yollari.append(_yol_coz(veri["whisper_model"], baz))

    for tm in tek_model_yollari:
        if tm.parent not in kokler:
            kokler.append(tm.parent)

    for varsayilan_kok in (Path.cwd() / "modeller", SKILL_DIR.parent / "modeller", SKILL_DIR / "modeller"):
        if varsayilan_kok not in kokler:
            kokler.append(varsayilan_kok)

    adaylar = []
    if secim:
        p = Path(secim).expanduser()
        if p.is_dir():
            adaylar.append(p)
        hedef_ad = MODEL_ADLARI.get(secim, secim)
        for k in kokler:
            adaylar.append(k / hedef_ad)
    else:
        for tm in tek_model_yollari:
            adaylar.append(tm)
        for k in kokler:
            for ad in VARSAYILAN_MODEL_SIRA:
                adaylar.append(k / ad)

    gorulen = []
    for p in adaylar:
        pr = p.resolve() if p.exists() else p
        if pr in gorulen:
            continue
        gorulen.append(pr)
        if (p / "model.bin").is_file():
            return p.resolve()

    if zorunlu:
        denenen = "\n    - ".join(str(p) for p in gorulen) or "(aday klasor yok)"
        sys.exit(
            "HATA: Yerel faster-whisper modeli bulunamadi (klasorde model.bin yok).\n"
            f"  Denenen konumlar:\n    - {denenen}\n"
            "  Cozum:\n"
            "    1. README.md, Adim 4'teki komutla faster-whisper-small modelini indirin (484 MB; "
            "konusmadan tahta icin faster-whisper-large-v3-turbo daha dogru yazar),\n"
            "    2. ayarlar.json icinde \"whisper_model\" veya \"modeller_klasoru\" alanini gosterin,\n"
            "    3. Veya TAKTIK_WHISPER_MODEL ortam degiskeni ya da --model <klasor> kullanin."
        )
    return None


def hyperframes_ayari(baglam=None, zorunlu=True):
    """HyperFrames CLI komutunu, bicimini ve calisma ayarlarini cozer."""
    baglam = baglam or yukle()
    veri = baglam["veri"]
    baz = baglam["baz_dir"]

    env_cmd = os.environ.get("TAKTIK_HF_KOMUT", "").strip()
    if env_cmd:
        ham = _komut_bol(env_cmd)
        kaynak = "TAKTIK_HF_KOMUT"
        cmd_baz = None
    elif veri.get("hyperframes_komut"):
        ham = _komut_bol(veri.get("hyperframes_komut"))
        kaynak = str(baglam["dosya"])
        cmd_baz = baz
    else:
        ham = list(VARSAYILAN_HF_KOMUT)
        kaynak = "varsayilan (npx)"
        cmd_baz = None

    if not ham:
        if zorunlu:
            sys.exit(
                "HATA: HyperFrames komutu bos.\n"
                "  ayarlar.json icinde \"hyperframes_komut\" (or. [\"npx\", \"--yes\", \"hyperframes@0.9.25\"]) "
                "veya TAKTIK_HF_KOMUT tanimlayin."
            )
        return None

    py_str = python_yolu(baglam)
    komut = [py_str if tok == "{python}" else tok for tok in ham]

    exe = _calistirilabilir_bul(komut[0], cmd_baz)
    if not exe:
        if zorunlu:
            sys.exit(
                f"HATA: HyperFrames calistirilabilir dosyasi bulunamadi: '{komut[0]}' (kaynak: {kaynak}).\n"
                "  Cozum:\n"
                "    1. Node.js (npx) kurup PATH'e ekleyin (varsayilan: npx --yes hyperframes@0.9.25),\n"
                "    2. Veya ayarlar.json icinde \"hyperframes_komut\" alanini kendi HyperFrames CLI "
                "komutunuza gore ayarlayin,\n"
                "    3. Veya TAKTIK_HF_KOMUT ortam degiskenini kullanin.\n"
                "  Ayrintilar icin README.md dosyasina bakin."
            )
        return None
    komut[0] = exe

    # Komut bir .py betigi cagiriyorsa dosyanin varligini denetle ve goreliyse coz
    py_var = False
    for i in range(1, len(komut)):
        if komut[i].lower().endswith(".py"):
            py_var = True
            sp = _yol_coz(komut[i], cmd_baz)
            if not sp.is_file():
                if zorunlu:
                    sys.exit(f"HATA: HyperFrames komutundaki Python betigi bulunamadi: {sp}")
                return None
            komut[i] = str(sp)

    bicim_ham = (
        os.environ.get("TAKTIK_HF_BICIM", "").strip()
        or str(veri.get("hyperframes_bicim", "") or "").strip()
        or "otomatik"
    ).lower()
    if bicim_ham == "otomatik":
        bicim = "sarmalayici" if py_var else "cli"
    elif bicim_ham in ("cli", "sarmalayici"):
        bicim = bicim_ham
    else:
        sys.exit(f"HATA: Gecersiz hyperframes_bicim='{bicim_ham}' (gecerli: otomatik, cli, sarmalayici).")

    w_raw = os.environ.get("TAKTIK_HF_WORKERS", "").strip() or veri.get("hyperframes_workers", 4)
    try:
        workers = max(1, int(w_raw))
    except (TypeError, ValueError):
        workers = 4

    tel_raw = os.environ.get("TAKTIK_HF_TELEMETRI_KAPALI", "").strip()
    telemetri_kapali = _bool_oku(
        tel_raw if tel_raw else veri.get("hyperframes_telemetri_kapali", True),
        varsayilan=True,
    )

    return {
        "komut": komut,
        "bicim": bicim,
        "workers": workers,
        "telemetri_kapali": telemetri_kapali,
        "kaynak": kaynak,
    }


def hyperframes_env(baglam=None, hf_ayar=None):
    """HyperFrames alt sureci icin ortam degiskenleri (ffmpeg/ffprobe + telemetri kapama)."""
    baglam = baglam or yukle()
    env = os.environ.copy()
    if hf_ayar is None or hf_ayar.get("telemetri_kapali", True):
        env.update(SAFE_HF_ENV)
    ff = ffmpeg_yolu(baglam, zorunlu=False)
    fp = ffprobe_yolu(baglam, zorunlu=False)
    if ff:
        env["HYPERFRAMES_FFMPEG_PATH"] = ff
        ff_dir = str(Path(ff).resolve().parent)
        env["PATH"] = ff_dir + os.pathsep + env.get("PATH", "")
    if fp:
        env["HYPERFRAMES_FFPROBE_PATH"] = fp
    return env


def _paket_surumu(ad):
    try:
        return importlib_metadata.version(ad)
    except importlib_metadata.PackageNotFoundError:
        return None


def kontrol_raporu(ayar_yolu=None):
    """Kurulum ve arac durumunu yazdirir; temel araclar hazirsa 0, eksikler varsa 1 doner."""
    utf8_konsol()
    baglam = yukle(ayar_yolu)
    print("Futbol Taktik Masasi — Ortam ve Kurulum Kontrolu")
    print("=" * 56)
    print(f"Ayar dosyasi : {baglam['dosya'] or '(yok — ortam degiskenleri ve PATH kullaniliyor)'}")
    print(f"Python       : {sys.executable} ({sys.version.split()[0]})")

    eksik_temel = False

    fw = _paket_surumu("faster-whisper")
    pil = _paket_surumu("Pillow")
    npy = _paket_surumu("numpy")
    print(f"faster-whisper: {('TAMAM (' + fw + ')') if fw else 'EKSIK (canli odada mikrofon ve ses_coz.py icin: pip install -r requirements.txt)'}")
    print(f"Pillow (PIL) : {('TAMAM (' + pil + ')') if pil else 'EKSIK (fotograftan 3D ve kontrol sayfasi icin: pip install -r requirements.txt)'}")
    print(f"numpy        : {('TAMAM (' + npy + ')') if npy else 'EKSIK (fotograftan 3D ve canli oda icin: pip install -r requirements.txt)'}")

    ff = ffmpeg_yolu(baglam, zorunlu=False)
    fp = ffprobe_yolu(baglam, zorunlu=False)
    print(f"ffmpeg       : {ff if ff else 'EKSIK (ses cozme ve sesli MP4 icin gerekli)'}")
    print(f"ffprobe      : {fp if fp else 'EKSIK (MP3/M4A sure olcumu icin onerilir)'}")
    if not ff:
        eksik_temel = True

    mdl = whisper_model_klasoru(baglam, zorunlu=False)
    if mdl:
        mb = (mdl / "model.bin").stat().st_size / (1024 * 1024)
        print(f"Whisper model: {mdl} ({mb:.0f} MB)")
        if not whisper_model_klasoru(baglam, secim="small", zorunlu=False):
            print("               Not: small modeli yok; canli oda bu modelle calisir ama gec cevap verir (README, Adim 4).")
    else:
        print("Whisper model: EKSIK (canli odada mikrofon ve ses_coz.py icin gerekli: README, Adim 4, small 484 MB)")

    hf = hyperframes_ayari(baglam, zorunlu=False)
    if hf:
        print(f"HyperFrames  : {' '.join(hf['komut'])}  [bicim={hf['bicim']}, workers={hf['workers']}, kaynak={hf['kaynak']}]")
    else:
        print("HyperFrames  : EKSIK (lint, kontrol karesi ve MP4 render icin gerekli)")
        eksik_temel = True

    gsap = SKILL_DIR / "templates" / "gsap.min.js"
    print(f"gsap.min.js  : {'TAMAM (' + str(gsap) + ')' if gsap.is_file() else 'EKSIK (derle.py icin templates/gsap.min.js gerekli; LISANSLAR.md)'}")
    if not gsap.is_file():
        eksik_temel = True

    print("=" * 56)
    if eksik_temel:
        print("SONUC: Temel kurulumda eksik var. Yukaridaki EKSIK satirlar icin README.md'ye bakin.")
        return 1
    if not fw or not mdl or not pil or not npy:
        print("SONUC: KURULUM TAMAMLANMADI. Yukaridaki EKSIK satirlar:")
        if not fw or not pil or not npy:
            print("       Python paketi eksik: 'pip install -r requirements.txt' calistirin (README, Adim 1).")
        if not mdl:
            print("       Konusma modeli eksik: canli odada mikrofon calismaz, komutlar yalniz yazilir. README, Adim 4'teki small modelini indirin.")
        print("       Yalniz mac videosu (mac_videosu.py) yapacaksaniz konusma modeli gerekmez.")
        return 0
    print("SONUC: Tum araclar ve paketler hazir.")
    return 0


def kaydet(ayar_yolu=None):
    """Kurulumun son adimi: bulunan yollari ~/.futbol-taktik-masasi/ icine tam yol olarak yazar.

    Skill baska bir klasore kopyalaninca da Python, ffmpeg ve konusma modeli buradan bulunur.
    Orada duran ayarlar (veri anahtari, marka, komut) korunur; hicbir ayarin degeri ekrana basilmaz.
    """
    baglam = yukle(ayar_yolu)
    ev = Path.home() / ".futbol-taktik-masasi"
    dosya = ev / "ayarlar.json"
    dolu = lambda d: {k: v for k, v in d.items() if v not in ("", None, [])}  # noqa: E731
    veri = {**dolu(baglam["veri"]), **dolu(yukle(dosya)["veri"] if dosya.is_file() else {})}
    veri["python"] = Path(sys.executable).as_posix()
    for ad, yol in (("ffmpeg", ffmpeg_yolu(baglam, zorunlu=False)), ("ffprobe", ffprobe_yolu(baglam, zorunlu=False))):
        if yol:
            veri[ad] = Path(yol).as_posix()
    model = whisper_model_klasoru(baglam, secim="small", zorunlu=False) or whisper_model_klasoru(baglam, zorunlu=False)
    if model:
        veri["modeller_klasoru"] = model.parent.as_posix()
    elif str(veri.get("modeller_klasoru", "")).startswith("."):
        veri["modeller_klasoru"] = _yol_coz(veri["modeller_klasoru"], baglam["baz_dir"]).as_posix()
    ev.mkdir(parents=True, exist_ok=True)
    dosya.write_text(json.dumps(veri, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    (ev / "python.txt").write_text(veri["python"] + "\n", encoding="utf-8")
    print(f"Yollar kaydedildi: {dosya}")
    if sys.prefix == sys.base_prefix:
        print("UYARI: Bu Python sanal ortam degil. Komutu .venv icindeki Python ile calistirin (README, Adim 1).")
    return str(dosya)


def main():
    ap = argparse.ArgumentParser(description="Futbol Taktik Masasi ayar ve kurulum kontrol araci")
    ap.add_argument("--ayar", default=None, help="ayarlar.json dosya yolu")
    ap.add_argument("--kontrol", action="store_true", help="Tum arac ve paketlerin durumunu yazdir")
    ap.add_argument("--kaydet", action="store_true", help="Bulunan yollari ~/.futbol-taktik-masasi/ icine yaz, sonra durumu yazdir")
    args = ap.parse_args()
    if args.kaydet:
        args.ayar = kaydet(args.ayar)
    sys.exit(kontrol_raporu(args.ayar))


if __name__ == "__main__":
    main()
