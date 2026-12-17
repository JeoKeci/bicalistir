"""Ses/video dosyasindan kelime zaman damgali Turkce transkript cikarir.

Kullanim:
  python ses_coz.py <girdi_ses_veya_video> -o <cikti.json> [--start 47] [--end 78] [--lang tr]
                    [--isimler "Greenwood, Muriqi, Kante"] [--model turbo|small|<klasor>]
                    [--save-clip kesit.wav] [--ayar ayarlar.json]

- Ses bu bilgisayardan cikmaz: yerel faster-whisper modeli, yalnizca CPU (int8).
- Model ve ffmpeg yollari ayarlar.json dosyasindan, TAKTIK_* ortam degiskenlerinden veya
  sistem PATH'inden cozulur (scripts/ayarlar.py). Varsayilan model sirasi:
  faster-whisper-large-v3-turbo, yoksa faster-whisper-small.
- --isimler: oyuncu/takim adlari modele ipucu olarak verilir (hotwords); Whisper'in adlari
  bozmasini azaltir. Yine de bozulan adlar senaryoda "caption_fixes" ile duzeltilir.
"""

import argparse
import json
import re
import subprocess
import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import ayarlar  # noqa: E402

ayarlar.utf8_konsol()


def harf_sayisi(tok):
    return len(re.sub(r"[^\w]", "", tok))


def kelimeleri_temizle(words):
    """1) "Greenwood" + "'a" gibi ayri gelen ek parcalarini onceki kelimeye yapistirir.
    2) Sessizlikten sonraki ilk kelimenin baslangici Whisper'da sessizligi yutabilir; suresi harf
       sayisina gore fazla uzun kelimenin baslangici sonundan geriye tahmin edilir (ham deger s_ham'da kalir).
    3) Dizilis ve skor tek kelime olur: Whisper "dort dort iki"yi "4", "-4", "-2" diye ayri kelimeler
       verebilir. Rakamla biten kelimeden sonra gelen tire+rakam parcasi ona yapistirilir: "4-4-2", "2-1".
    Donus: (kelimeler, duzeltilen_sayisi)"""
    merged = []
    for w in words:
        if merged and w["w"][:1] in ("'", "’") and harf_sayisi(w["w"]) <= 4:
            merged[-1] = {"w": merged[-1]["w"] + w["w"], "s": merged[-1]["s"], "e": w["e"]}
        else:
            merged.append(dict(w))
    n = 0
    for w in merged:
        L = harf_sayisi(w["w"])
        if L and (w["e"] - w["s"]) > max(0.55, 0.11 * L + 0.25):
            w["s_ham"] = w["s"]
            w["s"] = round(w["e"] - (0.07 * L + 0.12), 2)
            n += 1
    out = []
    for w in merged:
        if out and re.match(r"[-–]\d", w["w"]) and re.search(r"\d$", out[-1]["w"]):
            out[-1] = dict(out[-1], w=out[-1]["w"] + w["w"], e=w["e"])
        else:
            out.append(w)
    return out, n


def uydurma_mi(seg):
    """Konusma sonundaki tek harflik ya da 0,12 sn'den kisa uydurma segmentler."""
    return harf_sayisi(seg["text"]) < 2 or (seg["end"] - seg["start"]) < 0.12


def altyazi_bloklari(words, max_words=7, max_gap=0.6, linger=0.6):
    """Kelime listesinden tek satir karaoke altyazi bloklari.
    Yeni blok: cumle sonu (. ? !), 0,6 sn'den uzun duraksama, max_words; 4+ kelimeden sonra virgulde de.
    Blok sonu bir sonraki bloga kadar en fazla 0,6 sn uzar (kisa duraksamada altyazi yanip sonmez)."""
    caps, cur = [], []

    def flush():
        if cur:
            caps.append({"start": cur[0]["s"], "end": cur[-1]["e"], "text": " ".join(w["w"] for w in cur),
                         "words": [{"w": w["w"], "s": w["s"], "e": w["e"]} for w in cur], "highlights": []})
            cur.clear()

    for w in words:
        if cur and w["s"] - cur[-1]["e"] > max_gap:
            flush()
        cur.append(w)
        son = w["w"][-1:]
        if len(cur) >= max_words or son in ".?!…" or (len(cur) >= 4 and son in ",;:"):
            flush()
    flush()
    for a, b in zip(caps, caps[1:]):
        a["end"] = round(max(a["words"][-1]["e"], min(b["start"] - 0.02, a["end"] + linger)), 2)
    if caps:
        caps[-1]["end"] = round(caps[-1]["end"] + linger, 2)
    return caps


def build_captions(segments, max_words=7):
    """Transkript JSON'undaki hazir altyazi bloklari (derle.py --transkript ayni kurali kullanir)."""
    return altyazi_bloklari([w for seg in segments for w in (seg.get("words") or [])], max_words=max_words)


def main():
    ap = argparse.ArgumentParser(description="Kelime zaman damgali konusma cozucu (yerel faster-whisper, CPU)")
    ap.add_argument("input", help="Ses veya video dosyasi (.mp3, .wav, .mp4, .m4a)")
    ap.add_argument("-o", "--output", required=True, help="Cikti JSON yolu (yanina ayni adla .txt de yazilir)")
    ap.add_argument("--start", type=float, default=None, help="Baslangic saniyesi (kesit icin)")
    ap.add_argument("--end", type=float, default=None, help="Bitis saniyesi (kesit icin)")
    ap.add_argument("--lang", default="tr", help="Dil kodu (varsayilan: tr)")
    ap.add_argument("--isimler", default=None,
                    help="Virgulle ayrilmis oyuncu/takim adlari; modele ipucu olarak verilir")
    ap.add_argument("--model", default=None,
                    help="turbo | small | model klasoru (varsayilan: turbo, yoksa small)")
    ap.add_argument("--max-words", type=int, default=7, help="Altyazi blogu basina en fazla kelime (varsayilan 7)")
    ap.add_argument("--save-clip", default=None, help="Kesit alindiysa sesi bu dosyaya da kaydet (.wav/.mp3)")
    ap.add_argument("--ayar", default=None, help="ayarlar.json dosya yolu (istege bagli)")
    args = ap.parse_args()

    inp = Path(args.input).resolve()
    if not inp.is_file():
        print(f"HATA: Girdi bulunamadi: {inp}", file=sys.stderr)
        sys.exit(1)
    if args.start is not None and args.end is not None and args.end <= args.start:
        print("HATA: --end degeri --start degerinden buyuk olmali.", file=sys.stderr)
        sys.exit(1)

    baglam = ayarlar.yukle(args.ayar)
    ffmpeg = ayarlar.ffmpeg_yolu(baglam, zorunlu=True)
    model_dir = ayarlar.whisper_model_klasoru(baglam, secim=args.model, zorunlu=True)

    out_json = Path(args.output).resolve()
    out_json.parent.mkdir(parents=True, exist_ok=True)

    kesit = []
    if args.start is not None:
        kesit += ["-ss", str(args.start)]
    kesit += ["-i", str(inp)]
    if args.end is not None:
        kesit += ["-t", f"{args.end - (args.start or 0.0):.3f}"]

    with tempfile.TemporaryDirectory() as td:
        wav_path = Path(td) / "clip_16k.wav"
        subprocess.run([ffmpeg, "-y", "-v", "error", *kesit, "-vn", "-ac", "1", "-ar", "16000", str(wav_path)],
                       check=True)

        if args.save_clip:
            clip_out = Path(args.save_clip).resolve()
            clip_out.parent.mkdir(parents=True, exist_ok=True)
            subprocess.run([ffmpeg, "-y", "-v", "error", *kesit, "-vn", "-ar", "48000", "-ac", "2", str(clip_out)],
                           check=True)
            print(f"Ses kesiti kaydedildi: {clip_out}")

        try:
            from faster_whisper import WhisperModel
        except ImportError:
            sys.exit(
                "HATA: faster-whisper paketi bu Python ortaminda yuklu degil.\n"
                "  Sanal ortami etkinlestirip su komutu calistirin:\n"
                "    pip install -r requirements.txt\n"
                "  Kontrol icin: python scripts/ayarlar.py --kontrol"
            )

        print(f"{model_dir.name} (CPU int8) yukleniyor...", flush=True)
        t0 = time.monotonic()
        model = WhisperModel(str(model_dir), device="cpu", compute_type="int8", local_files_only=True)
        isimler = [x.strip() for x in (args.isimler or "").split(",") if x.strip()]
        segs_it, info = model.transcribe(
            str(wav_path),
            language=args.lang,
            vad_filter=True,
            word_timestamps=True,
            beam_size=3,
            hotwords=", ".join(isimler) if isimler else None,
        )

        segments = []
        atilan = []
        duzeltilen = 0
        for s in segs_it:
            wlist = []
            for w in (s.words or []):
                tok = w.word.strip()
                if tok:
                    wlist.append({"w": tok, "s": round(float(w.start), 2), "e": round(float(w.end), 2)})
            wlist, n = kelimeleri_temizle(wlist)
            seg = {
                "start": wlist[0]["s"] if wlist else round(float(s.start), 2),
                "end": round(float(s.end), 2),
                "text": s.text.strip(),
                "words": wlist
            }
            if uydurma_mi(seg):
                atilan.append(seg)
                continue
            duzeltilen += n
            segments.append(seg)
        sure_sn = time.monotonic() - t0

    out_obj = {
        "source": str(inp),
        "slice": {"start": args.start, "end": args.end},
        "language": args.lang,
        "model": model_dir.name,
        "hotwords": isimler,
        "duration": round(float(info.duration), 2),
        "onset_fixed_words": duzeltilen,
        "dropped_segments": atilan,
        "segments": segments,
        "captions": build_captions(segments, max_words=args.max_words),
    }
    out_json.write_text(json.dumps(out_obj, ensure_ascii=False, indent=2), encoding="utf-8")

    # Okunabilir zaman damgali metin dosyasi: senaryo yazarken kelime saniyeleri buradan okunur
    txt_lines = [f"# model={model_dir.name}  sure={out_obj['duration']}s  ipucu={', '.join(isimler) or '-'}"]
    for seg in segments:
        txt_lines.append(f"[{seg['start']:06.2f} -> {seg['end']:06.2f}] {seg['text']}")
        if seg["words"]:
            wt = " ".join(f"{w['w']}({w['s']:.2f})" for w in seg["words"])
            txt_lines.append(f"    {wt}")
    out_txt = out_json.with_suffix(".txt")
    out_txt.write_text("\n".join(txt_lines) + "\n", encoding="utf-8")

    print(f"TAMAM: {len(segments)} cumle, ses={out_obj['duration']}s, cozme={sure_sn:.1f}s, model={model_dir.name}")
    if duzeltilen or atilan:
        print(f"  baslangici duzeltilen kelime: {duzeltilen}, atilan uydurma segment: "
              + (", ".join(repr(a['text']) for a in atilan) or "0"))
    print(f"JSON : {out_json}")
    print(f"TXT  : {out_txt}")


if __name__ == "__main__":
    main()
