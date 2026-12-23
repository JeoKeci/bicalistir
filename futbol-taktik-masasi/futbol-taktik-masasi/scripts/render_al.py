"""HyperFrames lint, kontrol karesi (snapshot + kontakt sayfa) ve final render/ses miks araci.

HyperFrames komutu ve ffmpeg yolu ayarlar.json, TAKTIK_* ortam degiskenleri veya sistem PATH'inden
cozulur (scripts/ayarlar.py). Varsayilan HyperFrames komutu: npx --yes hyperframes@0.9.25.

Kullanim:
  python render_al.py <derleme_dir> --check-only [--ayar ayarlar.json]
  python render_al.py <derleme_dir> --snapshots auto
  python render_al.py <derleme_dir> --snapshots 1,6,13,20,26,32
  python render_al.py <derleme_dir> --render [--draft] [--audio ses.wav] [-o cikti.mp4] [-- <ek HF argumani>]

Kural: butun kontroller (lint + kontrol kareleri) render'dan once yapilir. Final render'dan sonra
yalniz ses miksi ve teslim kalir; videoyu kullanici izler.
"""

import argparse
import json
import math
import shutil
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import ayarlar  # noqa: E402

ayarlar.utf8_konsol()

LABEL_BUCKET = 0.4  # templates/pitch_engine.js'teki LABEL_BUCKET ile ayni olmali
FPS = 30
QUALITY = "delivery"


def _echo(s):
    """Windows cp1254 konsolunda ozel karakterlerde hata vermeden satir yazdirir."""
    try:
        print(s, flush=True)
    except UnicodeEncodeError:
        enc = sys.stdout.encoding or "ascii"
        print(s.encode(enc, "replace").decode(enc), flush=True)


def _json_cikar(metin):
    """CLI ciktisindaki ilk JSON nesnesini ayiklar."""
    bas = metin.find("{")
    if bas < 0:
        return None
    try:
        return json.loads(metin[bas:])
    except json.JSONDecodeError:
        return None


def hf_lint(hf_ayar, hf_dir, env):
    """HyperFrames lint calistirir; {"errors", "warnings", "infos", "findings"} doner."""
    if hf_ayar["bicim"] == "sarmalayici":
        cmd = [*hf_ayar["komut"], "lint", str(hf_dir), "--json"]
        cwd = None
    else:
        cmd = [*hf_ayar["komut"], "lint", ".", "--json"]
        cwd = hf_dir
    r = subprocess.run(cmd, cwd=cwd, env=env, capture_output=True)
    out = r.stdout.decode("utf-8", "replace")
    data = _json_cikar(out)
    if data is None:
        err_satirlar = (r.stderr.decode("utf-8", "replace").strip().splitlines()
                        or out.strip().splitlines()
                        or ["cikti yok"])
        raise RuntimeError(f"HyperFrames lint JSON donmedi (exit={r.returncode}): {err_satirlar[-1]}")
    keep = ("severity", "code", "message", "selector", "fixHint", "line", "elementId")
    return {
        "errors": int(data.get("errorCount", data.get("errors", 0))),
        "warnings": int(data.get("warningCount", data.get("warnings", 0))),
        "infos": int(data.get("infoCount", data.get("infos", 0))),
        "findings": [{k: f[k] for k in keep if k in f} for f in data.get("findings", [])],
    }


def hf_snapshot(hf_ayar, hf_dir, times, snap_dir, env, sure=None):
    """Belirtilen saniyelerde PNG kontrol kareleri alir; zaman sirali Path listesi doner."""
    snap_dir = Path(snap_dir).resolve()
    snap_dir.mkdir(parents=True, exist_ok=True)
    at = ",".join(f"{float(t):.4f}".rstrip("0").rstrip(".") if float(t) else "0" for t in times)
    if hf_ayar["bicim"] == "sarmalayici":
        cmd = [*hf_ayar["komut"], "snapshot", str(hf_dir), "--at", at, "-o", str(snap_dir), "--", "--json"]
        cwd = None
    else:
        cmd = [*hf_ayar["komut"], "snapshot", ".", "--at", at, "--no-end", "-o", str(snap_dir), "--json"]
        cwd = hf_dir
    if sure:
        cmd += ["--timeout", str(sure)]
    r = subprocess.run(cmd, cwd=cwd, env=env, capture_output=True)
    out = r.stdout.decode("utf-8", "replace")
    data = _json_cikar(out) or {}
    if r.returncode != 0 or not data.get("ok", False):
        err_satirlar = (r.stderr.decode("utf-8", "replace").strip().splitlines()
                        or out.strip().splitlines()
                        or ["cikti yok"])
        raise RuntimeError(f"HyperFrames snapshot basarisiz (exit={r.returncode}): {err_satirlar[-1]}")
    frames = sorted(data.get("frames", []), key=lambda f: f["time"])
    return [Path(f["path"]) for f in frames]


def hf_render(hf_ayar, hf_dir, out_mp4, draft, strict, log_path, env, extra=()):
    """Sessiz MP4 render alir; ciktisi hem ekrana hem work/render.txt'ye yazilir."""
    out_mp4 = Path(out_mp4).resolve()
    out_mp4.parent.mkdir(parents=True, exist_ok=True)
    log_path = Path(log_path).resolve()
    log_path.parent.mkdir(parents=True, exist_ok=True)

    if hf_ayar["bicim"] == "sarmalayici":
        cmd = [*hf_ayar["komut"], "render", str(hf_dir), "-o", str(out_mp4)]
        if draft:
            cmd.append("--draft")
        if strict:
            cmd.append("--strict")
        if extra:
            cmd += ["--", *extra]
        cwd = None
        # Sarmalayici kendi gunlugunu tutabilir; ciktiyi ekrana aktarip exit kodunu dondur
        p = subprocess.Popen(cmd, cwd=cwd, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        try:
            for raw in p.stdout:
                _echo(raw.decode("utf-8", "replace").rstrip("\r\n"))
            p.wait()
        except KeyboardInterrupt:
            p.terminate()
            p.wait()
            raise
        return p.returncode

    workers = hf_ayar.get("workers", 4)
    cmd = [
        *hf_ayar["komut"], "render",
        "-f", str(FPS),
        "-q", "draft" if draft else QUALITY,
        "-w", str(workers),
        "-o", str(out_mp4),
    ]
    if strict:
        cmd.append("--strict")
    cmd += list(extra)

    head = (
        f"# render_al.py {datetime.now():%Y-%m-%d %H:%M:%S}  cwd {hf_dir}\n"
        f"# {subprocess.list2cmdline(cmd)}\n"
        f"# ffmpeg {env.get('HYPERFRAMES_FFMPEG_PATH', '(PATH)')}\n"
    )
    t0 = time.time()
    with open(log_path, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(head)
        _echo(head.rstrip("\n"))
        p = subprocess.Popen(cmd, cwd=hf_dir, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        try:
            for raw in p.stdout:
                s = raw.decode("utf-8", "replace").rstrip("\r\n")
                fh.write(s + "\n")
                fh.flush()
                _echo(s)
            p.wait()
        except KeyboardInterrupt:
            p.terminate()
            p.wait()
            fh.write("# interrupted\n")
            raise
        tail = f"# exit {p.returncode} after {time.time() - t0:.0f} s -> {out_mp4}"
        fh.write(tail + "\n")
    _echo(f"{tail}\n# log {log_path}")
    return p.returncode


def auto_snapshot_times(scenario, max_frames=12):
    """Her olayin 'oturdugu' an (ok cizildi, kosu bitti, alan tarandi, pas vardi...) + son kare."""
    meta = scenario.get("meta", {})
    dur = float(meta.get("duration", 30.0))
    cands = []
    for ev in scenario.get("events", []):
        t = float(ev.get("t", 0))
        typ = ev.get("type")
        if typ == "place_player":
            cands.append(t + float(ev.get("duration", 0.5)) + 0.25)
        elif typ == "place_team":
            n = len(ev.get("players") or []) or 11
            cands.append(t + float(ev.get("stagger", 0.05)) * n + 0.7)
        elif typ == "set_formation":
            cands.append(t + float(ev.get("duration", 1.25)) + 0.3)
        elif typ == "run_arrow":
            cands.append(t + float(ev.get("run_delay_sec", 0.4)) + float(ev.get("run_duration_sec", 1.5)) + 0.25)
        elif typ == "move_player":
            cands.append(t + float(ev.get("duration", 1.0)) + 0.2)
        elif typ == "highlight_zone":
            extra = float(ev.get("clear_duration", 0.85)) if ev.get("clear_opponents") else 0.0
            cands.append(t + max(float(ev.get("fade_in", 0.6)), extra) + 0.3)
        elif typ == "pass_ball":
            cands.append(t + float(ev.get("duration", 0.85)) + 0.15)
        elif typ in ("link_players", "callout"):
            cands.append(t + 0.6)
        elif typ == "camera_focus":
            cands.append(t + float(ev.get("duration", 1.0)) + 0.2)
        elif typ == "phase_banner":
            cands.append(t + 0.8)
        elif typ == "data_card":
            cands.append(t + min(1.7, float(ev.get("duration", 4.5)) - 0.4))
    cands.append(dur - 0.3)
    cands = sorted(min(max(0.2, c), dur - 0.05) for c in cands)

    merged = []
    grup_basi = None
    for c in cands:
        if merged and (c - grup_basi < 1.2 or (c - merged[-1] < 0.5 and c - grup_basi < 2.0)):
            merged[-1] = c
        else:
            merged.append(c)
            grup_basi = c
    if len(merged) > max_frames:
        step = (len(merged) - 1) / (max_frames - 1)
        merged = [merged[round(i * step)] for i in range(max_frames)]

    oturmus = []
    for c in merged:
        r = c % LABEL_BUCKET
        if r > LABEL_BUCKET / 2:
            c = c - r + LABEL_BUCKET + 0.02
        oturmus.append(round(min(c, dur - 0.05), 2))
    return sorted(set(oturmus))


def make_contact_sheet(pngs, times, out_jpg):
    try:
        from PIL import Image, ImageDraw
    except ImportError:
        sys.exit(
            "HATA: Pillow (PIL) paketi yuklu degil; kontakt sayfa olusturulamadi.\n"
            "  Kurulum: pip install -r requirements.txt"
        )
    if not pngs:
        return
    sample = Image.open(pngs[0])
    is_vert = sample.height > sample.width
    cols = min(len(pngs), 4 if is_vert else 3)
    rows = math.ceil(len(pngs) / cols)
    tw = 360 if is_vert else 640
    th = int(tw * sample.height / sample.width)
    pad = 12
    sheet = Image.new("RGB", (cols * tw + (cols + 1) * pad, rows * th + (rows + 1) * pad), (10, 14, 18))
    draw = ImageDraw.Draw(sheet)

    for idx, (p, tm) in enumerate(zip(pngs, times)):
        im = Image.open(p).convert("RGB").resize((tw, th), Image.Resampling.LANCZOS)
        r, c = divmod(idx, cols)
        x = pad + c * (tw + pad)
        y = pad + r * (th + pad)
        sheet.paste(im, (x, y))
        lbl = f"t={tm:.2f}s"
        draw.rectangle([x + tw - 104, y + th - 30, x + tw - 6, y + th - 6], fill=(11, 17, 20))
        draw.text((x + tw - 96, y + th - 25), lbl, fill=(212, 255, 42))

    sheet.save(out_jpg, quality=90)
    print(f"Kontakt sayfa: {out_jpg}")


def render_ayari(derleme):
    """3D projeler (tekrar3d.py, sahne3d.py) <derleme_dir>/render_ayar.json yazar: {"isci": 2, "hazir_ms": 240000}.
    Sahne ekran kartinda kuruldugu icin az isci ve uzun hazirlik suresi ister. Dosya yoksa varsayilanlar kalir."""
    p = Path(derleme) / "render_ayar.json"
    if not p.is_file():
        return []
    a = json.loads(p.read_text(encoding="utf-8"))
    ek = []
    if a.get("isci"):
        ek += ["-w", str(int(a["isci"]))]
    if a.get("hazir_ms"):
        ek += ["--player-ready-timeout", str(int(a["hazir_ms"]))]
    return ek


def kare_suresi(derleme):
    """Kontrol karesinde sahnenin kurulmasi icin beklenecek sure (ms, HyperFrames ust siniri 170 sn); 3D proje degilse None."""
    p = Path(derleme) / "render_ayar.json"
    ms = json.loads(p.read_text(encoding="utf-8")).get("hazir_ms") if p.is_file() else None
    return min(int(ms), 170000) if ms else None


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    extra = []
    if "--" in argv:
        idx = argv.index("--")
        argv, extra = argv[:idx], argv[idx + 1:]

    ap = argparse.ArgumentParser(description="Futbol Taktik Masasi HyperFrames kontrol ve render araci")
    ap.add_argument("derleme_dir", help="derle.py cikti klasoru (icinde hf/ bulunan)")
    ap.add_argument("--check-only", action="store_true", help="Yalnizca HyperFrames lint calistir")
    ap.add_argument("--snapshots", default=None,
                    help="'auto' ya da virgulle ayrilmis saniyeler (orn: 2,8,15,24,30)")
    ap.add_argument("--render", action="store_true", help="Final sessiz MP4 + opsiyonel ses birlestirme")
    ap.add_argument("--draft", action="store_true", help="Hizli taslak render (-q draft, yuklemek icin degil)")
    ap.add_argument("--audio", default=None, help="Videoya eklenecek ses dosyasi")
    ap.add_argument("--no-norm", action="store_true", help="Sesi -14 LUFS normalize etmeden ekle")
    ap.add_argument("-o", "--output", default=None, help="Final MP4 yolu")
    ap.add_argument("--ayar", default=None, help="ayarlar.json dosya yolu (istege bagli)")
    args = ap.parse_args(argv)

    baglam = ayarlar.yukle(args.ayar)
    hf_ayar = ayarlar.hyperframes_ayari(baglam, zorunlu=True)
    env = ayarlar.hyperframes_env(baglam, hf_ayar)

    derleme = Path(args.derleme_dir).resolve()
    hf_dir = derleme / "hf"
    if not (hf_dir / "index.html").is_file():
        print(f"HATA: {hf_dir / 'index.html'} bulunamadi.", file=sys.stderr)
        sys.exit(1)

    # 1. Her zaman once lint
    try:
        lint_res = hf_lint(hf_ayar, hf_dir, env)
    except RuntimeError as exc:
        sys.exit(f"HATA: {exc}")
    errs = lint_res.get("errors", 0)
    warns = lint_res.get("warnings", 0)
    print(f"LINT: errors={errs}, warnings={warns}")
    for f in lint_res.get("findings", []):
        print(f"  [{f.get('severity')}] {f.get('code')}: {f.get('message')}")
    if errs > 0:
        sys.exit(1)
    if args.check_only and not args.snapshots and not args.render:
        return

    # 2. Kontrol kareleri
    if args.snapshots:
        if args.snapshots.strip().lower() == "auto":
            scen_path = derleme / "taktik_senaryo_derlenen.json"
            if not scen_path.is_file():
                sys.exit(f"HATA: {scen_path} yok; once derle.py calistir.")
            times = auto_snapshot_times(json.loads(scen_path.read_text(encoding="utf-8")))
            print("Otomatik kontrol anlari: " + ", ".join(f"{x:g}" for x in times))
        else:
            times = [float(x.strip()) for x in args.snapshots.split(",") if x.strip()]
        snap_dir = derleme / "work" / "snap"
        try:
            pngs = hf_snapshot(hf_ayar, hf_dir, times, snap_dir, env, kare_suresi(derleme))
        except RuntimeError as exc:
            sys.exit(f"HATA: {exc}")
        print(f"Snapshot alindi: {len(pngs)} kare -> {snap_dir}")
        make_contact_sheet(pngs, times, derleme / "work" / "kontrol_ozet.jpg")

    # 3. Render + Ses Miks
    if args.render:
        out_dir = derleme / "out"
        out_dir.mkdir(parents=True, exist_ok=True)
        silent_mp4 = out_dir / ("draft_silent.mp4" if args.draft else "silent.mp4")
        rc = hf_render(
            hf_ayar, hf_dir, silent_mp4,
            draft=args.draft, strict=True,
            log_path=derleme / "work" / "render.txt",
            env=env, extra=[*render_ayari(derleme), *extra],
        )
        if rc != 0:
            print(f"HATA: HyperFrames render basarisiz (exit={rc})", file=sys.stderr)
            sys.exit(rc)
        print(f"Sessiz render tamam: {silent_mp4}")

        final_mp4 = Path(args.output).resolve() if args.output else (out_dir / "taktik_masasi.mp4")
        final_mp4.parent.mkdir(parents=True, exist_ok=True)

        audio_src = Path(args.audio).resolve() if args.audio else None
        if args.audio and not (audio_src and audio_src.is_file()):
            sys.exit(f"HATA: ses dosyasi bulunamadi: {audio_src}")
        if audio_src:
            ff = ayarlar.ffmpeg_yolu(baglam, zorunlu=True)
            # apad: ses videodan kisaysa sessizlikle uzar; -shortest boylece videonun sonunu kesmez
            filt = "apad" if args.no_norm else "loudnorm=I=-14:TP=-1.5:LRA=4.5,apad"
            cmd = [
                ff, "-y", "-v", "error",
                "-i", str(silent_mp4),
                "-i", str(audio_src),
                "-map", "0:v:0", "-map", "1:a:0",
                "-c:v", "copy",
                "-af", filt,
                "-c:a", "aac", "-b:a", "192k", "-ar", "48000",
                "-shortest",
                "-movflags", "+faststart",
                str(final_mp4)
            ]
            subprocess.run(cmd, check=True)
            print(f"Ses birlestirildi ({'normalize yok' if args.no_norm else '-14 LUFS'}): {final_mp4}")
        else:
            if silent_mp4 != final_mp4:
                shutil.copy2(silent_mp4, final_mp4)
            print(f"Final MP4 hazir (sessiz): {final_mp4}")


if __name__ == "__main__":
    main()
