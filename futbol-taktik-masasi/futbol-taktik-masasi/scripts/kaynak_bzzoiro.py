#!/usr/bin/env python3
"""Bzzoiro Sports Data (BSD) API v2 -> mac_verisi.json adaptoru.

Kullanim:
  # 1. Mac ara (Trendyol Super Lig = league_id 11)
  python kaynak_bzzoiro.py --ara "Fenerbahçe" --lig 11

  # 2. Tek maci canli API'den cek ve mac_verisi.json uret
  python kaynak_bzzoiro.py --event-id 216076 -o mac_verisi.json [--tamamla]

  # 3. Yerel onbellek JSON klasorunden cevrimdisi cevir (test/tekrarlanabilirlik)
  python kaynak_bzzoiro.py --ham-klasor ./ham_216076 -o mac_verisi.json

Token sirasi: --token > BZZOIRO_API_KEY ortam degiskeni > ayarlar.json (bzzoiro_api_key).
Lisans notu: BSD API Data Usage and License v4.0 (1 Ekim 2026) §3 uyarinca turetilmis
analiz/grafik/video ciktilari serbesttir; ham veri tek basina yeniden dagitilmaz (§4) ve
resmi lig/federasyon verisi gibi sunulmaz (§7).
"""

import argparse
import json
import os
import re
import sys
import time
import unicodedata
import urllib.error
import urllib.parse
import urllib.request
from datetime import date
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")

SCRIPT_DIR = Path(__file__).resolve().parent
SKILL_DIR = SCRIPT_DIR.parent
sys.path.insert(0, str(SCRIPT_DIR))
import mac_verisi_dogrula as mv_val  # noqa: E402

BASE_URL = "https://sports.bzzoiro.com/api/v2"
USER_AGENT = "futbol-taktik-masasi/1.7"

# Bilinen Turk kulupleri icin renk/desen yedegi (API /metadata/ bos donerse)
KNOWN_KITS = {
    "fenerbahce":  ("#FACC15", "#1E3A8A", "stripes", "#0B1114"),
    "galatasaray": ("#FACC15", "#B91C1C", "halves",  "#0B1114"),
    "besiktas":    ("#F8FAFC", "#111827", "stripes", "#0B1114"),
    "trabzonspor": ("#B91C1C", "#38BDF8", "stripes", "#FFFFFF"),
    "basaksehir":  ("#F97316", "#1E3A8A", "stripes", "#0B1114"),
    "samsunspor":  ("#DC2626", "#F8FAFC", "stripes", "#FFFFFF"),
    "goztepe":     ("#FACC15", "#DC2626", "halves",  "#0B1114"),
    "konyaspor":   ("#15803D", "#F8FAFC", "stripes", "#FFFFFF"),
    "kocaelispor": ("#16A34A", "#111827", "stripes", "#FFFFFF"),
    "kasimpasa":   ("#1D4ED8", "#F8FAFC", "stripes", "#FFFFFF"),
    "rizespor":    ("#15803D", "#2563EB", "stripes", "#FFFFFF"),
    "alanyaspor":  ("#F97316", "#15803D", "halves",  "#0B1114"),
    "gaziantep":   ("#DC2626", "#111827", "stripes", "#FFFFFF"),
    "eyupspor":    ("#6D28D9", "#FACC15", "stripes", "#FFFFFF"),
    "amedspor":    ("#15803D", "#DC2626", "stripes", "#FFFFFF"),
    "genclerbirligi": ("#DC2626", "#111827", "stripes", "#FFFFFF"),
    "corum":       ("#DC2626", "#111827", "stripes", "#FFFFFF"),
    "erzurumspor": ("#2563EB", "#F8FAFC", "stripes", "#FFFFFF"),
}

KNOWN_SHORTS = {
    "fenerbahce": "FB",
    "galatasaray": "GS",
    "besiktas": "BJK",
    "trabzonspor": "TS",
    "basaksehir": "BFK",
    "samsunspor": "SAM",
    "goztepe": "GÖZ",
    "konyaspor": "KON",
    "kocaelispor": "KOC",
    "kasimpasa": "KAS",
    "rizespor": "RİZ",
    "alanyaspor": "ALA",
    "gaziantep": "GFK",
    "eyupspor": "EYÜ",
    "amedspor": "AMD",
    "genclerbirligi": "GB",
    "corum": "ÇFK",
    "erzurumspor": "ERZ",
}

FORMATION_FALLBACK_MAP = {
    "4-4-1-1": "4-2-3-1",
    "4-1-2-1-2": "4-3-2-1",
    "4-3-1-2": "4-3-2-1",
    "4-5-1": "4-1-4-1",
    "3-4-1-2": "3-5-2",
    "3-1-4-2": "3-5-2",
    "5-2-3": "3-4-3",
    "4-1-3-2": "4-4-2",
}


def slugify(text):
    s = unicodedata.normalize("NFKD", str(text or "")).encode("ascii", "ignore").decode("ascii")
    s = re.sub(r"[^a-zA-Z0-9]+", "_", s.lower()).strip("_")
    return s or "x"


def short_code(name):
    sl = slugify(name)
    for k, code in KNOWN_SHORTS.items():
        if k in sl:
            return code
    cleaned = re.sub(r"\b(FK|SK|JK|FC|CF|SC|AS|AC|IF)\b", "", str(name or ""), flags=re.I).strip()
    words = [w for w in re.split(r"\s+", cleaned) if w]
    if not words:
        return "TKM"
    if len(words) == 1:
        return words[0][:3].upper()
    return "".join(w[0] for w in words[:3]).upper()


def ayar(*anahtarlar):
    """ayarlar.json'daki ilk dolu deger. ayarlar.py ile ayni arama sirasi: TAKTIK_AYARLAR ile gosterilen dosya,
    calisma klasoru, skill klasoru, paket koku, ev klasoru. Bulunan deger ekrana basilmaz (anahtar da buradan okunur)."""
    ortam = os.environ.get("TAKTIK_AYARLAR", "").strip()
    for cand in (*([Path(ortam).expanduser()] if ortam else []), Path.cwd() / "ayarlar.json", SKILL_DIR / "ayarlar.json", SKILL_DIR.parent / "ayarlar.json",
                 Path.home() / ".futbol-taktik-masasi" / "ayarlar.json"):
        if cand.is_file():
            try:
                cfg = json.loads(cand.read_text(encoding="utf-8"))
                deger = next((cfg[a] for a in anahtarlar if cfg.get(a)), None)
                if deger:
                    return str(deger).strip()
            except Exception:
                pass
    return None


def load_token(cli_token=None):
    if cli_token:
        return cli_token.strip()
    env_tok = os.environ.get("BZZOIRO_API_KEY") or os.environ.get("BSD_API_KEY")
    if env_tok:
        return env_tok.strip()
    return ayar("bzzoiro_api_key", "bsd_api_key")


def api_get(path, token, params=None):
    url = f"{BASE_URL}/{path.lstrip('/')}"
    if params:
        q = urllib.parse.urlencode({k: v for k, v in params.items() if v is not None})
        if q:
            url = f"{url}?{q}"
    req = urllib.request.Request(
        url,
        headers={
            "Authorization": f"Token {token}",
            "Accept": "application/json",
            "User-Agent": USER_AGENT,
        },
    )
    for deneme in range(3):        # gecici sunucu (5xx) ve baglanti hatalarinda iki kez daha denenir
        try:
            with urllib.request.urlopen(req, timeout=20) as r:
                return json.loads(r.read().decode("utf-8", "ignore"))
        except urllib.error.HTTPError as e:
            body = e.read().decode("utf-8", "ignore")[:300]
            if e.code == 404:
                return None
            if e.code == 401:
                raise RuntimeError("Bzzoiro API 401: API token gecersiz veya eksik. BZZOIRO_API_KEY ayarlayin.")
            if e.code == 429:
                raise RuntimeError(f"Bzzoiro API 429 (limit asildi): {body}")
            if e.code < 500 or deneme == 2:
                raise RuntimeError(f"Bzzoiro API HTTP {e.code} ({url}): {body}")
        except (urllib.error.URLError, TimeoutError, ConnectionError) as e:
            if deneme == 2:
                raise RuntimeError(f"Bzzoiro API'ye ulasilamadi ({url}): {e}")
        time.sleep(2 + 3 * deneme)


# BSD lig kimlikleri (--lig yardim metniyle ayni). Bilinmeyen lig adsiz kalir.
LIG_ADLARI = {11: "Süper Lig", 107: "1. Lig", 110: "Türkiye Kupası"}


def _hex(c):
    c = str(c or "").strip().lstrip("#")
    return "#" + c.upper() if re.fullmatch(r"[0-9a-fA-F]{6}", c) else None


def _parlaklik(hexc):
    r, g, b = (int(hexc[i:i + 2], 16) / 255 for i in (1, 3, 5))
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def _yazi_rengi(hexc):
    return "#0B1114" if _parlaklik(hexc) > 0.55 else "#FFFFFF"


def kit_from_jerseys(meta_raw, side):
    """/metadata/ jerseys.<side>.player: o macta giyilen forma (base, stripes, sleeve)."""
    j = ((meta_raw.get("jerseys") or {}).get(side) or {}).get("player") if isinstance(meta_raw, dict) else None
    if not isinstance(j, dict):
        return None
    c1 = _hex(j.get("base"))
    if not c1:
        return None
    serit = _hex(j.get("stripes"))
    c2 = serit or _hex(j.get("sleeve")) or _hex(j.get("number")) or c1
    # Ana renk cubuklarda ve yazilarda kullanilir. Koyu temada cok koyu zemin (bordo, lacivert)
    # secilmez; ikinci renk belirgin acik ise yer degistirir (Bolum 2'de TS icin elle yapilan secim).
    desen = "stripes" if serit and serit != c1 else "solid"
    if _parlaklik(c1) < 0.25 and _parlaklik(c2) > _parlaklik(c1) + 0.25:
        c1, c2 = c2, c1
    return c1, c2, desen, _yazi_rengi(c1)


def pick_kit(team_name, side, meta_colors=None):
    if isinstance(meta_colors, dict):
        c1 = meta_colors.get("primary") or meta_colors.get("main") or meta_colors.get("color")
        c2 = meta_colors.get("secondary") or meta_colors.get("outline") or meta_colors.get("color2")
        if c1 and isinstance(c1, str) and c1.startswith("#"):
            pat = "stripes" if (c2 and c2 != c1) else "solid"
            return c1, c2 or c1, pat, "#0B1114"
    slug = slugify(team_name)
    for k, vals in KNOWN_KITS.items():
        if k in slug:
            return vals
    if side == "home":
        return "#D4FF2A", "#1E293B", "solid", "#0B1114"
    return "#4DA6FF", "#0F172A", "solid", "#0B1114"


def normalize_formation(raw_fm, valid_formations):
    if not raw_fm:
        return None, None
    fm = str(raw_fm).strip()
    if fm in valid_formations:
        return fm, None
    return None, fm


def extract_heatmap_points(heatmaps_raw, max_points=60):
    """Heatmaps ucundaki {x, y} temas noktalarini oyuncu_id/ad -> [[u, v], ...] doner."""
    out = {}
    if not heatmaps_raw:
        return out
    items = heatmaps_raw if isinstance(heatmaps_raw, list) else heatmaps_raw.get("results") or heatmaps_raw.get("players") or []
    if isinstance(heatmaps_raw, dict) and ("home" in heatmaps_raw or "away" in heatmaps_raw):
        items = (heatmaps_raw.get("home") or []) + (heatmaps_raw.get("away") or [])
    for entry in items:
        if not isinstance(entry, dict):
            continue
        pid = entry.get("player_id") or (entry.get("player") or {}).get("id")
        pname = entry.get("name") or entry.get("player_name") or (entry.get("player") or {}).get("name")
        raw_pts = entry.get("points") or entry.get("heatmap") or []
        clean = []
        for pt in raw_pts:
            if isinstance(pt, dict) and mv_val.is_num(pt.get("x")) and mv_val.is_num(pt.get("y")):
                u = round(max(0.0, min(100.0, float(pt["x"]))), 1)
                v = round(max(0.0, min(100.0, float(pt["y"]))), 1)
                clean.append([u, v])
            elif isinstance(pt, list) and len(pt) >= 2 and mv_val.is_num(pt[0]) and mv_val.is_num(pt[1]):
                u = round(max(0.0, min(100.0, float(pt[0]))), 1)
                v = round(max(0.0, min(100.0, float(pt[1]))), 1)
                clean.append([u, v])
        if not clean:
            continue
        if len(clean) > max_points:
            step = len(clean) / float(max_points)
            clean = [clean[int(i * step)] for i in range(max_points)]
        if pid is not None:
            out[str(pid)] = clean
        if pname:
            out[slugify(pname)] = clean
    return out


def compute_heatmap_avg(heatmaps_raw):
    """Heatmaps ucundaki {x, y} noktalarinin ortalamasini oyuncu_id -> [u, v] doner."""
    pts_map = extract_heatmap_points(heatmaps_raw, max_points=500)
    out = {}
    for k, pts in pts_map.items():
        if pts:
            u = round(sum(p[0] for p in pts) / len(pts), 1)
            v = round(sum(p[1] for p in pts) / len(pts), 1)
            out[k] = [u, v]
    return out


def extract_avg_positions(stats_raw):
    """stats ucundaki average_positions varsa oyuncu_id/ad -> [u, v] doner."""
    out = {}
    if not isinstance(stats_raw, dict):
        return out
    avg = stats_raw.get("average_positions") or stats_raw.get("avg_positions")
    if not avg:
        return out
    items = []
    if isinstance(avg, dict):
        for side in ("home", "away"):
            items.extend(avg.get(side) or [])
    elif isinstance(avg, list):
        items = avg
    for entry in items:
        if not isinstance(entry, dict):
            continue
        x = entry.get("average_x", entry.get("x", entry.get("avg_x")))
        y = entry.get("average_y", entry.get("y", entry.get("avg_y")))
        if not (mv_val.is_num(x) and mv_val.is_num(y)):
            continue
        # BSD average_positions y ekseni sut haritasinin tersidir; Bolum 2 dosyasindaki gibi cevrilir
        pos = [round(max(0.0, min(100.0, float(x))), 1), round(max(0.0, min(100.0, 100.0 - float(y))), 1)]
        pid = entry.get("player_id") or (entry.get("player") or {}).get("id")
        pname = entry.get("name") or (entry.get("player") or {}).get("name")
        if pid is not None:
            out[str(pid)] = pos
        if pname:
            out[slugify(pname)] = pos
    return out


def parse_team_stat_value(val):
    if isinstance(val, dict):  # BSD: {"actual": 2.56, "estimated": false}
        if val.get("estimated") is True:
            return None
        val = val.get("actual", val.get("value"))
    if val is None or isinstance(val, bool):
        return None
    if isinstance(val, (int, float)):
        return val
    s = str(val).strip().replace("%", "").replace(",", ".")
    m = re.match(r"^-?\d+(?:\.\d+)?", s)
    if not m:
        return None
    num = float(m.group(0))
    return int(num) if num.is_integer() else round(num, 2)


def extract_team_stats(stats_raw):
    """Bzzoiro /stats/ yapisi (liste veya dict) icinden temel takim istatistiklerini cikarir."""
    key_aliases = {
        "possession":      ("possession", "ball_possession", "ball possession", "possessionpct"),
        "shots":           ("total_shots", "shots", "total shots", "shots_total"),
        "shots_on_target": ("shots_on_target", "shots on target", "on_target"),
        # xg.actual: kaynagin takim toplami. Sut haritasindaki xG'lerin toplamindan ve expected_goals'tan farkli olabilir
        "xg":              ("xg", "expected_goals", "expected goals", "expected goals (xg)"),
        "big_chances":     ("big_chances", "big chances"),
        "corners":         ("corner_kicks", "corners", "corner kicks"),
        "pass_accuracy":   ("pass_accuracy_pct", "accurate_passes_pct", "pass_accuracy", "passes_accuracy", "pass accuracy"),
        "fouls":           ("fouls", "fouls_committed"),
    }
    labels = {
        "possession":      ("Topla oynama", "%", 0),
        "shots":           ("Şut", "", 0),
        "shots_on_target": ("İsabetli şut", "", 0),
        "xg":              ("xG", "", 2),
        "big_chances":     ("Büyük şans", "", 0),
        "corners":         ("Korner", "", 0),
        "pass_accuracy":   ("Pas isabeti", "%", 0),
        "fouls":           ("Faul", "", 0),
    }

    found = {}
    if isinstance(stats_raw, dict):
        # 1) Duz dict bicimi: {"home": {...}, "away": {...}} veya {"team_stats": {...}}
        src_dict = stats_raw.get("team_stats") or stats_raw.get("statistics") or stats_raw.get("stats") or stats_raw
        if isinstance(src_dict, dict) and isinstance(src_dict.get("home"), dict) and isinstance(src_dict.get("away"), dict):
            hd = {k.lower(): v for k, v in src_dict["home"].items()}
            ad = {k.lower(): v for k, v in src_dict["away"].items()}
            for canon, aliases in key_aliases.items():
                for al in aliases:
                    if al in hd and al in ad:
                        hv, av = parse_team_stat_value(hd[al]), parse_team_stat_value(ad[al])
                        if hv is not None and av is not None:
                            found[canon] = (hv, av)
                            break
        # 2) Liste/grup bicimi: [{"name": "Ball possession", "home": "54%", "away": "46%"}]
        rows = []
        if isinstance(src_dict, list):
            rows = src_dict
        elif isinstance(src_dict, dict):
            for k in ("all", "full_time", "match", "items", "groups"):
                v = src_dict.get(k)
                if isinstance(v, list):
                    for g in v:
                        if isinstance(g, dict) and isinstance(g.get("items") or g.get("statisticsItems"), list):
                            rows.extend(g.get("items") or g.get("statisticsItems"))
                        elif isinstance(g, dict):
                            rows.append(g)
        for row in rows:
            if not isinstance(row, dict):
                continue
            rname = str(row.get("key") or row.get("name") or "").strip().lower()
            hv = parse_team_stat_value(row.get("homeValue", row.get("home")))
            av = parse_team_stat_value(row.get("awayValue", row.get("away")))
            if hv is None or av is None:
                continue
            for canon, aliases in key_aliases.items():
                if canon not in found and rname in aliases:
                    found[canon] = (hv, av)
                    break

    out = {}
    for canon, (lbl, pref, dec) in labels.items():
        hv, av = found.get(canon, (None, None))
        entry = {"home": hv, "away": av, "label": lbl}
        if pref:
            entry["prefix"] = pref
        if dec:
            entry["decimals"] = dec
        out[canon] = entry
    return out


def map_shot_result(raw_type):
    t = str(raw_type or "").strip().lower()
    key = t.replace("_", " ").replace("-", " ")
    if "off target" in key or "miss" in key or key in ("off", "post", "woodwork"): return "off"
    if "block" in key: return "blocked"
    if "save" in key or key == "on target": return "saved"
    if key in ("goal", "scored", "gol", "regular goal", "penalty goal"): return "goal"
    return "unknown"


def extract_shots(stats_raw, flip_x=True, adlar=None):
    """Bzzoiro shotmap dizisini kanonik [u, v] (u=50..100) bicimine cevirir. adlar: oyuncu_id -> ad."""
    adlar = adlar or {}
    shots_out = []
    if not isinstance(stats_raw, dict):
        return shots_out
    raw_list = stats_raw.get("shotmap") or stats_raw.get("shots") or []
    if not isinstance(raw_list, list):
        return shots_out
    for s in raw_list:
        if not isinstance(s, dict):
            continue
        side = s.get("side")
        if side not in ("home", "away") and isinstance(s.get("home"), bool):
            side = "home" if s["home"] else "away"
        if side not in ("home", "away"):
            if s.get("is_home") is True:
                side = "home"
            elif s.get("is_home") is False:
                side = "away"
            else:
                continue
        x = s.get("x")
        y = s.get("y")
        if x is None and isinstance(s.get("pos"), dict):
            x = s["pos"].get("x")
            y = s["pos"].get("y")
        if x is None and isinstance(s.get("player_coordinates"), dict):
            x = s["player_coordinates"].get("x")
            y = s["player_coordinates"].get("y")
        pos = None
        if mv_val.is_num(x) and mv_val.is_num(y):
            u = round(100.0 - float(x), 1) if flip_x else round(float(x), 1)
            v = round(float(y), 1)
            pos = [max(0.0, min(100.0, u)), max(0.0, min(100.0, v))]
        xg = s.get("xg")
        xgot = s.get("xgot")
        gm = s.get("gm") if isinstance(s.get("gm"), dict) else {}
        gy, gz = mv_val.kale_noktasi(s.get("gy", gm.get("y")), s.get("gz", gm.get("z")))
        pname = adlar.get(str(s.get("player_id"))) or s.get("pl") or person(s,"player") or "Oyuncu"
        shots_out.append({
            "minute": s.get("min", s.get("minute")),
            "added": s.get("added", s.get("added_time")),
            "team": side,
            "player": pname,
            "pos": pos,
            "goal_y": gy,
            "goal_z": gz,
            "xg": round(float(xg), 2) if mv_val.is_num(xg) else None,
            "xgot": round(float(xgot), 2) if mv_val.is_num(xgot) else None,
            "result": map_shot_result(s.get("type") or s.get("shot_type") or s.get("tl")),
            "situation": s.get("sl") or s.get("situation") or s.get("sit"),
            "body_part": s.get("bl") or s.get("body_part") or s.get("body"),
            **({"own_goal": True} if str(s.get("gtype") or "").lower() in ("own", "owngoal") else {}),
        })
    shots_out.sort(key=lambda r: (r["minute"] or 0, r["added"] or 0))
    return shots_out


def build_player_stats_map(pstats_raw):
    """Bzzoiro /player-stats/ verisini oyuncu_id -> istatistik sozlugune cevirir.
    Not: Bzzoiro kayitsiz sayaclari null yerine 0 donebildigi icin minutes_played<=0 yedekler atilir.
    """
    out = {}
    if not pstats_raw:
        return out
    rows = pstats_raw if isinstance(pstats_raw, list) else (pstats_raw.get("player_stats") or pstats_raw.get("results")
                                                             or pstats_raw.get("players") or [])
    if isinstance(pstats_raw, dict) and ("home" in pstats_raw or "away" in pstats_raw):
        rows = (pstats_raw.get("home") or []) + (pstats_raw.get("away") or [])
    for r in rows:
        if not isinstance(r, dict):
            continue
        mp = r.get("minutes_played", r.get("mp"))
        if mv_val.is_num(mp) and mp <= 0:
            continue
        pid = r.get("player_id") or r.get("pid") or (r.get("player") or {}).get("id")
        pname = r.get("name") or r.get("player_name") or (r.get("player") or {}).get("name")
        tp = r.get("total_passes", r.get("total_pass", r.get("tp")))
        ap = r.get("accurate_passes", r.get("accurate_pass", r.get("ap")))
        p_acc = r.get("pass_accuracy") if mv_val.is_num(r.get("pass_accuracy")) else None
        rec = {
            "minutes": int(mp) if mv_val.is_num(mp) else None,
            "goals": int(r["goals"]) if mv_val.is_num(r.get("goals")) else (int(r["g"]) if mv_val.is_num(r.get("g")) else None),
            "assists": next((int(r[k]) for k in ("assists", "goal_assist", "a") if mv_val.is_num(r.get(k))), None),
            "shots": int(r["total_shots"]) if mv_val.is_num(r.get("total_shots")) else (int(r["sh"]) if mv_val.is_num(r.get("sh")) else None),
            "shots_on_target": int(r["shots_on_target"]) if mv_val.is_num(r.get("shots_on_target")) else (int(r["sot"]) if mv_val.is_num(r.get("sot")) else None),
            "xg": next((round(float(r[k]), 2) for k in ("xg", "expected_goals") if mv_val.is_num(r.get(k))), None),
            "passes": int(tp) if (mv_val.is_num(tp) and tp > 0) else None,
            "accurate_passes": int(ap) if (mv_val.is_num(tp) and tp > 0 and mv_val.is_num(ap)) else None,
            "pass_accuracy": p_acc,
            "key_passes": next((int(r[k]) for k in ("key_passes", "key_pass", "kp") if mv_val.is_num(r.get(k))), None),
            "rating": round(float(r["rating"]), 1) if mv_val.is_num(r.get("rating")) else None,
        }
        if pid is not None:
            out[str(pid)] = rec
        if pname:
            out[slugify(pname)] = rec
    return out


def assign_slots_to_starters(starters, formation_name, formations):
    """Ilk 11 oyuncularini templates/formations.json slotlarina esler.

    Kaynak acik slot verdiyse o kullanilir; kaleci GK'ye gider. Kalan oyuncular, ortalama konum
    varsa sahadaki yerlerine toplamda en yakin slotlara (derinlik formasyon araligina olceklenir),
    yoksa rol grubuna ve kaynak sirasina gore dagitilir. Rol grubu tutmayan slot ceza alir ama
    yasak degildir (BSD kanat oyuncularini cogu zaman "M" yazar; forvet ve defans yerinden zor kayar).
    """
    slots = formations.get(formation_name, [])
    groups = {"G":"gk","GK":"gk","KALECI":"gk","D":"def","DF":"def","M":"mid","MF":"mid","F":"att","FW":"att"}
    remaining = {r["slot"]: r for r in slots}

    def role(p):
        return str(p.get("position") or "").upper()

    for p in starters:
        key = p.get("slot") or role(p)
        if key in remaining and (key != "GK" or groups.get(role(p), "gk") == "gk"):
            p["slot"] = remaining.pop(key)["slot"]
        else:
            p["slot"] = None
    if "GK" in remaining:
        gk = next((p for p in starters if not p["slot"] and groups.get(role(p)) == "gk"), None)
        if gk:
            gk["slot"] = remaining.pop("GK")["slot"]

    acik = [p for p in starters if not p["slot"] and groups.get(role(p)) != "gk"]
    yerler = [r for r in remaining.values() if r["slot"] != "GK"]
    if not acik or not yerler:
        return starters

    konumlu = [p["avg_pos"] for p in acik if p.get("avg_pos")]
    dmin = min((a[0] for a in konumlu), default=0.0)
    dmax = max((a[0] for a in konumlu), default=0.0)
    umin = min(r["pos"][0] for r in yerler)
    umax = max(r["pos"][0] for r in yerler)

    # Rol grubu tutmazsa ceza: orta saha kanada kolayca gecer, forvet ve defans zor
    ceza = {("mid", "att"): 150.0, ("mid", "def"): 300.0, ("def", "mid"): 300.0,
            ("att", "mid"): 1000.0, ("def", "att"): 2000.0, ("att", "def"): 2000.0}

    def maliyet(p, j, r):
        g = groups.get(role(p))
        c = 0.0 if g is None or g == r["role_group"] else ceza.get((g, r["role_group"]), 1000.0)
        a = p.get("avg_pos")
        if a and dmax > dmin:
            derinlik = umin + (a[0] - dmin) / (dmax - dmin) * (umax - umin)
            c += (derinlik - r["pos"][0]) ** 2 + (a[1] - r["pos"][1]) ** 2
        else:
            c += j * 0.01  # konum yoksa formasyon sirasi
        return c

    # Bit maskeli dinamik programlama: 10 slotta en fazla 1024 durum
    en_iyi = {0: (0.0, [])}
    for p in acik:
        yeni = {}
        for mask, (c, secim) in en_iyi.items():
            adaylar = [(mask | (1 << j), c + maliyet(p, j, r), secim + [j])
                       for j, r in enumerate(yerler) if not mask >> j & 1]
            adaylar.append((mask, c + 1e6, secim + [None]))  # slot kalmadiysa oyuncu slotsuz kalir
            for k, v, sec in adaylar:
                if k not in yeni or v < yeni[k][0]:
                    yeni[k] = (v, sec)
        en_iyi = yeni
    _, secim = min(en_iyi.values(), key=lambda t: t[0])
    for p, j in zip(acik, secim):
        p["slot"] = yerler[j]["slot"] if j is not None else None
    return starters


def olay_ayrinti(itype, inc):
    """Kartta renk (yellow/red; ikinci sari red sayilir), VAR'da "VAR", golde yalniz penalti/kendi kalesi."""
    if itype == "card":
        ct = str(inc.get("card_type") or inc.get("card") or inc.get("detail") or "").lower().replace("_", "")
        return "red" if "red" in ct else "yellow"
    if itype == "var":
        return "VAR"
    if itype == "goal":
        gt = str(inc.get("goal_type") or "").lower()
        return gt if gt and gt != "regular" else None
    return inc.get("detail") if itype == "other" else None


def gol_zinciri(inc, side, adlar=None):
    """Golun kaynaktaki pas zinciri ("sequence: the build-up positions leading to the goal").

    Konumlar golu yazdiran takimin yonune cevrilir (u=100 hedef kale, sut haritasiyla ayni eksen): kaynak
    zinciri ev sahibi soldan saga hucum eder gibi ve v ekseni ters verir. Zincirin son halkasi golun kendisidir.
    """
    def uv(p):
        if not (isinstance(p, dict) and mv_val.is_num(p.get("x")) and mv_val.is_num(p.get("y"))):
            return None
        x, y = float(p["x"]), float(p["y"])
        u, v = (x, 100.0 - y) if side == "home" else (100.0 - x, y)
        return [round(max(0.0, min(100.0, u)), 1), round(max(0.0, min(100.0, v)), 1)]

    out = []
    for h in inc.get("sequence") or []:
        if not isinstance(h, dict):
            continue
        rec = {"event": h.get("event"), "player": (adlar or {}).get(str(h.get("pid"))) or h.get("player"),
               "from": uv(h.get("pos")), "to": uv(h.get("end"))}
        kaleci = uv(h.get("gk"))
        if kaleci and h.get("event") == "goal":
            # Kendi kalesine golde kaynak kaleciyi obur yonden yazar (penaltida kale cizgisi: u ~99,5).
            rec["keeper"] = kaleci if kaleci[0] >= 50 else [round(100 - kaleci[0], 1), round(100 - kaleci[1], 1)]
        if h.get("assist"):
            rec["assist"] = True
        out.append({k: v for k, v in rec.items() if v is not None})
    return out


def xg_akisi(shots, dakikalar=None):
    """Birikimli xG akisi: takim basina [dakika, toplam] ciftleri, 0'dan baslar, 90'da biter.

    dakikalar: kaynagin kendi listesi (stats.xg_per_minute: m, cum_home, cum_away). Yoksa sutlarin xG'si toplanir.
    Kendi kalesine gollerin payi cikarilir: kaynak onlari bu listeye katar ama takim toplamina (xg.actual) katmaz."""
    sutlar = [s for s in shots if mv_val.is_num(s.get("xg")) and mv_val.is_num(s.get("minute"))]
    satirlar = [r for r in dakikalar or [] if isinstance(r, dict) and all(mv_val.is_num(r.get(k)) for k in ("m", "cum_home", "cum_away"))]
    if not satirlar and not any(not s.get("own_goal") for s in sutlar):
        return {}
    out = {}
    for side in ("home", "away"):
        def pay(dk, kendi):
            return sum(float(s["xg"]) for s in sutlar if s["team"] == side and bool(s.get("own_goal")) == kendi and s["minute"] <= dk)

        noktalar = [(r["m"], r["cum_" + side] - pay(r["m"], True)) for r in satirlar] or \
                   [(m, pay(m, False)) for m in sorted({s["minute"] for s in sutlar})]
        toplam, seri = 0.0, [[0, 0]]
        for m, deger in noktalar:
            if round(deger, 2) > toplam:
                toplam = round(deger, 2)
                seri.append([int(m), toplam])
        seri.append([max(90, seri[-1][0]), toplam])
        out[side] = seri
        out["total_" + side] = round(toplam, 2)
    out["max"] = max(out["total_home"], out["total_away"])
    return out


def person(inc, field):
    item = inc.get(field)
    return inc.get(field + "_name") or (item.get("name") if isinstance(item, dict) else item)


def convert_bzzoiro_to_mac_verisi(bundle):
    """Ham Bzzoiro JSON paketini standart mac_verisi.json yapisina cevirir."""
    formations, _ = mv_val.load_formations()
    ev = bundle.get("event") or {}
    stats_raw = bundle.get("stats") or {}
    lineups_raw = bundle.get("lineups") or {}
    incidents_raw = bundle.get("incidents") or []
    pstats_raw = bundle.get("player_stats") or []
    heatmaps_raw = bundle.get("heatmaps") or {}
    meta_raw = bundle.get("metadata") or {}
    avail_raw = bundle.get("availability") or {}

    match_id = str(ev.get("id") or "unknown")
    home_obj = ev.get("home_team") if isinstance(ev.get("home_team"), dict) else {"name": ev.get("home_team") or "Ev Sahibi"}
    away_obj = ev.get("away_team") if isinstance(ev.get("away_team"), dict) else {"name": ev.get("away_team") or "Deplasman"}
    home_name = home_obj.get("name") or "Ev Sahibi"
    away_name = away_obj.get("name") or "Deplasman"

    kickoff = str(ev.get("event_date") or ev.get("kickoff") or ev.get("date") or "")
    match_date = kickoff[:10] if len(kickoff) >= 10 else ""
    # 3D tekrarın ışığı için: başlama saati (UTC), ikinci yarının başlaması, hava (hava.py okur). Kaynakta yoksa null kalır.
    kickoff_utc = kickoff.replace("+00:00", "Z") if len(kickoff) >= 16 else None
    ikinci_yari = str(ev.get("period_started_at") or "") or None
    if str(ev.get("period") or "").upper() not in ("FT", "2H", "2ND_HALF"):  # uzatma ya da penaltı saati ikinci yarı sanılmasın
        ikinci_yari = None
    hava = ev.get("weather") if isinstance(ev.get("weather"), dict) and ev["weather"].get("code") else None
    tr_date = f"{match_date[8:10]}.{match_date[5:7]}.{match_date[0:4]}" if len(match_date) == 10 else match_date

    league_obj = ev.get("league") if isinstance(ev.get("league"), dict) else {"name": ev.get("league") or LIG_ADLARI.get(ev.get("league_id"))}
    season_obj = ev.get("season") if isinstance(ev.get("season"), dict) else {"name": ev.get("season")}
    venue_obj = ev.get("venue") if isinstance(ev.get("venue"), dict) else {"name": ev.get("venue")}
    ref_obj = ev.get("referee") if isinstance(ev.get("referee"), dict) else {"name": ev.get("referee")}

    # /lineups/ yaniti {"lineups": {"home": {...}, "away": {...}}} bicimindedir
    if isinstance(lineups_raw, dict) and isinstance(lineups_raw.get("lineups"), dict):
        lineups_raw = lineups_raw["lineups"]

    # Dizilisler
    raw_h_fm = (lineups_raw.get("home") or {}).get("formation") if isinstance(lineups_raw, dict) else None
    raw_a_fm = (lineups_raw.get("away") or {}).get("formation") if isinstance(lineups_raw, dict) else None
    h_fm, h_orig_fm = normalize_formation(raw_h_fm, formations)
    a_fm, a_orig_fm = normalize_formation(raw_a_fm, formations)

    # Forma renkleri
    kit_meta = meta_raw.get("kit_colors") or meta_raw.get("kits") or {}
    h_c1, h_c2, h_pat, h_txt = kit_from_jerseys(meta_raw, "home") or pick_kit(home_name, "home", kit_meta.get("home") if isinstance(kit_meta, dict) else None)
    a_c1, a_c2, a_pat, a_txt = kit_from_jerseys(meta_raw, "away") or pick_kit(away_name, "away", kit_meta.get("away") if isinstance(kit_meta, dict) else None)

    # Ortalama pozisyonlar ve isi haritasi temas noktalari
    hm_pts_map = extract_heatmap_points(heatmaps_raw, max_points=60)
    avg_map = extract_avg_positions(stats_raw)
    avg_source = "api_average_positions" if avg_map else "yok"
    if not avg_map and heatmaps_raw:
        avg_map = compute_heatmap_avg(heatmaps_raw)
        if avg_map:
            avg_source = "heatmaps_ortalamasi"

    pstats_map = build_player_stats_map(pstats_raw)

    # Oyuncu kimligi -> tahtadaki ad (kisa ad) ve forma numarasi. Ayni takimda iki oyuncunun kisa adi ayniysa
    # tam adlari yazilir: olaylar, sutlar ve pullar adla eslesir, ikisi karismasin.
    adlar, numaralar = {}, {}
    for side in ("home", "away"):
        side_raw = (lineups_raw.get(side) or {}) if isinstance(lineups_raw, dict) else {}
        kadro = [p for p in (side_raw.get("players") or []) + (side_raw.get("substitutes") or [])
                 if isinstance(p, dict) and p.get("id") is not None]
        kisa = [p.get("short_name") or p.get("name") for p in kadro]
        for p, ad in zip(kadro, kisa):
            adlar[str(p["id"])] = (p.get("name") or ad) if kisa.count(ad) > 1 else ad
            numaralar[str(p["id"])] = p.get("jersey_number")

    # Kadrolar
    lineups_out = {"home": [], "away": []}
    for side, fm_name in (("home", h_fm), ("away", a_fm)):
        side_raw = (lineups_raw.get(side) or {}) if isinstance(lineups_raw, dict) else {}
        players_in = list(side_raw.get("players") or side_raw.get("starters") or [])
        # BSD yedekleri ayri listede verir; yalniz oynayanlar (dakikasi olan) kadroya girer
        players_in += [dict(p, substitute=True) for p in (side_raw.get("substitutes") or []) if isinstance(p, dict)]
        starters = []
        used_ids = set()
        for idx, p in enumerate(players_in):
            if not isinstance(p, dict):
                continue
            is_sub = p.get("substitute") is True or p.get("starter") is False
            p_inner = p.get("player") if isinstance(p.get("player"), dict) else p
            # olaylar (incidents) kisa adla gelir; kadro da kisa adla yazilir ki eslessin
            raw_pid = p_inner.get("id") or p.get("player_id")
            pname = adlar.get(str(raw_pid)) or p_inner.get("short_name") or p_inner.get("name") or p.get("name") or f"Oyuncu {idx + 1}"
            jersey = p.get("shirt_number", p.get("jersey_number", p.get("jersey", p.get("number"))))
            if is_sub and pstats_map and not (pstats_map.get(str(raw_pid)) or pstats_map.get(slugify(pname))):
                continue
            base_id = f"{side[:2]}_{slugify(pname)}"
            uid = base_id
            n = 2
            while uid in used_ids:
                uid = f"{base_id}_{n}"
                n += 1
            used_ids.add(uid)
            avg_p = avg_map.get(str(raw_pid)) or avg_map.get(slugify(pname))
            hm_p = hm_pts_map.get(str(raw_pid)) or hm_pts_map.get(slugify(pname))
            pst = pstats_map.get(str(raw_pid)) or pstats_map.get(slugify(pname)) or {}
            rec_player = {
                "id": uid,
                "name": pname,
                "number": int(jersey) if str(jersey).isdigit() else None,
                "slot": p.get("slot"),
                "position": p.get("position") or p_inner.get("position"),
                "starter": not is_sub,
                "captain": bool(p.get("captain")),
                "avg_pos": avg_p,
                "stats": pst,
            }
            if hm_p:
                rec_player["heatmap_points"] = hm_p
            starters.append(rec_player)
        lineups_out[side] = assign_slots_to_starters([p for p in starters if p["starter"]], fm_name, formations)
        lineups_out[side].extend(p for p in starters if not p["starter"])

    # Takim istatistikleri ve sutlar
    team_stats = extract_team_stats(stats_raw)
    shots_out = extract_shots(stats_raw, flip_x=True, adlar=adlar)

    # Olaylar (/incidents/)
    events_out = []
    inc_list = incidents_raw if isinstance(incidents_raw, list) else incidents_raw.get("results") or incidents_raw.get("incidents") or []
    # BSD olaylari sondan basa verir. Bastan sona cevrilir: ayni dakikadakiler (gol, ardindan sevinc karti;
    # degisiklik, ardindan gol) gercek sirasinda kalsin.
    dakikalar = [i["minute"] for i in inc_list if isinstance(i, dict) and mv_val.is_num(i.get("minute"))]
    if dakikalar and dakikalar[0] > dakikalar[-1]:
        inc_list = inc_list[::-1]
    # Kaynak ayni oyuncuyu olaylarda baska adla yazabiliyor (kadroda "Ruan", golde "R. Pereira Duarte").
    # Kimligi kadrodaysa kadrodaki ad kullanilir; yoksa gol, degisiklik ve kadro eslesmez. Asistte kimlik
    # gelmedigi icin obur kayitlardan cikarilan ad karsiligi kullanilir.
    takma = {}
    for inc in inc_list:
        if isinstance(inc, dict):
            for ad, pid in [(person(inc, f), inc.get(f + "_id")) for f in ("player", "player_in", "player_out")] + \
                           [(h.get("player"), h.get("pid")) for h in inc.get("sequence") or [] if isinstance(h, dict)]:
                if ad and str(pid) in adlar and ad not in adlar.values():
                    takma[ad] = adlar[str(pid)]

    def kisi(inc, field):
        ad = person(inc, field)
        return adlar.get(str(inc.get(field + "_id"))) or takma.get(ad, ad)

    for inc in inc_list:
        if not isinstance(inc, dict):
            continue
        itype = str(inc.get("type") or "other").lower()
        itype = {"sub":"substitution","yellowcard":"card","redcard":"card"}.get(itype,itype)
        if itype == "vardecision":
            itype = "var"
        if itype not in mv_val.EVENT_TYPES:
            itype = "other"
        side = "home" if inc.get("is_home") is True else ("away" if inc.get("is_home") is False else inc.get("team"))
        if side not in ("home", "away"):
            continue
        events_out.append({
            "minute": inc.get("minute"),
            "added": inc.get("added_time", inc.get("added")),
            "type": itype,
            "team": side,
            "player": kisi(inc,"player") or kisi(inc,"player_in"),
            "out": kisi(inc,"player_out") or kisi(inc,"out"),
            "number": inc.get("number") or (numaralar.get(str(inc.get("player_in_id"))) if itype == "substitution" else None),
            "assist": kisi(inc,"assist"),
            "detail": olay_ayrinti(itype, inc),
            **({"sequence": gol_zinciri(inc, side, adlar)} if itype == "goal" and inc.get("sequence") else {}),
        })

    # Dakikaya gore dizilir; ayni dakikadakiler yukaridaki sirasinda kalir
    events_out.sort(key=lambda e: (e["minute"] if mv_val.is_num(e["minute"]) else 999,
                                   e["added"] if mv_val.is_num(e["added"]) else 0))

    eksikler = []
    if isinstance(avail_raw, dict) and avail_raw.get("has_xg") is False:
        eksikler.append({
            "alan": "team_stats.xg",
            "onem": "istege_bagli",
            "aciklama": "Bzzoiro /availability/ bu mac icin xG olmadigini bildirdi.",
            "soru": "Ev sahibi ve deplasman xG degerlerini baska kaynaktan girmek ister misiniz? (orn: 1.84-0.62)",
            "varsayilan_davranis": "xG satiri ve xG kartlari senaryodan cikarilir.",
        })

    data = {
        "version": "1.1",                                                       # 1.1: goal_y ve goal_z şut noktasıyla aynı eksende (mv_val.kale_noktasi)
        "_avg_pos_kaynak": avg_source,
        "match": {
            "id": match_id,
            "competition": league_obj.get("name"),
            "season": season_obj.get("name"),
            "round": str(ev.get("round_number") or ev.get("round") or "") or None,
            "date": match_date,
            "kickoff_utc": kickoff_utc,
            "second_half_utc": ikinci_yari,
            "weather": {"description": hava.get("description"), "temperature_c": hava.get("temperature_c")} if hava else None,
            "venue": venue_obj.get("name"),
            "referee": ref_obj.get("name"),
            "score": {
                "home": ev.get("home_score"),
                "away": ev.get("away_score"),
                "ht_home": ev.get("home_score_ht", ev.get("ht_home_score")),
                "ht_away": ev.get("away_score_ht", ev.get("ht_away_score")),
            },
        },
        "source": {
            "provider": "Bzzoiro Sports Data (BSD)",
            "fetched_at": date.today().isoformat(),
            "url": f"https://sports.bzzoiro.com/matches/{match_id}/",
            "citation": f"Bzzoiro Sports Data (BSD), {tr_date}",
            "license_note": "BSD API Data Usage and License v4.0 (§3 turetilmis cikti serbest; resmi lig/federasyon verisi degildir).",
        },
        "teams": {
            "home": {
                "name": home_name,
                "short": short_code(home_name),
                "formation": h_fm,
                "color": h_c1,
                "color2": h_c2,
                "pattern": h_pat,
                "stroke": "#0B1114",
                "text_color": h_txt,
                "coach": (ev.get("home_coach") or {}).get("name") if isinstance(ev.get("home_coach"), dict) else ev.get("home_coach"),
            },
            "away": {
                "name": away_name,
                "short": short_code(away_name),
                "formation": a_fm,
                "color": a_c1,
                "color2": a_c2,
                "pattern": a_pat,
                "stroke": "#0B1114",
                "text_color": a_txt,
                "coach": (ev.get("away_coach") or {}).get("name") if isinstance(ev.get("away_coach"), dict) else ev.get("away_coach"),
            },
        },
        "lineups": lineups_out,
        "team_stats": team_stats,
        "shots": shots_out,
        "events": events_out,
        "momentum": stats_raw.get("momentum") or [],
        "xgflow": stats_raw.get("xgflow") or xg_akisi(shots_out, stats_raw.get("xg_per_minute")),
        "highlights": {
            "featured_player": None,
            "waffle_stat": None,
            "big_number_stat": None,
        },
        "eksik_alanlar": eksikler,
    }

    _, _, missing = mv_val.validate_match_data(data)
    data["eksik_alanlar"] = missing
    return data


def fetch_live_bundle(event_id, token, save_raw_dir=None):
    bundle = {}
    bundle["event"] = api_get(f"/events/{event_id}/", token) or {}
    bundle["availability"] = api_get(f"/events/{event_id}/availability/", token) or {}
    bundle["stats"] = api_get(f"/events/{event_id}/stats/", token) or {}
    bundle["lineups"] = api_get(f"/events/{event_id}/lineups/", token) or {}
    bundle["incidents"] = api_get(f"/events/{event_id}/incidents/", token) or []
    bundle["player_stats"] = api_get(f"/events/{event_id}/player-stats/", token) or []
    bundle["heatmaps"] = api_get(f"/events/{event_id}/heatmaps/", token) or {}
    bundle["metadata"] = api_get(f"/events/{event_id}/metadata/", token) or {}

    if save_raw_dir:
        out_dir = Path(save_raw_dir)
        out_dir.mkdir(parents=True, exist_ok=True)
        for k, v in bundle.items():
            (out_dir / f"{k}.json").write_text(json.dumps(v, ensure_ascii=False, indent=2), encoding="utf-8")
    return bundle


def load_local_bundle(raw_dir):
    d = Path(raw_dir)
    if not d.is_dir():
        sys.exit(f"HATA: ham klasor bulunamadi: {d}")
    bundle = {}
    for name in ("event", "availability", "stats", "lineups", "incidents", "player_stats", "heatmaps", "metadata"):
        p = d / f"{name}.json"
        if p.is_file():
            bundle[name] = json.loads(p.read_text(encoding="utf-8"))
    return bundle


def search_matches(query, token, league_id=None, status="finished", limit=15):
    res = api_get(
        "/events/",
        token,
        params={"team_name": query, "league_id": league_id, "status": status, "limit": limit},
    )
    items = (res or {}).get("results") or []
    if not items:
        print("Eslesen mac bulunamadi.")
        return
    print(f"Bulunan maclar ({len(items)}):")
    for m in items:
        h = (m.get("home_team") or {}).get("name") if isinstance(m.get("home_team"), dict) else m.get("home_team")
        a = (m.get("away_team") or {}).get("name") if isinstance(m.get("away_team"), dict) else m.get("away_team")
        dt = str(m.get("event_date") or "")[:10]
        print(f"  event_id={m.get('id')} | {dt} | {h} {m.get('home_score')}-{m.get('away_score')} {a} | xG={m.get('has_xg')}")


def main():
    ap = argparse.ArgumentParser(description="Bzzoiro Sports Data (BSD) API v2 -> mac_verisi.json adaptoru.")
    ap.add_argument("--ara", help="Takim adiyla mac ara (orn: 'Fenerbahçe')")
    ap.add_argument("--lig", type=int, default=None, help="Lig ID filtresi (Trendyol Super Lig=11, 1. Lig=107, ZTK=110)")
    ap.add_argument("--durum", default="finished", help="Mac durumu filtresi (finished, upcoming, live)")
    ap.add_argument("--event-id", help="Cekilecek Bzzoiro mac ID'si (orn: 216076)")
    ap.add_argument("--ham-klasor", help="Cevrimdisi donusum icin yerel ham Bzzoiro JSON klasoru")
    ap.add_argument("--ham-kaydet", help="Canli API yanitlarini bu klasore yedekle")
    ap.add_argument("--token", default=None, help="Bzzoiro API token (yoksa BZZOIRO_API_KEY okunur)")
    ap.add_argument("-o", "--output", default="mac_verisi.json", help="Cikti mac_verisi.json yolu")
    ap.add_argument("--tamamla", action="store_true", help="Bos/eksik alanlar varsa hemen terminalde kullaniciya sor")
    args = ap.parse_args()

    if args.ara:
        tok = load_token(args.token)
        if not tok:
            sys.exit("HATA: Canli arama icin BZZOIRO_API_KEY (veya --token) gerekli. Ucretsiz token: https://sports.bzzoiro.com/")
        search_matches(args.ara, tok, league_id=args.lig, status=args.durum)
        return

    if args.ham_klasor:
        bundle = load_local_bundle(args.ham_klasor)
    elif args.event_id:
        tok = load_token(args.token)
        if not tok:
            sys.exit("HATA: Canli cekim icin BZZOIRO_API_KEY (veya --token) gerekli. Ucretsiz token: https://sports.bzzoiro.com/")
        bundle = fetch_live_bundle(args.event_id, tok, save_raw_dir=args.ham_kaydet)
    else:
        ap.print_help()
        sys.exit(1)

    data = convert_bzzoiro_to_mac_verisi(bundle)
    errors, warnings, missing = mv_val.validate_match_data(data)

    if args.tamamla and missing:
        if mv_val.interactive_fill(data, missing) > 0:
            errors, warnings, missing = mv_val.validate_match_data(data)
            data["eksik_alanlar"] = missing

    out_path = Path(args.output)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    print(f"Yazildi: {out_path}")
    print(f"Mac    : {data['teams']['home']['name']} {data['match']['score']['home']}-{data['match']['score']['away']} {data['teams']['away']['name']} ({data['match']['date']})")
    print(f"Kadro  : ev={len(data['lineups']['home'])}, deplasman={len(data['lineups']['away'])} | avg_pos={data.get('_avg_pos_kaynak')}")
    print(f"Sut    : {len(data['shots'])} | Olay: {len(data['events'])}")
    print(f"Denetim: {len(errors)} HATA, {len(warnings)} UYARI, {len(missing)} EKSIK ALAN")
    if missing:
        print("\nEksik/bos alanlar (elle tamamlamak icin: python mac_verisi_dogrula.py " + str(out_path) + " --tamamla):")
        for m in missing:
            print(f"  - [{m['onem']}] {m['alan']}: {m['aciklama']}")


if __name__ == "__main__":
    main()
