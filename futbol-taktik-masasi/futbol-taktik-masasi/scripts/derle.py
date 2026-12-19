"""taktik_senaryo.json dosyasini hem HyperFrames projesine (hf/) hem de
tarayicida sesle senkron calisan etkilesimli onizleyiciye (onizleme.html) derler.

Kullanim:
  python derle.py <taktik_senaryo.json> -o <derleme_dir> [--theme ...] [--aspect ...] [--chroma]
                  [--audio ses.wav] [--transkript transkript_kelime.json] [--max-words 7]
                  [--ayar ayarlar.json]

--transkript: altyazilar ses_coz.py ciktisindaki kelime zamanlarindan kurulur (senaryodaki "captions" yerine).
  Senaryodaki "caption_fixes" ({"Grimhut": "Greenwood"}) kelimelere uygulanir; oyuncu adlari otomatik vurgulanir.
--audio: onizlemeye baglanir; suresi meta.duration ile karsilastirilir.
"""

import argparse
import html
import json
import re
import shutil
import subprocess
import sys
import wave
from pathlib import Path

SKILL_DIR = Path(__file__).resolve().parent.parent
TPL_DIR = SKILL_DIR / "templates"

sys.path.insert(0, str(Path(__file__).resolve().parent))
import ayarlar  # noqa: E402
import senaryo_dogrula  # noqa: E402
from ses_coz import altyazi_bloklari  # noqa: E402

ayarlar.utf8_konsol()

NOKTALAMA = ".,?!;:…\"'“”‘’()"


def script_json(obj):
    """<script> icine gomulecek JSON; metinde '</script>' gecse bile etiketi kapatmaz."""
    return json.dumps(obj, ensure_ascii=False).replace("</", "<\\/")


def ses_suresi(path, baglam):
    """Ses suresi (sn): .wav icin wave modulu, digerleri icin ffprobe (ayarlar.json / PATH). Olmazsa None."""
    try:
        if path.suffix.lower() == ".wav":
            with wave.open(str(path), "rb") as w:
                return w.getnframes() / float(w.getframerate())
    except (wave.Error, EOFError):
        pass
    probe = ayarlar.ffprobe_yolu(baglam, zorunlu=False)
    if not probe:
        return None
    try:
        out = subprocess.run([probe, "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(path)],
                             capture_output=True, text=True, check=True).stdout.strip()
        return float(out)
    except (subprocess.CalledProcessError, ValueError):
        return None


def oyuncu_adlari(scenario):
    """Altyazida vurgulanacak adlar: senaryoda elle verilen oyuncu etiketleri (otomatik mevki adlari haric)."""
    adlar = []
    for p in scenario.get("initial_players", []):
        adlar.append(p.get("label"))
    for ev in scenario.get("events", []):
        if ev.get("type") == "place_player":
            adlar.append(ev.get("label"))
        elif ev.get("type") == "place_team":
            adlar += [cp.get("label") for cp in ev.get("players", [])]
    out = []
    for a in adlar:
        if a and len(a) >= 3 and a not in out:
            out.append(a)
    return out


def duzelt(tok, fixes):
    """'Grimhut,' -> 'Greenwood,' (noktalama korunur, buyuk/kucuk harf duyarsiz)."""
    m = re.match(rf"^([{re.escape(NOKTALAMA)}]*)(.*?)([{re.escape(NOKTALAMA)}]*)$", tok)
    bas, govde, son = m.group(1), m.group(2), m.group(3)
    for yanlis, dogru in fixes.items():
        if govde.casefold() == yanlis.casefold():
            return bas + dogru + son, True
    return tok, False


def transkript_altyazilari(tr_path, scenario, max_words):
    data = json.loads(Path(tr_path).read_text(encoding="utf-8"))
    words = [dict(w) for seg in data.get("segments", []) for w in (seg.get("words") or [])]
    fixes = scenario.get("caption_fixes") or {}
    n_fix = 0
    for w in words:
        w["w"], ok = duzelt(w["w"], fixes)
        n_fix += ok
    caps = altyazi_bloklari(words, max_words=max_words)
    adlar = oyuncu_adlari(scenario)
    for c in caps:
        metin = c["text"].casefold()
        c["highlights"] = [a for a in adlar if a.casefold() in metin]
    return caps, n_fix, data


# HyperFrames fontu gomerken harf alt kumesini sayfanin metninden cikarir; <script> icindeki senaryo
# metni sayilmaz. Etiketleri motor sonradan cizdigi icin kumede olmayan harf yedek fonta duser.
# Gorunmez harf blogu Turkce ve Avrupa adlarindaki harfleri ve senaryodaki butun yazilari sayfaya koyar.
HARF_SETI = (
    "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789"
    " .,:;!?'\"()[]{}<>/\\|-_+=*&%$#@^~`"
    "ÇĞİÖŞÜçğıöşü"
    "ÀÁÂÃÄÅÆÈÉÊËÌÍÎÏÑÒÓÔÕØÙÚÛÝÞßàáâãäåæèéêëìíîïñòóôõøùúûýþÿÐð"
    "ĀāĂăĄąĆćČčĎďĐđĒēĖėĘęĚěĪīĮįĽľŁłŃńŇňŌōŐőŒœŘřŚśŠšŢţŤťŪūŮůŰűŲųŸŹźŻżŽžȘșȚț"
    "·•→←↑↓–—…“”‘’«»°×"
)


def _metinler(obj, out):
    if isinstance(obj, str):
        out.add(obj)
    elif isinstance(obj, dict):
        for k, v in obj.items():
            if not str(k).startswith("_"):
                _metinler(v, out)
    elif isinstance(obj, list):
        for v in obj:
            _metinler(v, out)


def harf_blogu(scenario):
    metinler = set()
    _metinler(scenario, metinler)
    harfler = set(HARF_SETI) | {ch for m in metinler for ch in m if ch.isprintable()}
    s = html.escape("".join(sorted(harfler)))
    return (
        '<div aria-hidden="true" data-taktik-harfler style="position:absolute;left:0;top:0;width:1px;'
        'height:1px;overflow:hidden;opacity:0;pointer-events:none">'
        f"<span style=\"font-family:'JetBrains Mono','Consolas',monospace;font-weight:700\">{s}</span>"
        f"<span style=\"font-family:'Inter','Segoe UI',sans-serif;font-weight:700\">{s}</span>"
        "</div>"
    )


def yerel_fontlar(assets):
    """Yerel tam Türkçe glifler. HF'nin dinamik metinden font alt kümesi çıkarmasına güvenme."""
    paths = [TPL_DIR / "fonts"] + [root / "fonts" for root in SKILL_DIR.parents if (root / "Recut").is_dir()]
    directory = next((folder for folder in paths if all((folder / name).is_file()
                      for name in ("Inter.ttf","JetBrainsMono.ttf"))), None)
    if not directory:
        return
    css_path = assets / "themes.css"
    js_path = assets / "pitch_engine.js"
    css = css_path.read_text(encoding="utf-8")
    js = js_path.read_text(encoding="utf-8")
    for name, family, alias, top in (("Inter.ttf","Inter","TaktikSans",900),
                                      ("JetBrainsMono.ttf","JetBrains Mono","TaktikMono",800)):
        shutil.copy2(directory / name, assets / name)
        css = css.replace('"'+family+'"','"'+alias+'"')
        js = js.replace('"'+family+',','"'+alias+',')
        css = ("@font-face{font-family:'%s';src:url('%s') format('truetype');"
               "font-weight:100 %d;font-style:normal;font-display:block;}\n" % (alias,name,top)) + css
    css_path.write_text(css,encoding="utf-8")
    js_path.write_text(js,encoding="utf-8")
    print("Yerel yazı tipleri: Inter + JetBrains Mono (tam glif seti)")


def build_hf_html(scenario, formations, width, height, duration):
    scen_json = script_json(scenario)
    form_json = script_json(formations)
    harfler = harf_blogu(scenario)
    return f"""<!doctype html>
<html lang="tr">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width={width}, height={height}" />
<title>{html.escape(scenario.get("meta", {}).get("title", "Taktik Masası"))}</title>
<link rel="stylesheet" href="assets/themes.css" />
<script src="assets/gsap.min.js"></script>
<script src="assets/pitch_engine.js"></script>
<style>
  html, body {{ width: {width}px; height: {height}px; margin: 0; padding: 0; overflow: hidden; background: #0B1114; }}
</style>
</head>
<body>
<div id="root" data-composition-id="taktik_masasi" data-width="{width}" data-height="{height}" data-duration="{duration:.3f}" data-fps="30"></div>
{harfler}
<script>
(function() {{
  const SCENARIO = {scen_json};
  const FORMATIONS = {form_json};
  const root = document.getElementById("root");
  const engine = new window.TacticalBoardEngine(root, SCENARIO, FORMATIONS);

  const tl = gsap.timeline({{ paused: true }});
  const driver = {{ t: 0 }};
  tl.to(driver, {{ t: {duration:.3f}, duration: {duration:.3f}, ease: "none" }}, 0);
  tl.eventCallback("onUpdate", function() {{
    engine.renderAt(tl.time());
  }});
  engine.renderAt(0);

  window.__timelines = window.__timelines || {{}};
  window.__timelines["taktik_masasi"] = tl;
}})();
</script>
</body>
</html>
"""


def build_preview_html(scenario, formations, width, height, duration, audio_rel):
    scen_json = script_json(scenario)
    form_json = script_json(formations)
    audio_tag = f'<audio id="tm-audio" src="{html.escape(audio_rel)}" preload="auto"></audio>' if audio_rel else ""
    cur_theme = scenario.get("meta", {}).get("theme", "dark-cockpit")
    cur_chroma = "true" if scenario.get("meta", {}).get("chroma") else "false"
    title = html.escape(scenario.get("meta", {}).get("title", "Taktik Masası"))
    return f"""<!doctype html>
<html lang="tr">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width=device-width, initial-scale=1.0" />
<title>Önizleme — {title}</title>
<link rel="stylesheet" href="hf/assets/themes.css" />
<script src="hf/assets/pitch_engine.js"></script>
<style>
  html, body {{
    width: 100%; height: 100%; margin: 0; padding: 0;
    background: #06090B; color: #E2E8F0;
    font-family: "Inter", "Segoe UI", sans-serif;
    display: flex; flex-direction: column; overflow: hidden;
  }}
  .pv-top {{
    height: 48px; padding: 0 18px; background: #0E151B;
    border-bottom: 1px solid #1E2D38;
    display: flex; align-items: center; justify-content: space-between; gap: 12px;
    font-size: 13px; flex-shrink: 0;
  }}
  .pv-title {{ font-weight: 800; color: #D4FF2A; letter-spacing: 0.02em; }}
  .pv-group {{ display: flex; align-items: center; gap: 8px; }}
  .pv-btn {{
    padding: 6px 12px; border-radius: 8px; border: 1px solid #2A3C49;
    background: #142029; color: #E2E8F0; font-weight: 700; font-size: 12px; cursor: pointer;
  }}
  .pv-btn:hover {{ background: #1D2E3A; }}
  .pv-btn.active {{ background: #D4FF2A; color: #0B1114; border-color: #D4FF2A; }}
  .pv-viewport {{
    flex: 1; display: flex; align-items: center; justify-content: center;
    position: relative; overflow: hidden; padding: 12px;
  }}
  .pv-frame {{
    transform-origin: center center;
    box-shadow: 0 24px 80px rgba(0,0,0,0.65);
    border: 1px solid #1E2D38;
  }}
  .pv-bar {{
    height: 64px; padding: 0 20px; background: #0E151B;
    border-top: 1px solid #1E2D38;
    display: flex; align-items: center; gap: 14px; flex-shrink: 0;
  }}
  #pv-slider {{ flex: 1; accent-color: #D4FF2A; cursor: pointer; }}
  .pv-mono {{ font-family: "JetBrains Mono", Consolas, monospace; font-size: 13px; color: #94A3B8; min-width: 125px; }}
  #pv-uv {{ min-width: 135px; text-align: right; color: #D4FF2A; }}
</style>
</head>
<body>
<div class="pv-top">
  <div class="pv-title">⚽ {title}</div>
  <div class="pv-group">
    <button class="pv-btn" data-theme="dark-cockpit">Koyu Kokpit</button>
    <button class="pv-btn" data-theme="tactical-notebook">Krem Defter</button>
    <button class="pv-btn" data-theme="isometric-25d">2.5D İzometrik</button>
    <button class="pv-btn" id="btn-chroma">Yeşil Ekran</button>
  </div>
  <div class="pv-mono" id="pv-uv">u:-- v:--</div>
</div>

<div class="pv-viewport" id="pv-viewport">
  <div class="pv-frame" id="pv-frame">
    <div id="root"></div>
  </div>
</div>

<div class="pv-bar">
  <button class="pv-btn active" id="btn-play">▶ Oynat</button>
  <button class="pv-btn" id="btn-reset">↺ Başa</button>
  <input type="range" id="pv-slider" min="0" max="{duration:.3f}" step="0.02" value="0" />
  <div class="pv-mono" id="pv-time">00.00 / {duration:.2f}s</div>
  <select class="pv-btn" id="pv-speed">
    <option value="0.5">0.5×</option>
    <option value="1" selected>1.0×</option>
    <option value="1.5">1.5×</option>
  </select>
</div>
{audio_tag}

<script>
(function() {{
  const SCENARIO = {scen_json};
  const FORMATIONS = {form_json};
  const W = {width}, H = {height}, DUR = {duration:.3f};
  const root = document.getElementById("root");
  const frame = document.getElementById("pv-frame");
  const vp = document.getElementById("pv-viewport");
  const slider = document.getElementById("pv-slider");
  const timeEl = document.getElementById("pv-time");
  const uvEl = document.getElementById("pv-uv");
  const playBtn = document.getElementById("btn-play");
  const speedEl = document.getElementById("pv-speed");
  const chromaBtn = document.getElementById("btn-chroma");
  const audio = document.getElementById("tm-audio");

  let curTheme = "{cur_theme}";
  let curChroma = {cur_chroma};
  const engine = new window.TacticalBoardEngine(root, SCENARIO, FORMATIONS, {{ theme: curTheme, chroma: curChroma }});

  function fit() {{
    const s = Math.min((vp.clientWidth - 24) / W, (vp.clientHeight - 24) / H);
    frame.style.width = W + "px";
    frame.style.height = H + "px";
    frame.style.transform = `scale(${{s.toFixed(4)}})`;
  }}
  window.addEventListener("resize", fit);
  fit();

  let playing = false, curT = 0, lastPerf = 0;

  function render(t) {{
    curT = Math.max(0, Math.min(DUR, t));
    engine.renderAt(curT);
    slider.value = curT.toFixed(2);
    timeEl.textContent = `${{curT.toFixed(2).padStart(5, "0")}} / ${{DUR.toFixed(2)}}s`;
  }}

  function tick(now) {{
    if (!playing) return;
    if (audio && !audio.paused) {{
      render(audio.currentTime);
      if (audio.currentTime >= DUR) {{ setPlaying(false); return; }}
    }} else {{
      const dt = (now - lastPerf) / 1000 * Number(speedEl.value);
      lastPerf = now;
      if (curT + dt >= DUR) {{ render(DUR); setPlaying(false); return; }}
      render(curT + dt);
    }}
    requestAnimationFrame(tick);
  }}

  function setPlaying(on) {{
    playing = on;
    playBtn.textContent = on ? "⏸ Duraklat" : "▶ Oynat";
    if (audio) {{
      audio.playbackRate = Number(speedEl.value);
      if (on) {{ audio.currentTime = curT; audio.play().catch(() => {{}}); }}
      else audio.pause();
    }}
    if (on) {{ lastPerf = performance.now(); requestAnimationFrame(tick); }}
  }}

  playBtn.onclick = () => setPlaying(!playing);
  document.getElementById("btn-reset").onclick = () => {{ setPlaying(false); render(0); }};
  slider.oninput = () => {{ setPlaying(false); render(Number(slider.value)); }};
  speedEl.onchange = () => {{ if (audio) audio.playbackRate = Number(speedEl.value); }};
  window.addEventListener("keydown", e => {{
    if (e.code === "Space") {{ e.preventDefault(); setPlaying(!playing); }}
    if (e.code === "ArrowRight") {{ setPlaying(false); render(curT + 0.5); }}
    if (e.code === "ArrowLeft") {{ setPlaying(false); render(curT - 0.5); }}
  }});

  function syncButtons() {{
    document.querySelectorAll("[data-theme]").forEach(b => b.classList.toggle("active", b.dataset.theme === curTheme));
    chromaBtn.classList.toggle("active", curChroma);
  }}
  document.querySelectorAll("[data-theme]").forEach(b => {{
    b.onclick = () => {{ curTheme = b.dataset.theme; engine.setTheme(curTheme, curChroma); syncButtons(); attachHover(); }};
  }});
  chromaBtn.onclick = () => {{ curChroma = !curChroma; engine.setTheme(curTheme, curChroma); syncButtons(); attachHover(); }};
  syncButtons();

  function attachHover() {{
    if (!engine.svg) return;
    engine.svg.onmousemove = (e) => {{
      const rect = engine.svg.getBoundingClientRect();
      const sx = ((e.clientX - rect.left) / rect.width) * W;
      const sy = ((e.clientY - rect.top) / rect.height) * H;
      const uv = engine.screenToUV(sx, sy);
      uvEl.textContent = `u:${{uv[0].toFixed(0)}} v:${{uv[1].toFixed(0)}}`;
    }};
    engine.svg.onclick = (e) => {{
      const rect = engine.svg.getBoundingClientRect();
      const sx = ((e.clientX - rect.left) / rect.width) * W;
      const sy = ((e.clientY - rect.top) / rect.height) * H;
      const uv = engine.screenToUV(sx, sy);
      const s = `[${{Math.round(uv[0])}}, ${{Math.round(uv[1])}}]`;
      if (navigator.clipboard) navigator.clipboard.writeText(s).catch(() => {{}});
      uvEl.textContent = "Kopyalandı " + s;
    }};
  }}
  attachHover();
  render(0);
}})();
</script>
</body>
</html>
"""


def main():
    ap = argparse.ArgumentParser(description="taktik_senaryo.json -> HyperFrames + Onizleme derleyici")
    ap.add_argument("scenario", help="taktik_senaryo.json yolu")
    ap.add_argument("-o", "--out-dir", required=True, help="Derleme cikti klasoru")
    ap.add_argument("--theme", choices=["dark-cockpit", "tactical-notebook", "isometric-25d"], default=None)
    ap.add_argument("--aspect", choices=["16:9", "9:16"], default=None)
    ap.add_argument("--chroma", action="store_true", help="Yesil ekran arka plan modu")
    ap.add_argument("--audio", default=None, help="Onizlemeye baglanacak ses dosyasi")
    ap.add_argument("--transkript", default=None,
                    help="ses_coz.py JSON'u: altyazilar kelime zamanlarindan kurulur (senaryodaki captions yerine)")
    ap.add_argument("--max-words", type=int, default=7, help="--transkript ile altyazi blogu basina en fazla kelime")
    ap.add_argument("--ayar", default=None, help="ayarlar.json dosya yolu (istege bagli)")
    args = ap.parse_args()

    baglam = ayarlar.yukle(args.ayar)
    scen_path = Path(args.scenario).resolve()
    if not scen_path.is_file():
        print(f"[HATA]  senaryo dosyasi bulunamadi: {scen_path}", file=sys.stderr)
        sys.exit(1)

    scenario = json.loads(scen_path.read_text(encoding="utf-8"))
    scenario.setdefault("meta", {})
    if args.theme:
        scenario["meta"]["theme"] = args.theme
    if args.aspect:
        scenario["meta"]["aspect"] = args.aspect
    if args.chroma:
        scenario["meta"]["chroma"] = True

    if args.transkript:
        tr_path = Path(args.transkript).resolve()
        if not tr_path.is_file():
            print(f"[HATA]  transkript dosyasi bulunamadi: {tr_path}", file=sys.stderr)
            sys.exit(1)
        caps, n_fix, tr = transkript_altyazilari(tr_path, scenario, args.max_words)
        eski = len(scenario.get("captions") or [])
        scenario["captions"] = caps
        print(f"Altyazi: transkriptten {len(caps)} blok (model={tr.get('model', '?')}, duzeltilen kelime={n_fix}"
              + (f", senaryodaki {eski} blok yerine" if eski else "") + ")")
        if "duration" not in scenario["meta"] and caps:
            scenario["meta"]["duration"] = round(caps[-1]["end"] + 0.6, 2)
            print(f"meta.duration yoktu: transkriptten {scenario['meta']['duration']}s")

    audio_src = Path(args.audio).resolve() if args.audio else None
    if audio_src is not None:
        if not audio_src.is_file():
            print(f"[HATA]  ses dosyasi yok: {audio_src}", file=sys.stderr)
            sys.exit(1)
        a_dur = ses_suresi(audio_src, baglam)
        if a_dur is not None:
            if "duration" not in scenario["meta"]:
                scenario["meta"]["duration"] = round(a_dur, 2)
                print(f"meta.duration yoktu: ses suresi {a_dur:.2f}s kullanildi")
            m_dur = float(scenario["meta"].get("duration") or 0)
            if a_dur > m_dur + 0.3:
                print(f"[UYARI] ses {a_dur:.2f}s, meta.duration {m_dur:.2f}s: sesin son {a_dur - m_dur:.2f}s'si videoda kesilir.")
            elif m_dur > a_dur + 1.5:
                print(f"[UYARI] video sesten {m_dur - a_dur:.2f}s uzun (meta.duration {m_dur:.2f}s, ses {a_dur:.2f}s).")

    errors, warnings = senaryo_dogrula.validate(scenario)
    for w in warnings:
        print(f"[UYARI] {w}")
    if errors:
        for e in errors:
            print(f"[HATA]  {e}", file=sys.stderr)
        sys.exit(1)

    formations = json.loads((TPL_DIR / "formations.json").read_text(encoding="utf-8"))
    aspect = scenario["meta"].get("aspect", "16:9")
    width, height = (1080, 1920) if aspect == "9:16" else (1920, 1080)
    duration = float(scenario["meta"].get("duration", 30.0))

    out_dir = Path(args.out_dir).resolve()
    hf_dir = out_dir / "hf"
    assets_dir = hf_dir / "assets"
    assets_dir.mkdir(parents=True, exist_ok=True)

    # Varliklari kopyala
    for name in ("gsap.min.js", "themes.css", "pitch_engine.js"):
        src_asset = TPL_DIR / name
        if not src_asset.is_file():
            ek = " (GSAP 3.15.0 edinme adimlari icin LISANSLAR.md ve README.md'ye bakin.)" if name == "gsap.min.js" else ""
            sys.exit(f"HATA: Gerekli sablon dosyasi bulunamadi: {src_asset}{ek}")
        shutil.copy2(src_asset, assets_dir / name)

    # Tek JS dosyası çevrimdışı önizleme ve HF için aynı sırada yüklenir.
    if scenario.get("broadcast"):
        with (assets_dir / "pitch_engine.js").open("a",encoding="utf-8") as js:
            js.write("\n"+(TPL_DIR/"broadcast.js").read_text(encoding="utf-8"))
    yerel_fontlar(assets_dir)

    # Ses varsa kopyala (onizleme icin)
    audio_rel = None
    if audio_src is not None:
        dst_aud = out_dir / f"ses{audio_src.suffix.lower()}"
        if dst_aud.resolve() != audio_src:
            shutil.copy2(audio_src, dst_aud)
        audio_rel = dst_aud.name

    # HyperFrames index.html + Onizleme onizleme.html
    (hf_dir / "index.html").write_text(
        build_hf_html(scenario, formations, width, height, duration),
        encoding="utf-8"
    )
    (out_dir / "onizleme.html").write_text(
        build_preview_html(scenario, formations, width, height, duration, audio_rel),
        encoding="utf-8"
    )
    (out_dir / "taktik_senaryo_derlenen.json").write_text(
        json.dumps(scenario, ensure_ascii=False, indent=2),
        encoding="utf-8"
    )

    print(f"DERLEME TAMAM ({aspect}, {scenario['meta'].get('theme', 'dark-cockpit')}, {duration:.1f}s)")
    print(f"  HyperFrames : {hf_dir}")
    print(f"  Onizleme    : {out_dir / 'onizleme.html'}")


if __name__ == "__main__":
    main()
