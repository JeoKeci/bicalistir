#!/usr/bin/env python3
"""mac_verisi.json -> taktik_senaryo.json otomatik tahta ve veri karti ureticisi.

Kullanim:
  python mac_senaryo_uret.py <mac_verisi.json> -o <taktik_senaryo.json>
  python mac_senaryo_uret.py <mac_verisi.json> -o <taktik_senaryo.json> --theme isometric-25d --aspect 16:9 --odak-takim home

Ilkeler:
  - Kaynaksiz veya bos (null) hicbir sayiyi uydurmaz; mevcut alanlardan kart kurar.
  - Zorunlu alan eksikse durur ve kullaniciya mac_verisi_dogrula.py --tamamla onerir.
  - Uretilen taktik_senaryo.json dogrudan senaryo_dogrula.py ve derle.py ile calisir.
"""

import argparse
import json
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")

SCRIPT_DIR = Path(__file__).resolve().parent
SKILL_DIR = SCRIPT_DIR.parent
sys.path.insert(0, str(SCRIPT_DIR))
import mac_verisi_dogrula as mv_val  # noqa: E402
from kaynak_bzzoiro import ayar  # noqa: E402
from yayin import integrate, puller  # noqa: E402


def fmt_tr(val, decimals=0):
    if decimals > 0:
        s = f"{float(val):,.{decimals}f}"
    else:
        s = f"{int(round(float(val))):,}"
    return s.replace(",", "_").replace(".", ",").replace("_", ".")


def card_source(field_obj, base_citation):
    fk = field_obj.get("kaynak") if isinstance(field_obj, dict) else None
    if fk and str(fk).strip():
        return str(fk).strip()
    return base_citation


def merge_sources(sources, base_citation):
    uniq = []
    for s in sources:
        if s and s not in uniq:
            uniq.append(s)
    if not uniq:
        return base_citation
    return " · ".join(uniq)


def choose_focus_team(data, pref="auto"):
    """Kazanan takim. Beraberlikte daha cok sut atan, o da esitse xG'si yuksek olan, sonra ev sahibi."""
    if pref in ("home", "away"):
        return pref
    tstats = data.get("team_stats") or {}

    def toplam(alan):
        obj = tstats.get(alan) if isinstance(tstats.get(alan), dict) else {}
        if mv_val.is_num(obj.get("home")) and mv_val.is_num(obj.get("away")):
            return obj["home"], obj["away"]
        sutlar = mv_val.takim_sutlari(data)
        return tuple(sum(1 if alan == "shots" else (s.get("xg") or 0) for s in sutlar if s.get("team") == side)
                     for side in ("home", "away"))

    score = (data.get("match") or {}).get("score") or {}
    for h, a in ((score.get("home") or 0, score.get("away") or 0), toplam("shots"), toplam("xg")):
        if h != a:
            return "home" if h > a else "away"
    return "home"


def golun_olayi(data, s):
    """Gol olan sutun olay kaydi. Kaynagin iki listesi dakikayi farkli yazabiliyor (90+3 / 90+2, 80 / 79);
    ekrana olay kaydindaki dakika yazilir, cunku skor seridi ve 3D tekrar da onu kullanir."""
    return next((e for e in data.get("events") or [] if isinstance(e, dict) and e.get("type") == "goal"
                 and mv_val.golun_sutu(data, e) is s), None)


def build_team_block(t_in, side):
    return {
        "name": t_in.get("name") or ("Ev Sahibi" if side == "home" else "Deplasman"),
        "short": t_in.get("short") or ("EV" if side == "home" else "DEP"),
        "color": t_in.get("color") or ("#D4FF2A" if side == "home" else "#4DA6FF"),
        "color2": t_in.get("color2") or ("#1E293B" if side == "home" else "#0F172A"),
        "pattern": t_in.get("pattern") or "solid",
        "stroke": t_in.get("stroke") or "#0B1114",
        "text_color": t_in.get("text_color") or "#0B1114",
    }


def build_place_team_players(lineup_list):
    starters = [p for p in (lineup_list or []) if isinstance(p, dict) and p.get("starter", True)][:11]
    out = []
    for p in starters:
        rec = {
            "id": p["id"],
            "label": p["name"],
            "number": p.get("number"),
        }
        if p.get("slot"):
            rec["slot"] = p["slot"]
        out.append(rec)
    return out


def pick_featured_player(data, focus_team):
    hl = (data.get("highlights") or {}).get("featured_player")
    lineups = data.get("lineups") or {}
    if isinstance(hl, dict) and hl.get("name") and hl.get("stats"):
        return hl

    target_id = hl.get("id") if isinstance(hl, dict) else None
    target_team = hl.get("team") if isinstance(hl, dict) else None

    def score_player(p):
        st = p.get("stats") or {}
        pts = 0.0
        if mv_val.is_num(st.get("goals")):
            pts += float(st["goals"]) * 50.0
        if mv_val.is_num(st.get("assists")):
            pts += float(st["assists"]) * 25.0
        if mv_val.is_num(st.get("rating")):
            pts += float(st["rating"]) * 5.0
        if mv_val.is_num(st.get("xg")):
            pts += float(st["xg"]) * 12.0
        if mv_val.is_num(st.get("shots")):
            pts += float(st["shots"]) * 2.0
        return pts

    def player_to_card_stats(p):
        st = p.get("stats") or {}
        rows = []
        spec = [
            ("goals", "Gol", "", 0),
            ("assists", "Asist", "", 0),
            ("shots", "Şut", "", 0),
            ("xg", "xG", "", 2),
            ("pass_accuracy", "Pas isabeti", "%", 0),
            ("key_passes", "Kilit pas", "", 0),
            ("rating", "Reyting", "", 1),
        ]
        for key, lbl, pref, dec in spec:
            v = st.get(key)
            if mv_val.is_num(v):
                if key in ("goals", "assists") and v == 0:
                    continue
                item = {"label": lbl, "value": v}
                if pref:
                    item["prefix"] = pref
                if dec:
                    item["decimals"] = dec
                rows.append(item)
            if len(rows) >= 4:
                break
        return rows

    best = None
    best_score = -1.0
    sides = [target_team] if target_team in ("home", "away") else [focus_team, "away" if focus_team == "home" else "home"]
    for side in sides:
        # Sonradan girenler de aday: 26 dakikada 3 gol atan yedek, 90 dakika oynayandan once gelir.
        # Hic oynamayan yedegin istatistigi olmadigi icin asagida elenir.
        for p in lineups.get(side) or []:
            if not isinstance(p, dict):
                continue
            if target_id and p.get("id") != target_id:
                continue
            cstats = player_to_card_stats(p)
            if len(cstats) < 2:
                continue
            sc = score_player(p) + (10.0 if side == focus_team else 0.0)
            if sc > best_score:
                best_score = sc
                best = {
                    "id": p.get("id"),
                    "name": p["name"],
                    "number": p.get("number"),
                    "team": side,
                    "position": {"G":"Kaleci","M":"Orta saha","F":"Forvet","D":"Defans"}.get(p.get("position"),p.get("position") or p.get("slot") or "Oyuncu"),
                    "stats": cstats,
                    "heatmap_points": p.get("heatmap_points"),
                }
    return best


def pick_waffle_card(data, focus_team, base_citation):
    hl = (data.get("highlights") or {}).get("waffle_stat")
    if isinstance(hl, dict) and mv_val.is_num(hl.get("value")) and hl.get("label"):
        return {
            "eyebrow": hl.get("eyebrow") or "ORAN",
            "title": hl.get("title") or "Maç oranı",
            "data": {
                "value": hl["value"],
                "prefix": hl.get("prefix", "%"),
                "label": hl["label"],
                "team": hl.get("team", focus_team),
            },
            "kaynak": card_source(hl, base_citation),
        }

    tstats = data.get("team_stats") or {}
    tname = (data.get("teams") or {}).get(focus_team, {}).get("name") or "Takım"

    pos = tstats.get("possession")
    if isinstance(pos, dict) and mv_val.is_num(pos.get(focus_team)):
        return {
            "eyebrow": "TOPLA OYNAMA",
            "title": "Top kimde kaldı?",
            "data": {
                "value": round(float(pos[focus_team])),
                "prefix": "%",
                "label": f"{tname} topla oynama oranı",
                "team": focus_team,
            },
            "kaynak": card_source(pos, base_citation),
        }

    pacc = tstats.get("pass_accuracy")
    if isinstance(pacc, dict) and mv_val.is_num(pacc.get(focus_team)):
        return {
            "eyebrow": "PAS İSABETİ",
            "title": "Pas doğruluğu",
            "data": {
                "value": round(float(pacc[focus_team])),
                "prefix": "%",
                "label": f"{tname} isabetli pas oranı",
                "team": focus_team,
            },
            "kaynak": card_source(pacc, base_citation),
        }

    return None


def pick_big_number_card(data, focus_team, base_citation):
    hl = (data.get("highlights") or {}).get("big_number_stat")
    if isinstance(hl, dict) and mv_val.is_num(hl.get("value")) and hl.get("label"):
        d = {
            "value": hl["value"],
            "label": hl["label"],
            "team": hl.get("team", focus_team),
        }
        for k in ("sub", "prefix", "suffix", "decimals"):
            if hl.get(k) is not None:
                d[k] = hl[k]
        return {
            "eyebrow": hl.get("eyebrow") or "MAÇIN SAYISI",
            "title": hl.get("title") or "Öne çıkan sayı",
            "data": d,
            "kaynak": card_source(hl, base_citation),
        }

    tstats = data.get("team_stats") or {}
    tname = (data.get("teams") or {}).get(focus_team, {}).get("name") or "Takım"
    score = (data.get("match") or {}).get("score") or {}
    goals = score.get(focus_team)

    xg = tstats.get("xg")
    sh = tstats.get("shots")
    if isinstance(xg, dict) and mv_val.is_num(xg.get(focus_team)):
        sub_parts = []
        if isinstance(sh, dict) and mv_val.is_num(sh.get(focus_team)):
            sub_parts.append(f"{int(sh[focus_team])} şut")
        if mv_val.is_num(goals):
            kk = sum(isinstance(e, dict) and mv_val.kendi_kalesine(e) and e.get("team") == focus_team for e in data.get("events") or [])
            sub_parts.append(f"{int(goals)} gol" + (f" (kendi kalesine: {kk})" if kk else ""))
        return {
            "eyebrow": "GOL BEKLENTİSİ",
            "title": tname,
            "data": {
                "value": round(float(xg[focus_team]), 2),
                "decimals": 2,
                "label": "Toplam gol beklentisi (xG)",
                "sub": " · ".join(sub_parts) if sub_parts else "Maç sonu xG",
                "team": focus_team,
            },
            "kaynak": card_source(xg, base_citation),
        }

    if isinstance(sh, dict) and mv_val.is_num(sh.get(focus_team)):
        sot = tstats.get("shots_on_target")
        sub = f"{int(sot[focus_team])} isabetli" if (isinstance(sot, dict) and mv_val.is_num(sot.get(focus_team))) else ""
        return {
            "eyebrow": "HÜCUM HACMİ",
            "title": tname,
            "data": {
                "value": int(sh[focus_team]),
                "label": "Toplam şut sayısı",
                "sub": sub,
                "team": focus_team,
            },
            "kaynak": card_source(sh, base_citation),
        }
    return None


def generate_scenario(data, theme="isometric-25d", aspect="16:9", focus_pref="auto", card_dur=4.6, brand=""):
    match = data["match"]
    src = data["source"]
    base_cit = src["citation"]
    teams_in = data["teams"]
    lineups_in = data.get("lineups") or {}
    tstats = data.get("team_stats") or {}
    shots_in = mv_val.takim_sutlari(data)

    focus_team = choose_focus_team(data, focus_pref)
    home_name = teams_in["home"]["name"]
    away_name = teams_in["away"]["name"]
    h_sc = match["score"]["home"]
    a_sc = match["score"]["away"]
    comp = match.get("competition") or "Maç Analizi"
    mdate = match.get("date") or ""
    tr_date = f"{mdate[8:10]}.{mdate[5:7]}.{mdate[0:4]}" if len(mdate) == 10 else mdate

    events = []
    t = 0.3

    # 1. Ev sahibi ve deplasman kadrolari sahaya dizilir
    h_players = build_place_team_players(lineups_in.get("home"))
    a_players = build_place_team_players(lineups_in.get("away"))

    ev_home_team = {
        "t": round(t, 2),
        "type": "place_team",
        "team": "home",
        "formation": teams_in["home"].get("formation"),
        "stagger": 0.06,
    }
    if h_players:
        ev_home_team["players"] = h_players
    available=set()
    for side, players in (("home",h_players),("away",a_players)):
        fm=mv_val.load_formations()[0].get(teams_in[side].get("formation"),[])
        if len(players)==11 and fm and {p.get("slot") for p in players}=={r["slot"] for r in fm}:
            available.add(side)
    if "home" in available: events.append(ev_home_team)

    t += 1.0
    ev_away_team = {
        "t": round(t, 2),
        "type": "place_team",
        "team": "away",
        "formation": teams_in["away"].get("formation"),
        "depth_shift": -6,
        "stagger": 0.05,
        "badge_text": False,
    }
    if a_players:
        ev_away_team["players"] = a_players
    if "away" in available: events.append(ev_away_team)

    # 2. Mac baslik bandi
    t += 1.3
    events.append({
        "t": round(t, 2),
        "type": "phase_banner",
        "eyebrow": f"{comp.upper()} · {tr_date}" if tr_date else comp.upper(),
        "title": f"{home_name} {h_sc} - {a_sc} {away_name}",
        "duration": 2.4,
    })
    t += 2.7

    # 3. Ortalama pozisyonlar mevcutsa oyunculari gercek ortalama yerlerine kaydir
    avg_moves = []
    for side in ("home", "away"):
        if side not in available: continue
        for p in (lineups_in.get(side) or []):
            if isinstance(p, dict) and p.get("starter", True) and isinstance(p.get("avg_pos"), list) and len(p["avg_pos"]) == 2:
                pos = p["avg_pos"]
                # Away takimi sahada sagdan sola dizildigi icin u ayna kontrolu (ev 0->100, deplasman 100->0)
                to_pt = [round(100.0 - float(pos[0]), 1), round(100-float(pos[1]), 1)] if side == "away" else [round(float(pos[0]), 1), round(float(pos[1]), 1)]
                avg_moves.append((p["id"], to_pt))

    if avg_moves and len(avg_moves)==11*len(available):
        events.append({
            "t": round(t, 2),
            "type": "phase_banner",
            "eyebrow": "ORTALAMA POZİSYONLAR",
            "title": "Topla buluşma ortalaması" if data.get("_avg_pos_kaynak")=="heatmaps_ortalamasi" else "Ortalama konumlar",
            "duration": 1.8,
        })
        for pid, to_pt in avg_moves:
            events.append({
                "t": round(t + 0.3, 2),
                "type": "move_player",
                "player": pid,
                "to": to_pt,
                "duration": 1.2,
                "leave_ghost": False,
            })
        t += 2.4

    # 4. KART 1: stat_compare (mevcut takim istatistiklerinden en cok 5 satir)
    stat_priority = [
        ("possession", "Topla oynama", "%", 0),
        ("shots", "Şut", "", 0),
        ("shots_on_target", "İsabetli şut", "", 0),
        ("xg", "xG", "", 2),
        ("big_chances", "Büyük şans", "", 0),
        ("corners", "Korner", "", 0),
        ("pass_accuracy", "Pas isabeti", "%", 0),
        ("fouls", "Faul", "", 0),
    ]
    rows = []
    row_sources = []
    for key, def_lbl, def_pref, def_dec in stat_priority:
        obj = tstats.get(key)
        if not isinstance(obj, dict):
            continue
        if mv_val.is_num(obj.get("home")) and mv_val.is_num(obj.get("away")):
            r = {
                "label": obj.get("label") or def_lbl,
                "home": obj["home"],
                "away": obj["away"],
            }
            if obj.get("prefix") or def_pref:
                r["prefix"] = obj.get("prefix") or def_pref
            if obj.get("suffix"):
                r["suffix"] = obj["suffix"]
            if obj.get("decimals") is not None or def_dec:
                r["decimals"] = obj.get("decimals") if obj.get("decimals") is not None else def_dec
            rows.append(r)
            row_sources.append(card_source(obj, base_cit))
        if len(rows) >= 5:
            break

    if len(rows) >= 2:
        events.append({
            "t": round(t, 2),
            "type": "data_card",
            "id": "kart_istatistik",
            "kind": "stat_compare",
            "duration": card_dur,
            "eyebrow": "MAÇ ÖZETİ",
            "title": f"{teams_in['home'].get('short') or home_name} vs {teams_in['away'].get('short') or away_name}",
            "data": {"rows": rows},
            "kaynak": merge_sources(row_sources, base_cit),
        })
        t += card_dur + 0.6

    # 5. KART 2: shot_map (gercek koordinatli sut haritasi — varsa!)
    focus_shots = [
        s for s in shots_in
        if isinstance(s, dict)
        and s.get("team") == focus_team
        and isinstance(s.get("pos"), list)
        and len(s["pos"]) == 2
        and float(s["pos"][0]) >= 50.0
    ]
    if focus_shots:
        # Saha uzerinde once gol/en yuksek xG bolgesine odak + yayin sut konisi ve gol darbesi (v1.3)
        top_shot = max(focus_shots, key=lambda s: (1 if s.get("result") == "goal" else 0, float(s.get("xg") or 0)))
        has_ranking = all(mv_val.is_num(s.get("xg")) for s in focus_shots)
        saat = (golun_olayi(data, top_shot) if top_shot.get("result") == "goal" else None) or top_shot
        dakika, added = saat.get("minute"), saat.get("added")
        minute = str(dakika) if dakika is not None else ""
        if added: minute += f"+{added}"
        if minute: minute += "' "
        is_away_focus = (focus_team == "away")
        z_u_raw, z_v_raw = float(top_shot["pos"][0]), float(top_shot["pos"][1])
        board_u = round(100.0 - z_u_raw, 1) if is_away_focus else round(z_u_raw, 1)
        board_v = round(100-z_v_raw if is_away_focus else z_v_raw, 1)
        goal_u = 0.5 if is_away_focus else 99.5
        events.append({
            "t": round(t, 2),
            "type": "camera_focus",
            "preset": "defense_half" if is_away_focus else "attack_half",
            "duration": 0.9,
        })
        events.append({
            "t": round(t + 0.3, 2),
            "type": "highlight_zone",
            "id": "bolge_en_tehlikeli",
            "_minute": dakika, "_added": added, "_player": top_shot.get("player"),
            "shape": "ellipse",
            "center": [round(min(96.0, max(4.0, board_u)), 1), round(min(90.0, max(10.0, board_v)), 1)],
            "rx": 7.5,
            "ry": 9.5,
            "angle": 0,
            "style": "hatched_red" if top_shot.get("result") == "goal" else "hatched_lime",
            "label": minute + ("GOL BÖLGESİ" if top_shot.get("result")=="goal" else ("EN YÜKSEK xG" if has_ranking else "ŞUT NOKTASI")),
            "until": round(t + 2.6, 2),
        })
        is_goal_shot = (top_shot.get("result") == "goal")
        shot_ev = {
            "t": round(t + 0.55, 2),
            "type": "pass_ball",
            "id": "sut_vurus",
            "from": [board_u, board_v],
            "to": [goal_u, top_shot.get("goal_y")],
            "duration": 0.62,
            "cone": True,
            "impact": True,
            "is_goal": is_goal_shot,
            "trail_until": round(t + 2.6, 2),
        }
        if is_goal_shot: shot_ev["goal_label"] = minute+"GOL!"
        if top_shot.get("result") in ("goal","saved") and mv_val.is_num(top_shot.get("goal_y")) and 0<=top_shot["goal_y"]<=100:
            if is_away_focus: shot_ev["to"][1]=100-shot_ev["to"][1]
            events.append(shot_ev)
        t += 2.85

        mapped_shots = []
        for s in focus_shots:
            item = {
                "pos": [round(float(s["pos"][0]), 1), round(float(s["pos"][1]), 1)],
                **({"xg": s["xg"]} if mv_val.is_num(s.get("xg")) else {}),
                "result": s.get("result") or "off",
            }
            if s.get("player"):
                item["player"] = s["player"]
            if mv_val.is_num(s.get("minute")):
                item["minute"] = int(s["minute"])
            mapped_shots.append(item)

        total = (tstats.get("shots") or {}).get(focus_team)
        sum_parts = [f"{int(total)} şut" if total == len(mapped_shots) else "Koordinatlı şutlar"]
        if total is not None and total != len(mapped_shots): sum_parts.append(f"Toplam {int(total)} şut")
        focus_name = teams_in[focus_team]["name"]
        events.append({
            "t": round(t, 2),
            "type": "data_card",
            "id": "kart_sut_haritasi",
            "kind": "shot_map",
            "duration": card_dur + 0.4,
            "eyebrow": "ŞUT HARİTASI",
            "title": f"{focus_name} şutları",
            "data": {
                "team": focus_team,
                "summary": " · ".join(sum_parts),
                "shots": mapped_shots,
            },
            "kaynak": base_cit,
        })
        # Kamera tam sahaya kart acikken doner; kart kapaninca bos sahada beklenmez
        events.append({
            "t": round(t + 0.3, 2),
            "type": "camera_focus",
            "preset": "full",
            "duration": 0.8,
        })
        t += card_dur + 1.0

    # 6. KART 3: waffle (10x10 oran kutu grafigi)
    waffle = pick_waffle_card(data, focus_team, base_cit)
    if waffle:
        events.append({
            "t": round(t, 2),
            "type": "data_card",
            "id": "kart_oran",
            "kind": "waffle",
            "duration": card_dur - 0.4,
            "eyebrow": waffle["eyebrow"],
            "title": waffle["title"],
            "data": waffle["data"],
            "kaynak": waffle["kaynak"],
        })
        t += card_dur + 0.3

    # 7. KART 4: player_card (macin one cikan oyuncusu + varsa canli termal isi haritasi)
    feat = pick_featured_player(data, focus_team)
    if feat:
        hm_pts = feat.get("heatmap_points")
        has_hm = isinstance(hm_pts, list) and len(hm_pts) >= 3
        if has_hm:
            board_hm = [
                [round(100.0 - float(p[0]), 1), round(100-float(p[1]), 1)] if feat.get("team") == "away"
                else [round(float(p[0]), 1), round(float(p[1]), 1)]
                for p in hm_pts
            ]
            events.append({
                "t": round(t, 2),
                "type": "heatmap",
                "id": "hm_one_cikan",
                "points": board_hm,
                "label": f"ISI HARİTASI · {feat['name'].upper()}",
                "intensity": 0.88,
                "radius": 9.0,
                "fade_in": 0.65,
                "until": round(t + 2.5, 2),
            })
        # Balon, mac sonunda oyuncunun adini tasiyan pula baglanir (yedek, yerine girdigi oyuncunun pulundadir).
        # Oyundan cikan ya da kirmizi kart goren oyuncunun pulu yoktur: balon konmaz, kart yine gelir.
        pul = puller(data, feat["team"]).get(feat["name"]) if feat.get("team") in available else None
        if pul:
            events.append({
                "t": round(t, 2),
                "type": "callout",
                "id": "bal_one_cikan",
                "anchor": pul,
                "text": "ÖNE ÇIKAN",
                "variant": "accent",
                "until": round(t + (2.3 if has_hm else 1.4), 2),
            })
            t += 2.35 if has_hm else 1.1
        elif has_hm:
            t += 2.35
        events.append({
            "t": round(t, 2),
            "type": "data_card",
            "id": "kart_oyuncu",
            "kind": "player_card",
            "duration": card_dur - 0.2,
            "eyebrow": "OYUNCU KARTI",
            "data": {
                "name": feat["name"],
                "number": feat.get("number") or "",
                "team": feat["team"],
                "position": feat["position"],
                "stats": feat["stats"],
            },
            "kaynak": base_cit,
        })
        t += card_dur + 0.4

    # 8. KART 5: big_number (tek buyuk sayi)
    bignum = pick_big_number_card(data, focus_team, base_cit)
    if bignum:
        events.append({
            "t": round(t, 2),
            "type": "data_card",
            "id": "kart_buyuk_sayi",
            "kind": "big_number",
            "duration": card_dur - 0.8,
            "eyebrow": bignum["eyebrow"],
            "title": bignum["title"],
            "data": bignum["data"],
            "kaynak": bignum["kaynak"],
        })
        t += card_dur - 0.2

    # 9. Temiz kapanis sahnesi
    events.append({
        "t": round(t, 2),
        "type": "clear_overlays",
        "keep": [],
    })
    events.append({
        "t": round(t + 0.1, 2),
        "type": "camera_focus",
        "preset": "full",
        "duration": 0.7,
    })
    total_dur = round(t + 2.0, 1)

    scenario = {
        "version": "1.5",
        "_not": f"mac_senaryo_uret.py tarafindan {src.get('provider') or 'mac_verisi.json'} verisinden otomatik uretildi.",
        "meta": {
            "title": f"{home_name} {h_sc}-{a_sc} {away_name}",
            "eyebrow": f"{comp.upper()} · {tr_date}" if tr_date else comp.upper(),
            "brand": brand,
            "duration": total_dur,
            "aspect": aspect,
            "theme": theme,
            "chroma": False,
        },
        "teams": {
            "home": build_team_block(teams_in["home"], "home"),
            "away": build_team_block(teams_in["away"], "away"),
        },
        "initial_players": [],
        "events": events,
        "captions": [],
    }
    return integrate(scenario,data)


def main():
    ap = argparse.ArgumentParser(description="mac_verisi.json -> taktik_senaryo.json otomatik uretici.")
    ap.add_argument("mac_verisi", help="Girdi mac_verisi.json yolu")
    ap.add_argument("-o", "--output", default="taktik_senaryo.json", help="Cikti taktik_senaryo.json yolu")
    ap.add_argument("--theme", default="isometric-25d", choices=["dark-cockpit", "tactical-notebook", "isometric-25d"])
    ap.add_argument("--aspect", default="16:9", choices=["16:9", "9:16"])
    ap.add_argument("--odak-takim", default="auto", choices=["auto", "home", "away"], help="Sut haritasi ve oran karti odak takimi (auto: kazanan)")
    ap.add_argument("--marka", default=None, help="Sag ustteki kanal adi. Verilmezse ayarlar.json'daki \"marka\", o da yoksa bos")
    ap.add_argument("--kart-sure", type=float, default=4.6, help="Her veri kartinin ekranda kalma suresi (sn)")
    ap.add_argument("--zorla-eksiksiz", action="store_true", help="Istege bagli eksik alan varsa da dur ve uyar")
    args = ap.parse_args()

    in_path = Path(args.mac_verisi)
    if not in_path.is_file():
        sys.exit(f"HATA: mac_verisi.json bulunamadi: {in_path}")

    data = json.loads(in_path.read_text(encoding="utf-8"))
    errors, warnings, missing = mv_val.validate_match_data(data)
    for w in warnings: print("UYARI:",w)
    zorunlu = [m for m in missing if m.get("onem") == "zorunlu"]

    if errors or zorunlu:
        print("HATA: mac_verisi.json gecersiz veya zorunlu alanlar eksik:")
        for e in errors:
            print(f"  [HATA] {e}")
        for m in zorunlu:
            print(f"  [ZORUNLU EKSIK] {m['alan']}: {m['soru']}")
        print(f"\nTamamlamak icin: python {SCRIPT_DIR / 'mac_verisi_dogrula.py'} {in_path} --tamamla")
        sys.exit(1)

    if args.zorla_eksiksiz and missing:
        print("DURDURULDU (--zorla-eksiksiz): Bos/eksik alanlar var, once kullaniciya sorun:")
        for m in missing:
            print(f"  [{m['onem'].upper()}] {m['alan']} -> {m['soru']}")
        sys.exit(2)

    scenario = generate_scenario(
        data,
        theme=args.theme,
        aspect=args.aspect,
        focus_pref=args.odak_takim,
        card_dur=args.kart_sure,
        brand=args.marka if args.marka is not None else (ayar("marka") or ""),
    )

    from senaryo_dogrula import validate
    err, warn = validate(scenario)
    for w in warn: print("UYARI:",w)
    if err: sys.exit("HATA: " + " / ".join(err))
    out_path = Path(args.output)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(scenario, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    cards = [e["kind"] for e in scenario["events"] if e.get("type") == "data_card"]
    print(f"Uretildi: {out_path}")
    print(f"Sure    : {scenario['meta']['duration']} sn | Tema: {args.theme} | Oran: {args.aspect}")
    print(f"Olaylar : {len(scenario['events'])} | Kartlar ({len(cards)}): {', '.join(cards) if cards else 'yok'}")
    if missing:
        print(f"Not     : {len(missing)} istege bagli alan bos oldugu icin atlandi/varsayilan kullanildi.")
        for m in missing:
            print(f"  - {m['alan']}: {m['varsayilan_davranis']}")


if __name__ == "__main__":
    main()
