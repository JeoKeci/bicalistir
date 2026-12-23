"""taktik_senaryo.json sema, dizilis, koordinat, oyuncu, zamanlama ve gorsel hijyen dogrulayicisi.

Kullanim:
  python senaryo_dogrula.py <taktik_senaryo.json>

HATA = derleme durur. UYARI = derlenir ama bakilmali (yazim hatasi olabilecek alan adi, ayni anda cok fazla ok,
ekranda uzun sure degisiklik olmamasi...). "_" ile baslayan alanlar not kabul edilir, uyari vermez.
"""

import difflib
import json
import re
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")

SKILL_DIR = Path(__file__).resolve().parent.parent
FORMATIONS_PATH = SKILL_DIR / "templates" / "formations.json"

VALID_THEMES = {"dark-cockpit", "tactical-notebook", "isometric-25d"}
VALID_ASPECTS = {"16:9", "9:16"}
VALID_PRESETS = {
    "full", "attack_half", "defense_half", "right_corridor",
    "left_corridor", "opponent_box", "own_box", "center"
}
VALID_TEAMS = {"home", "away"}
ARROW_STYLES = {"curved_dashed", "solid", "dribble_wave", "press_red"}
ZONE_STYLES = {"hatched_red", "hatched_lime", "hatched_blue", "soft_glow"}
ZONE_SHAPES = {"polygon", "ellipse", "corridor"}
CALLOUT_VARIANTS = {"accent", "danger", "info", "neutral"}
BURST_KINDS = {"goal", "impact", "pulse"}
LABEL_POS = {"bottom", "top", "center"}

KIT_PATTERNS = {"solid", "stripes", "hoops", "halves", "sash"}
CARD_KINDS = {"stat_compare", "big_number", "waffle", "shot_map", "player_card"}
SHOT_RESULTS = {"goal", "saved", "blocked", "off", "unknown"}
# Veri karti 'data' alanlari (tur basina); sayilarin yaninda isteğe bagli prefix/suffix/decimals
NUM_FMT_KEYS = {"prefix", "suffix", "decimals"}
CARD_DATA_KEYS = {
    "stat_compare": {"rows"},
    "big_number": {"value", "label", "sub", "team"} | NUM_FMT_KEYS,
    "waffle": {"value", "label", "team"} | NUM_FMT_KEYS,
    "shot_map": {"shots", "team", "summary"},
    "player_card": {"name", "number", "team", "position", "stats"},
}
CARD_ROW_KEYS = {"label", "home", "away"} | NUM_FMT_KEYS
CARD_SHOT_KEYS = {"pos", "xg", "result", "team", "player", "minute"}
CARD_STAT_KEYS = {"label", "value"} | NUM_FMT_KEYS

ROOT_KEYS = {"version", "meta", "teams", "initial_players", "events", "captions", "caption_fixes","broadcast"}
META_KEYS = {"title", "eyebrow", "brand", "duration", "aspect", "theme", "orientation", "chroma", "auto_focus", "prevent_overlap", "stadium_fx"}
TEAM_KEYS = {"name", "short", "color", "stroke", "text_color", "pattern", "color2"}
PLAYER_KEYS = {"id", "label", "number", "team", "slot", "pos", "highlight", "duration"}
TEAM_PLAYER_KEYS = {"id", "slot", "label", "number", "pos"}
CAPTION_KEYS = {"start", "end", "text", "highlights", "words"}

EVENT_KEYS = {
    "place_player": PLAYER_KEYS,
    "place_team": {"team", "formation", "stagger", "players", "depth_shift", "highlight", "badge_text",
                   "allow_invalid_count"},
    "set_formation": {"team", "formation", "duration", "badge_text", "overrides", "allow_invalid_count"},
    "run_arrow": {"id", "player", "path", "arrow_draw_sec", "run_delay_sec", "run_duration_sec", "follow_arrow",
                  "style", "color", "label", "keep_arrow_until", "leave_ghost"},
    "move_player": {"player", "to", "duration", "leave_ghost", "ghost_until"},
    "highlight_zone": {"id", "shape", "points", "center", "rx", "ry", "angle", "u_range", "v_range", "style",
                       "label", "label_pos", "clear_opponents", "clear_team", "clear_margin", "clear_duration",
                       "leave_ghost", "fade_in", "until"},
    "pass_ball": {"id", "from", "to", "duration", "lofted", "show_trail", "trail_until",
                  "cone", "color", "is_goal", "goal_label", "impact", "burst_duration", "shake", "flash"},
    "heatmap": {"id", "points", "label", "intensity", "radius", "fade_in", "until"},
    "fx_burst": {"id", "pos", "anchor", "kind", "label", "duration", "shake", "flash", "color"},
    "link_players": {"id", "players", "closed", "fill_alpha", "color", "label", "until"},
    "callout": {"id", "anchor", "offset", "text", "variant", "until"},
    "camera_focus": {"follow", "preset", "zoom", "center", "duration"},
    "phase_banner": {"eyebrow", "title", "duration"},
    "clear_overlays": {"keep"},
    "data_card": {"id", "kind", "duration", "title", "eyebrow", "data", "kaynak", "scrim"},
}
VALID_EVENTS = set(EVENT_KEYS)

MAX_ARROWS = 3
MAX_ZONES = 2
MAX_STATIC_GAP = 15.0


def check_keys(obj, allowed, ctx, warnings):
    if not isinstance(obj, dict):
        return
    for k in obj:
        if k in allowed or k.startswith("_"):
            continue
        near = difflib.get_close_matches(k, sorted(allowed), n=1, cutoff=0.6)
        hint = f" (bunu mu demek istediniz: '{near[0]}'?)" if near else ""
        warnings.append(f"{ctx}: bilinmeyen alan '{k}' motor tarafindan yok sayilir{hint}")


def check_enum(val, allowed, ctx, field, errors):
    if val is not None and val not in allowed:
        errors.append(f"{ctx}: {field}='{val}' gecersiz (gecerli: {', '.join(sorted(allowed))})")


def check_pos(pt, ctx, errors, warnings):
    if not (isinstance(pt, list) and len(pt) == 2 and all(isinstance(x, (int, float)) for x in pt)):
        errors.append(f"{ctx}: koordinat [u, v] iki sayi olmali, gelen={pt}")
        return
    u, v = pt
    if u < -5 or u > 105 or v < -5 or v > 105:
        errors.append(f"{ctx}: koordinat saha disinda ({u}, {v})")
    elif u < 0 or u > 100 or v < 0 or v > 100:
        warnings.append(f"{ctx}: koordinat cizgi disina tasiyor ({u}, {v})")


def check_positive(ev, key, ctx, errors):
    if key in ev and not (isinstance(ev[key], (int, float)) and ev[key] > 0):
        errors.append(f"{ctx}: {key} pozitif sayi olmali (gelen={ev[key]})")


def check_formation_name(fname, allow_invalid, formations, ctx, errors, warnings):
    if fname in formations:
        return
    nums = [int(x) for x in re.findall(r"\d+", str(fname))]
    if nums:
        total_outfield = sum(nums)
        if total_outfield != 10:
            msg = (f"{ctx}: '{fname}' gecersiz dizilis! Saha oyuncusu toplami={total_outfield} "
                   f"(kaleciyle {total_outfield + 1} kisi olur; 10+1=11 olmali). "
                   f"Muhtemelen '4-3-3' veya '4-2-3-1' demek istediniz.")
            if allow_invalid:
                warnings.append(msg + " allow_invalid_count: true -> oyuncular kaymaz, yalniz rozet gosterilir.")
            else:
                errors.append(msg)
            return
    errors.append(f"{ctx}: tanimsiz dizilis '{fname}'. Hazir liste: {', '.join(sorted(formations.keys()))}")


def is_num(x):
    return isinstance(x, (int, float)) and not isinstance(x, bool)


def check_data_card(ev, ctx, errors, warnings):
    kind = ev.get("kind")
    if kind not in CARD_KINDS:
        errors.append(f"{ctx}: kind='{kind}' gecersiz (gecerli: {', '.join(sorted(CARD_KINDS))})")
        return
    # Kanal kurali: ekrandaki her sayi birincil kaynakta birebir bulunur; kart kaynak satirini gosterir
    if not str(ev.get("kaynak", "")).strip():
        warnings.append(f"{ctx}: 'kaynak' yok. Karttaki sayilarin birincil kaynagini yaz (or. 'Opta, 17.12.2026'); "
                        f"kaynaksiz sayi ekrana konmaz.")
    d = ev.get("data")
    if not isinstance(d, dict):
        errors.append(f"{ctx}: 'data' nesnesi zorunlu.")
        return
    check_keys(d, CARD_DATA_KEYS[kind], f"{ctx}.data", warnings)
    if "team" in d:
        check_enum(d.get("team"), VALID_TEAMS, f"{ctx}.data", "team", errors)
    for k in ("decimals",):
        if k in d and not (isinstance(d[k], int) and 0 <= d[k] <= 3):
            errors.append(f"{ctx}.data: {k} 0-3 arasi tam sayi olmali.")

    if kind == "stat_compare":
        rows = d.get("rows")
        if not (isinstance(rows, list) and rows):
            errors.append(f"{ctx}.data.rows: en az bir satir gerekli.")
            return
        if len(rows) > 5:
            warnings.append(f"{ctx}.data.rows: {len(rows)} satir; 5'ten fazlasi kartta okunmaz.")
        for ri, r in enumerate(rows):
            rctx = f"{ctx}.data.rows[{ri}]"
            check_keys(r, CARD_ROW_KEYS, rctx, warnings)
            if not str(r.get("label", "")).strip():
                errors.append(f"{rctx}: 'label' bos olamaz.")
            for side in ("home", "away"):
                if not is_num(r.get(side)) or r.get(side) < 0:
                    errors.append(f"{rctx}: '{side}' 0 veya pozitif sayi olmali.")

    elif kind in ("big_number", "waffle"):
        v = d.get("value")
        if not is_num(v):
            errors.append(f"{ctx}.data.value: sayi olmali.")
        elif kind == "waffle" and not (0 <= v <= 100):
            errors.append(f"{ctx}.data.value: kutu grafigi 0-100 arasi yuzde ister (gelen={v}).")
        if kind == "waffle" and not str(d.get("label", "")).strip():
            warnings.append(f"{ctx}.data: 'label' yok; yuzdenin neyi gosterdigi yazmali.")

    elif kind == "shot_map":
        shots = d.get("shots")
        if not (isinstance(shots, list) and shots):
            errors.append(f"{ctx}.data.shots: en az bir sut gerekli.")
            return
        for si, s in enumerate(shots):
            sctx = f"{ctx}.data.shots[{si}]"
            check_keys(s, CARD_SHOT_KEYS, sctx, warnings)
            check_pos(s.get("pos"), f"{sctx}.pos", errors, warnings)
            pos = s.get("pos")
            if isinstance(pos, list) and len(pos) == 2 and is_num(pos[0]) and pos[0] < 50:
                warnings.append(f"{sctx}: u={pos[0]} rakip yari sahada degil; harita yalniz u 50-100 araligini gosterir.")
            if "xg" in s and not (is_num(s["xg"]) and 0 <= s["xg"] <= 1):
                errors.append(f"{sctx}: xg 0-1 arasi olmali.")
            check_enum(s.get("result"), SHOT_RESULTS, sctx, "result", errors)
            if "team" in s:
                check_enum(s.get("team"), VALID_TEAMS, sctx, "team", errors)

    elif kind == "player_card":
        if not str(d.get("name", "")).strip():
            errors.append(f"{ctx}.data: 'name' zorunlu.")
        stats = d.get("stats") or []
        if not isinstance(stats, list):
            errors.append(f"{ctx}.data.stats: liste olmali.")
            return
        if len(stats) > 4:
            warnings.append(f"{ctx}.data.stats: {len(stats)} istatistik; 4'ten fazlasi kartta sigmaz.")
        for si, s in enumerate(stats):
            sctx = f"{ctx}.data.stats[{si}]"
            check_keys(s, CARD_STAT_KEYS, sctx, warnings)
            if not str(s.get("label", "")).strip():
                errors.append(f"{sctx}: 'label' bos olamaz.")
            if not is_num(s.get("value")):
                errors.append(f"{sctx}: 'value' sayi olmali.")


def validate(data):
    errors = []
    warnings = []

    fdata = json.loads(FORMATIONS_PATH.read_text(encoding="utf-8"))
    formations = fdata["formations"]
    slot_defaults = fdata["slot_defaults"]

    if not isinstance(data, dict):
        return ["Kok JSON bir nesne olmali."], warnings
    check_keys(data, ROOT_KEYS, "kok", warnings)

    meta = data.get("meta")
    if not isinstance(meta, dict):
        errors.append("Kok 'meta' nesnesi eksik.")
        return errors, warnings
    check_keys(meta, META_KEYS, "meta", warnings)

    dur = meta.get("duration")
    if not isinstance(dur, (int, float)) or dur <= 0:
        errors.append("meta.duration pozitif bir sayi olmali.")
        dur = 30.0

    check_enum(meta.get("theme", "dark-cockpit"), VALID_THEMES, "meta", "theme", errors)
    check_enum(meta.get("aspect", "16:9"), VALID_ASPECTS, "meta", "aspect", errors)
    check_enum(meta.get("orientation"), {"horizontal", "vertical"}, "meta", "orientation", errors)

    teams = data.get("teams") or {}
    check_keys(teams, VALID_TEAMS, "teams", warnings)
    for tk, tv in teams.items():
        check_keys(tv, TEAM_KEYS, f"teams.{tk}", warnings)
        if isinstance(tv, dict):
            check_enum(tv.get("pattern"), KIT_PATTERNS, f"teams.{tk}", "pattern", errors)
            if tv.get("pattern") not in (None, "solid") and not tv.get("color2"):
                warnings.append(f"teams.{tk}: pattern='{tv['pattern']}' icin 'color2' (ikinci renk) yok; pul duz renk cizilir.")
    for bk in ("auto_focus", "prevent_overlap", "stadium_fx"):
        if bk in meta and not isinstance(meta[bk], bool):
            errors.append(f"meta.{bk} true ya da false olmali.")

    fixes = data.get("caption_fixes")
    if fixes is not None and not (isinstance(fixes, dict) and all(isinstance(v, str) for v in fixes.values())):
        errors.append("caption_fixes {\"yanlis\": \"dogru\"} biciminde olmali.")

    events = data.get("events")
    if not isinstance(events, list) or len(events) == 0:
        errors.append("'events' listesi bos veya eksik.")
        return errors, warnings

    known_players = {}
    player_team = {}
    for i, p in enumerate(data.get("initial_players", [])):
        ctx = f"initial_players[{i}]"
        check_keys(p, PLAYER_KEYS, ctx, warnings)
        if "id" not in p:
            errors.append(f"{ctx}: 'id' eksik.")
            continue
        if p["id"] in known_players:
            errors.append(f"{ctx}: '{p['id']}' iki kez tanimli.")
        known_players[p["id"]] = 0.0
        player_team[p["id"]] = p.get("team", "home")
        check_enum(p.get("team"), VALID_TEAMS, ctx, "team", errors)
        if "pos" in p:
            check_pos(p["pos"], f"initial_players[{p['id']}]", errors, warnings)
        elif "slot" in p and p["slot"] not in slot_defaults:
            warnings.append(f"{ctx}: bilinmeyen slot '{p['slot']}', [50,50] kullanilacak.")

    overlay_ids = {}
    windows = {"arrow": [], "zone": []}   # (id, t, until)
    visual_times = []
    clears = []
    card_windows = []   # (t, t_end, ctx): ayni anda tek veri karti

    sorted_evs = sorted(enumerate(events), key=lambda x: x[1].get("t", 0) if isinstance(x[1], dict) else 0)
    for orig_idx, ev in sorted_evs:
        if not isinstance(ev, dict):
            errors.append(f"events[{orig_idx}]: olay bir nesne olmali.")
            continue
        ctx = f"events[{orig_idx}]({ev.get('type', '?')}@{ev.get('t', '?')}s)"
        etype = ev.get("type")
        t = ev.get("t")
        if etype not in VALID_EVENTS:
            near = difflib.get_close_matches(str(etype), sorted(VALID_EVENTS), n=1, cutoff=0.6)
            hint = f" (bunu mu demek istediniz: '{near[0]}'?)" if near else ""
            errors.append(f"{ctx}: gecersiz olay tipi '{etype}'{hint}")
            continue
        if not isinstance(t, (int, float)) or t < 0:
            errors.append(f"{ctx}: 't' 0 veya pozitif sayi olmali.")
            continue
        check_keys(ev, EVENT_KEYS[etype] | {"t", "type"}, ctx, warnings)
        if t > dur + 0.01:
            warnings.append(f"{ctx}: t={t}s toplam sureyi ({dur}s) asiyor.")
        for k in ("duration", "run_duration_sec", "arrow_draw_sec", "fade_in", "clear_duration", "burst_duration", "radius"):
            check_positive(ev, k, ctx, errors)
        check_enum(ev.get("team"), VALID_TEAMS, ctx, "team", errors)
        for k in ("until", "ghost_until", "trail_until"):
            if is_num(ev.get(k)) and ev[k] <= t:
                warnings.append(f"{ctx}: {k} ({ev[k]}) baslangictan ({t}) sonra olmali; bu oge ekranda hic gorunmez.")

        oid = ev.get("id")
        if oid and etype in ("run_arrow", "highlight_zone", "pass_ball", "link_players", "callout", "heatmap"):
            if oid in overlay_ids:
                warnings.append(f"{ctx}: id '{oid}' {overlay_ids[oid]} ile ayni; clear_overlays.keep ikisini birden tutar.")
            overlay_ids[oid] = ctx
        if etype != "clear_overlays":
            visual_times.append(float(t))

        if etype == "place_player":
            pid = ev.get("id")
            if not pid:
                errors.append(f"{ctx}: 'id' zorunlu.")
            else:
                known_players[pid] = t
                player_team.setdefault(pid, ev.get("team", "home"))
            if "pos" in ev:
                check_pos(ev["pos"], ctx, errors, warnings)
            elif "slot" in ev and ev["slot"] not in slot_defaults:
                warnings.append(f"{ctx}: bilinmeyen slot '{ev['slot']}', [50,50] kullanilacak.")
            elif "slot" not in ev:
                warnings.append(f"{ctx}: ne 'pos' ne 'slot' var; oyuncu [50,50]'ye konur.")

        elif etype == "place_team":
            fname = ev.get("formation", "4-3-3")
            check_formation_name(fname, ev.get("allow_invalid_count"), formations, ctx, errors, warnings)
            team = ev.get("team", "home")
            custom = ev.get("players", [])
            for ci, cp in enumerate(custom):
                check_keys(cp, TEAM_PLAYER_KEYS, f"{ctx}.players[{ci}]", warnings)
                if "pos" in cp:
                    check_pos(cp["pos"], f"{ctx}.players[{ci}]", errors, warnings)
            if fname in formations:
                fslots = formations[fname]
                c_by_slot = {c["slot"]: c for c in custom if isinstance(c, dict) and "slot" in c}
                for idx, fs in enumerate(fslots):
                    cp = c_by_slot.get(fs["slot"]) or (custom[idx] if idx < len(custom) else {})
                    pid = cp.get("id") or f"{team}_{fs['slot'].lower()}_{idx}"
                    known_players[pid] = t
                    player_team.setdefault(pid, team)

        elif etype == "set_formation":
            fname = ev.get("formation")
            if not fname:
                errors.append(f"{ctx}: 'formation' zorunlu.")
            else:
                check_formation_name(fname, ev.get("allow_invalid_count"), formations, ctx, errors, warnings)
            team = ev.get("team", "home")
            # Motor gibi: takimin sahada hic oyuncusu yoksa dizilisin 11 oyuncusu otomatik id'lerle girer
            if fname in formations and team not in player_team.values():
                for idx, fs in enumerate(formations[fname]):
                    pid = f"{team}_{fs['slot'].lower()}_{idx}"
                    known_players[pid] = t
                    player_team[pid] = team
            for pid, pos in (ev.get("overrides") or {}).items():
                if pid not in known_players:
                    errors.append(f"{ctx}.overrides: bilinmeyen oyuncu '{pid}'.")
                check_pos(pos, f"{ctx}.overrides[{pid}]", errors, warnings)

        elif etype == "run_arrow":
            pid = ev.get("player")
            if pid and pid not in known_players:
                errors.append(f"{ctx}: bilinmeyen oyuncu '{pid}' (once place_player/place_team ile eklenmeli).")
            path = ev.get("path") or []
            if len(path) == 0 and not pid:
                errors.append(f"{ctx}: 'path' bos ve 'player' yok.")
            if not pid and (len(path) == 1 or (path and path[0] == "auto")):
                errors.append(f"{ctx}: 'auto' ya da tek noktali path icin 'player' gerekli.")
            if len(path) > 3:
                warnings.append(f"{ctx}: path {len(path)} nokta; motor 3'ten fazla noktayi kirik cizgi cizer, "
                                f"yumusak kavis icin [baslangic, kontrol, hedef] kullan.")
            for pi, pt in enumerate(path):
                if pt == "auto" and pi == 0:
                    continue
                check_pos(pt, f"{ctx}.path[{pi}]", errors, warnings)
            check_enum(ev.get("style"), ARROW_STYLES, ctx, "style", errors)
            until = ev.get("keep_arrow_until", dur + 1)
            if "keep_arrow_until" in ev and ev["keep_arrow_until"] <= t:
                warnings.append(f"{ctx}: keep_arrow_until ({ev['keep_arrow_until']}) <= t ({t}).")
            windows["arrow"].append((oid or f"arr_{orig_idx}", float(t), float(until)))

        elif etype == "move_player":
            pid = ev.get("player")
            if pid not in known_players:
                errors.append(f"{ctx}: bilinmeyen oyuncu '{pid}'.")
            check_pos(ev.get("to"), f"{ctx}.to", errors, warnings)

        elif etype == "highlight_zone":
            shape = ev.get("shape", "polygon")
            if shape == "polygon":
                pts = ev.get("points") or []
                if len(pts) < 3:
                    errors.append(f"{ctx}: polygon en az 3 nokta gerektirir.")
                for pi, pt in enumerate(pts):
                    check_pos(pt, f"{ctx}.points[{pi}]", errors, warnings)
            elif shape == "ellipse":
                check_pos(ev.get("center"), f"{ctx}.center", errors, warnings)
                check_positive(ev, "rx", ctx, errors)
                check_positive(ev, "ry", ctx, errors)
            elif shape == "corridor":
                for k in ("u_range", "v_range"):
                    rg = ev.get(k)
                    if not (isinstance(rg, list) and len(rg) == 2 and rg[0] < rg[1]):
                        errors.append(f"{ctx}: {k} [min, max] olmali.")
            else:
                errors.append(f"{ctx}: bilinmeyen shape '{shape}' (gecerli: {', '.join(sorted(ZONE_SHAPES))}).")
            check_enum(ev.get("style"), ZONE_STYLES, ctx, "style", errors)
            check_enum(ev.get("label_pos"), LABEL_POS, ctx, "label_pos", errors)
            check_enum(ev.get("clear_team"), VALID_TEAMS, ctx, "clear_team", errors)
            windows["zone"].append((oid or f"zone_{orig_idx}", float(t), float(ev.get("until", dur + 1))))

        elif etype == "pass_ball":
            for k in ("from", "to"):
                ref = ev.get(k)
                if isinstance(ref, str):
                    if ref not in known_players:
                        errors.append(f"{ctx}.{k}: bilinmeyen oyuncu '{ref}'.")
                elif isinstance(ref, list):
                    check_pos(ref, f"{ctx}.{k}", errors, warnings)
                else:
                    errors.append(f"{ctx}.{k}: oyuncu id veya [u,v] olmali.")
            if "shake" in ev and not (is_num(ev["shake"]) and ev["shake"] >= 0):
                errors.append(f"{ctx}.shake: 0 veya pozitif sayi olmali.")

        elif etype == "heatmap":
            pts = ev.get("points")
            if not (isinstance(pts, list) and len(pts) >= 1):
                errors.append(f"{ctx}.points: en az 1 [u, v] noktasi iceren liste olmali.")
            else:
                for pi, pt in enumerate(pts):
                    if isinstance(pt, list) and len(pt) in (2, 3) and all(is_num(x) for x in pt):
                        check_pos(pt[:2], f"{ctx}.points[{pi}]", errors, warnings)
                    else:
                        errors.append(f"{ctx}.points[{pi}]: [u, v] veya [u, v, agirlik] olmali (gelen={pt}).")
            if "intensity" in ev and not (is_num(ev["intensity"]) and 0 < ev["intensity"] <= 1.5):
                errors.append(f"{ctx}.intensity: 0 ile 1.5 arasi sayi olmali.")

        elif etype == "fx_burst":
            if "pos" in ev:
                check_pos(ev["pos"], f"{ctx}.pos", errors, warnings)
            elif "anchor" in ev:
                anc = ev["anchor"]
                if isinstance(anc, str) and anc not in known_players:
                    errors.append(f"{ctx}.anchor: bilinmeyen oyuncu '{anc}'.")
                elif isinstance(anc, list):
                    check_pos(anc, f"{ctx}.anchor", errors, warnings)
            check_enum(ev.get("kind"), BURST_KINDS, ctx, "kind", errors)
            if "shake" in ev and not (is_num(ev["shake"]) and ev["shake"] >= 0):
                errors.append(f"{ctx}.shake: 0 veya pozitif sayi olmali.")

        elif etype == "link_players":
            pls = ev.get("players") or []
            if len(pls) < 2:
                errors.append(f"{ctx}: en az 2 oyuncu gerekli.")
            for pid in pls:
                if pid not in known_players:
                    errors.append(f"{ctx}: bilinmeyen oyuncu '{pid}'.")

        elif etype == "callout":
            if not str(ev.get("text", "")).strip():
                errors.append(f"{ctx}: 'text' bos olamaz.")
            elif len(str(ev["text"])) > 28:
                warnings.append(f"{ctx}: metin {len(str(ev['text']))} karakter; 28'i gecen balon sahayi kapatir.")
            anc = ev.get("anchor")
            if anc is None:
                warnings.append(f"{ctx}: 'anchor' yok; balon saha ortasina ([50,50]) konur.")
            elif isinstance(anc, str) and anc not in known_players:
                errors.append(f"{ctx}: bilinmeyen anchor oyuncu '{anc}'.")
            elif isinstance(anc, list):
                check_pos(anc, f"{ctx}.anchor", errors, warnings)
            off = ev.get("offset")
            if off is not None and not (isinstance(off, list) and len(off) == 2):
                errors.append(f"{ctx}: offset [x, y] olmali.")
            check_enum(ev.get("variant"), CALLOUT_VARIANTS, ctx, "variant", errors)

        elif etype == "camera_focus":
            follow=ev.get("follow")
            if follow and follow not in known_players and follow!="ball":
                errors.append(f"{ctx}: takip hedefi yok: {follow}")
            pr = ev.get("preset")
            if pr and pr not in VALID_PRESETS:
                errors.append(f"{ctx}: gecersiz kamera on ayari '{pr}' (gecerli: {', '.join(sorted(VALID_PRESETS))}).")
            if not pr and "zoom" not in ev:
                warnings.append(f"{ctx}: ne 'preset' ne 'zoom' var; kamera tam sahaya doner.")
            if "center" in ev:
                check_pos(ev["center"], f"{ctx}.center", errors, warnings)
            check_positive(ev, "zoom", ctx, errors)

        elif etype == "phase_banner":
            if not str(ev.get("title", "")).strip():
                errors.append(f"{ctx}: 'title' bos olamaz.")

        elif etype == "data_card":
            check_data_card(ev, ctx, errors, warnings)
            card_windows.append((float(t), float(t) + float(ev.get("duration", 4.5)), ctx))

        elif etype == "clear_overlays":
            clears.append((float(t), set(ev.get("keep") or []), ctx))

    # clear_overlays.keep icindeki id'ler var mi
    for _, keep, cctx in clears:
        for k in keep:
            if k not in overlay_ids:
                warnings.append(f"{cctx}: keep icindeki '{k}' hicbir olayin id'si degil.")

    # Gorsel hijyen: ayni anda en fazla 3 ok ve 2 taranmis alan
    def effective(items):
        out = []
        for oid, t0, t1 in items:
            for tc, keep, _ in clears:
                if t0 < tc < t1 and oid not in keep:
                    t1 = tc
            out.append((oid, t0, t1))
        return out

    for kind, limit, name in (("arrow", MAX_ARROWS, "ok"), ("zone", MAX_ZONES, "taranmis alan")):
        items = effective(windows[kind])
        for oid, t0, _ in items:
            active = [o for o, a, b in items if a <= t0 + 1e-6 and b > t0 + 1e-6]
            if len(active) > limit:
                warnings.append(f"t={t0:g}s: ekranda ayni anda {len(active)} {name} var (en fazla {limit}): "
                                f"{', '.join(active)}. Eskileri clear_overlays ya da keep_arrow_until/until ile kapat.")
                break

    # Veri kartlari ust uste binmesin; kart suresince altyazi ve tahta surer ama ikinci kart okunmaz
    cw = sorted(card_windows)
    for (a0, a1, actx), (b0, _, bctx) in zip(cw, cw[1:]):
        if b0 < a1 - 0.01:
            warnings.append(f"{bctx}: onceki veri karti ({actx}) {a1:g}s'de kapaniyor; iki kart ust uste biner.")

    # Tempo: 15 sn'den uzun gorsel degisikliksiz aralik
    vt = sorted(set(round(x, 2) for x in visual_times + [0.0, float(dur)]))
    for a, b in zip(vt, vt[1:]):
        if b - a > MAX_STATIC_GAP:
            warnings.append(f"{a:g}-{b:g}s: {b - a:.1f} sn boyunca yeni gorsel olay yok (8-15 sn'de bir degisim olmali).")

    # Altyazi kontrolleri
    caps = data.get("captions") or []
    prev_end = None
    for ci, cap in enumerate(caps):
        cctx = f"captions[{ci}]"
        check_keys(cap, CAPTION_KEYS, cctx, warnings)
        s, e = cap.get("start", 0), cap.get("end", 0)
        if s >= e:
            warnings.append(f"{cctx}: start >= end ({s} >= {e})")
        if e > dur + 0.05:
            warnings.append(f"{cctx}: end={e}s toplam sureyi ({dur}s) asiyor.")
        if prev_end is not None and s < prev_end - 0.01:
            warnings.append(f"{cctx}: bir onceki altyaziyla cakisiyor (start {s} < onceki end {prev_end}).")
        prev_end = e
        for w in cap.get("words") or []:
            if not (s - 0.05 <= w.get("s", s) <= e + 0.05):
                warnings.append(f"{cctx}: '{w.get('w')}' kelimesi ({w.get('s')}) altyazi araliginin disinda.")
                break

    if "broadcast" in data:
        from yayin import check_feed
        check_feed(data["broadcast"],dur,known_players,events,errors,warnings)
    return errors, warnings


def main():
    if len(sys.argv) < 2:
        print("Kullanim: python senaryo_dogrula.py <taktik_senaryo.json>")
        sys.exit(2)
    p = Path(sys.argv[1]).resolve()
    data = json.loads(p.read_text(encoding="utf-8"))
    errors, warnings = validate(data)

    print(f"Dosya  : {p.name}")
    print(f"Sure   : {data.get('meta', {}).get('duration')}s | Olay: {len(data.get('events', []))} | "
          f"Altyazi: {len(data.get('captions', []))}")
    print(f"Hata   : {len(errors)} | Uyari: {len(warnings)}")
    for w in warnings:
        print(f"  [UYARI] {w}")
    for e in errors:
        print(f"  [HATA]  {e}")
    sys.exit(1 if errors else 0)


if __name__ == "__main__":
    main()
