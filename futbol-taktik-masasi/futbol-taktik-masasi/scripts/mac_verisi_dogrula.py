#!/usr/bin/env python3
"""mac_verisi.json sema, koordinat, kaynak ve eksik veri dogrulayicisi.

Kullanim:
  python mac_verisi_dogrula.py <mac_verisi.json>
  python mac_verisi_dogrula.py <mac_verisi.json> --json
  python mac_verisi_dogrula.py <mac_verisi.json> --tamamla
  python mac_verisi_dogrula.py <mac_verisi.json> --doldur team_stats.possession=54-46 --kaynak "TFF, 13.12.2026"

Cikis kodlari:
  0 = Hata yok (istege bagli eksikler uyari olarak listelenebilir)
  1 = Sema hatasi veya zorunlu eksik veri var
"""

import argparse
import json
import re
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")

SKILL_DIR = Path(__file__).resolve().parent.parent
FORMATIONS_PATH = SKILL_DIR / "templates" / "formations.json"

KIT_PATTERNS = {"solid", "stripes", "hoops", "halves", "sash"}
SHOT_RESULTS = {"goal", "saved", "blocked", "off", "unknown"}
VALID_TEAMS = {"home", "away"}
EVENT_TYPES = {"goal", "card", "substitution", "var", "penalty_missed", "period", "other"}

CORE_TEAM_STATS = [
    ("possession", "Topla oynama", "%", 0, "Ev sahibi ve deplasman topla oynama yüzdesi (örn: 54-46)"),
    ("shots", "Şut", "", 0, "Ev sahibi ve deplasman toplam şut sayısı (örn: 14-12)"),
    ("shots_on_target", "İsabetli şut", "", 0, "Ev sahibi ve deplasman isabetli şut sayısı (örn: 7-3)"),
    ("xg", "xG", "", 2, "Ev sahibi ve deplasman gol beklentisi / xG (örn: 2.56-0.94)"),
    ("big_chances", "Büyük şans", "", 0, "Ev sahibi ve deplasman büyük şans sayısı (örn: 4-2)"),
    ("corners", "Korner", "", 0, "Ev sahibi ve deplasman korner sayısı (örn: 3-5)"),
    ("pass_accuracy", "Pas isabeti", "%", 0, "Ev sahibi ve deplasman pas isabeti yüzdesi (örn: 83-81)"),
]


def load_formations():
    with open(FORMATIONS_PATH, "r", encoding="utf-8") as f:
        d = json.load(f)
    return d.get("formations", {}), d.get("slot_defaults", {})


def is_num(x):
    return isinstance(x, (int, float)) and not isinstance(x, bool)


def kale_noktasi(gy, gz):
    """Bzzoiro'nun kale ağzı noktası -> (goal_y, goal_z).

    Kaynak kale ağzını sahadan ayrı ölçekle verir: direkler 45,2 ve 54,8, üst direk 38. 50'nin üstü
    şutu çekenin SOLUdur; şut noktasında (pos.y) ise 50'nin altı soldur. goal_y burada şut noktasıyla
    aynı eksene (0 = sol taç, 100 = sağ taç, 68 m) çevrilir; goal_z üst direğin yüzdesi olur (100 = 2,44 m).
    """
    y = round(max(0.0, min(100.0, 50 - (gy - 50) * (7.32 / 9.6) / 0.68)), 2) if is_num(gy) else None
    return y, round(gz / 38 * 100, 1) if is_num(gz) else None


def mac_oku(yol):
    """mac_verisi.json'u okur. v2.0 ve öncesinin çektiği Bzzoiro dosyalarında (version 1.0) goal_y ve goal_z
    kaynağın ham ölçeğinde duruyordu, top kaleye ters köşeden ve alçaktan giriyordu: burada çevrilir, maçı yeniden çekmek gerekmez."""
    data = json.loads(Path(yol).read_text(encoding="utf-8"))
    kaynak = data.get("source") if isinstance(data, dict) else None
    if isinstance(kaynak, dict) and str(data.get("version")) == "1.0" and "bzzoiro" in f"{kaynak.get('provider')} {kaynak.get('url')}".lower():
        for s in data["shots"] if isinstance(data.get("shots"), list) else []:
            if isinstance(s, dict):
                s["goal_y"], s["goal_z"] = kale_noktasi(s.get("goal_y"), s.get("goal_z"))
        data["version"] = "1.1"
    return data


def kendi_kalesine(ev):
    """Gol olayi kendi kalesine mi? BSD "owngoal" gelir; elle doldurulan dosyada "kendi kalesine" de olur."""
    d = re.sub(r"[^a-z]", "", str(ev.get("detail") or "").lower())
    return ev.get("type") == "goal" and d in ("owngoal", "own", "kendikalesine")


def golun_sutu(data, ev):
    """Gol olayinin sut kaydi ya da None. Kaynagin olay listesi ile sut haritasi dakikayi bir farkli
    yazabiliyor (79 / 80): ayni oyuncunun en yakin golu alinir. Ad tutmuyorsa yalniz o dakikada takimin tek
    golu varsa eslenir. Olay golu bir oyuncuya, sut haritasi kendi kalesine yazdiysa kayitlar celisir: None."""
    if not is_num(ev.get("minute")):
        return None
    aday = [s for s in data.get("shots") or [] if isinstance(s, dict) and s.get("result") == "goal"
            and s.get("team") == ev.get("team") and is_num(s.get("minute")) and abs(s["minute"] - ev["minute"]) <= 1
            and (kendi_kalesine(ev) or not s.get("own_goal"))]
    ayni = [s for s in aday if s.get("player") == ev.get("player")]
    if ayni:
        return min(ayni, key=lambda s: abs(s["minute"] - ev["minute"]))
    tam = [s for s in aday if s["minute"] == ev["minute"]]
    return tam[0] if len(tam) == 1 else None


def kendi_kalesine_sut(data, s):
    """Sut kaydi kendi kalesine gol mu? (own_goal isareti ya da eslesen gol olayi; eski dosyada isaret yoktur)"""
    return bool(s.get("own_goal")) or s.get("result") == "goal" and any(
        isinstance(e, dict) and kendi_kalesine(e) and golun_sutu(data, e) is s for e in data.get("events") or [])


def takim_sutlari(data):
    """Kendi kalesine goller disindaki sutlar. Kaynak o golleri takimin sut ve xG toplamina saymaz."""
    return [s for s in data.get("shots") or [] if isinstance(s, dict) and not kendi_kalesine_sut(data, s)]


def check_pos(pt, ctx, errors, warnings, attacking_half_only=False):
    if not (isinstance(pt, list) and len(pt) == 2 and all(is_num(v) for v in pt)):
        errors.append(f"{ctx}: koordinat [u, v] iki sayi olmali (gelen={pt})")
        return
    u, v = float(pt[0]), float(pt[1])
    if u < 0 or u > 100 or v < 0 or v > 100:
        errors.append(f"{ctx}: koordinat 0-100 disinda ({u}, {v})")
    elif attacking_half_only and u < 50:
        warnings.append(f"{ctx}: sut u={u} kendi yari sahasinda; shot_map yalniz u=50-100 araligini cizer")


def parse_pair(text, decimals=0):
    s = text.strip().replace("%", "").replace(",", ".")
    parts = [p for p in re.split(r"[\s\-/:;|]+", s) if p]
    if len(parts) != 2:
        raise ValueError("Iki deger girilmeli (orn: 54-46 veya 2.56-0.94)")
    a, b = float(parts[0]), float(parts[1])
    if decimals == 0 and a.is_integer() and b.is_integer():
        return int(a), int(b)
    return round(a, max(decimals, 2)), round(b, max(decimals, 2))


def detect_missing_fields(data, formations):
    """Mevcut eksik_alanlar kayitlarini koruyarak yeni tespit edilen bos alanlari ekler."""
    existing = {}
    for item in data.get("eksik_alanlar") or []:
        if isinstance(item, dict) and item.get("alan"):
            existing[item["alan"]] = dict(item)

    def add_missing(alan, onem, aciklama, soru, varsayilan):
        if alan not in existing:
            existing[alan] = {
                "alan": alan,
                "onem": onem,
                "aciklama": aciklama,
                "soru": soru,
                "varsayilan_davranis": varsayilan,
            }

    match = data.get("match") or {}
    score = match.get("score") or {}
    if not is_num(score.get("home")) or not is_num(score.get("away")):
        add_missing(
            "match.score",
            "zorunlu",
            "Mac skoru eksik.",
            "Mac skorunu girin (ev-deplasman, orn: 3-1):",
            "Skor olmadan senaryo basligi eksik kalir.",
        )
    else:
        existing.pop("match.score", None)

    src = data.get("source") or {}
    if not str(src.get("citation") or "").strip():
        add_missing(
            "source.citation",
            "zorunlu",
            "Birincil kaynak satiri (source.citation) bos.",
            "Ekrandaki veri kartlarinda gorunecek kaynak satirini yazin (orn: Bzzoiro Sports Data, 13.12.2026):",
            "Kaynak olmadan veri karti uretilmez.",
        )
    else:
        existing.pop("source.citation", None)

    teams = data.get("teams") or {}
    lineups = data.get("lineups") or {}
    for side, tr_side in (("home", "Ev sahibi"), ("away", "Deplasman")):
        t = teams.get(side) or {}
        tname = t.get("name") or tr_side
        fm = t.get("formation")
        if not fm or fm not in formations:
            add_missing(
                f"teams.{side}.formation",
                "istege_bagli",
                f"{tname} dizilisi eksik veya standart listede yok ({fm}).",
                f"{tname} dizilisini girin (orn: 4-2-3-1, 4-3-3, 3-5-2; gecmek icin bos):",
                "Dizilis gosterilmez.",
            )
        else:
            existing.pop(f"teams.{side}.formation", None)

        pl_list = lineups.get(side) or []
        starters = [p for p in pl_list if isinstance(p, dict) and p.get("starter", True)]
        if len(starters) < 11:
            add_missing(
                f"lineups.{side}",
                "istege_bagli",
                f"{tname} ilk 11 kadrosu eksik ({len(starters)}/11 oyuncu).",
                f"{tname} ilk 11 oyuncu isimlerini girmek ister misiniz? (gecmek icin bos birakin)",
                "Eksik kadro sahaya cikarilmaz.",
            )
        else:
            existing.pop(f"lineups.{side}", None)
            has_avg = sum(1 for p in starters if isinstance(p.get("avg_pos"), list) and len(p["avg_pos"]) == 2)
            if has_avg == 0:
                add_missing(
                    f"lineups.{side}[].avg_pos",
                    "istege_bagli",
                    f"{tname} ortalama oyuncu pozisyonlari kaynaktan bos dondu.",
                    f"{tname} icin standart dizilis ({fm or '4-3-3'}) kullanilsin mi? (ozel konum girmeyecekseniz bos birakin)",
                    "Standart dizilis koordinatlari kullanilir.",
                )
            else:
                existing.pop(f"lineups.{side}[].avg_pos", None)

    tstats = data.get("team_stats") or {}
    for key, label, prefix, dec, soru in CORE_TEAM_STATS:
        obj = tstats.get(key)
        filled = isinstance(obj, dict) and is_num(obj.get("home")) and is_num(obj.get("away"))
        alan = f"team_stats.{key}"
        if not filled:
            add_missing(
                alan,
                "istege_bagli",
                f"'{label}' istatistigi kaynaktan gelmedi veya bos.",
                f"{soru} (gecmek icin bos birakin):",
                f"'{label}' satiri istatistik kartindan cikarilir.",
            )
        else:
            existing.pop(alan, None)

    shots = data.get("shots") or []
    valid_shots = [s for s in shots if isinstance(s, dict) and isinstance(s.get("pos"), list) and len(s["pos"]) == 2]
    if not valid_shots:
        add_missing(
            "shots",
            "istege_bagli",
            "Koordinatli sut haritasi verisi bos.",
            "Sut haritasi koordinatlarini elle eklemek ister misiniz? (gecmek icin bos birakin)",
            "shot_map veri karti senaryodan cikarilir.",
        )
    else:
        existing.pop("shots", None)

    return list(existing.values())


def validate_match_data(data):
    errors = []
    warnings = []
    formations, slot_defaults = load_formations()

    if not isinstance(data, dict):
        return ["Kok JSON bir nesne (dict) olmali."], [], []

    match = data.get("match")
    if not isinstance(match, dict):
        errors.append("match bolumu zorunludur.")
    else:
        score = match.get("score")
        if not isinstance(score, dict) or not is_num(score.get("home")) or not is_num(score.get("away")):
            errors.append("match.score.home ve match.score.away sayisal olmali.")

    source = data.get("source")
    if not isinstance(source, dict) or not str(source.get("citation") or "").strip():
        errors.append("source.citation zorunludur: ekrana kaynagi olmayan sayi konmaz.")

    teams = data.get("teams")
    if not isinstance(teams, dict):
        errors.append("teams bolumu zorunludur.")
    else:
        for side in ("home", "away"):
            t = teams.get(side)
            if not isinstance(t, dict):
                errors.append(f"teams.{side} eksik.")
                continue
            if not str(t.get("name") or "").strip():
                errors.append(f"teams.{side}.name zorunludur.")
            pat = t.get("pattern")
            if pat is not None and pat not in KIT_PATTERNS:
                errors.append(f"teams.{side}.pattern='{pat}' gecersiz (gecerli: {', '.join(sorted(KIT_PATTERNS))})")
            if pat and pat != "solid" and not t.get("color2"):
                warnings.append(f"teams.{side}: pattern='{pat}' icin color2 tanimli degil; duz renk cizilir.")
            fm = t.get("formation")
            if fm is not None and fm not in formations:
                warnings.append(
                    f"teams.{side}.formation='{fm}' templates/formations.json listesinde yok "
                    f"(hazirlar: {', '.join(sorted(formations))})."
                )

    lineups = data.get("lineups") or {}
    if not isinstance(lineups, dict):
        errors.append("lineups bir nesne (home/away) olmali.")
    else:
        seen_ids = set()
        for side in ("home", "away"):
            plist = lineups.get(side) or []
            if not isinstance(plist, list):
                errors.append(f"lineups.{side} bir liste olmali.")
                continue
            starters = 0
            for i, p in enumerate(plist):
                ctx = f"lineups.{side}[{i}]"
                if not isinstance(p, dict):
                    errors.append(f"{ctx}: oyuncu nesne olmali.")
                    continue
                pid = p.get("id")
                if not pid:
                    errors.append(f"{ctx}: 'id' zorunlu.")
                elif pid in seen_ids:
                    errors.append(f"{ctx}: tekrar eden oyuncu id='{pid}'.")
                else:
                    seen_ids.add(pid)
                if not p.get("name"):
                    errors.append(f"{ctx}: 'name' zorunlu.")
                if p.get("starter", True):
                    starters += 1
                slot = p.get("slot")
                if slot and slot not in slot_defaults:
                    warnings.append(f"{ctx}: bilinmeyen slot='{slot}'.")
                if p.get("avg_pos") is not None:
                    check_pos(p["avg_pos"], f"{ctx}.avg_pos", errors, warnings)
            if 0 < starters < 11:
                warnings.append(f"lineups.{side}: yalniz {starters} ilk-11 oyuncusu var (11 beklenir).")
            elif starters > 11:
                errors.append(f"lineups.{side}: {starters} ilk-11 oyuncusu var (en fazla 11 olabilir).")

    tstats = data.get("team_stats") or {}
    if isinstance(tstats, dict):
        for k, obj in tstats.items():
            if k.startswith("_") or obj is None:
                continue
            if not isinstance(obj, dict):
                errors.append(f"team_stats.{k}: nesne olmali.")
                continue
            h, a = obj.get("home"), obj.get("away")
            if (h is None) != (a is None):
                warnings.append(f"team_stats.{k}: bir taraf dolu ({h}), digeri bos ({a}).")
            if h is not None and not is_num(h):
                errors.append(f"team_stats.{k}.home sayi olmali (gelen={h}).")
            if a is not None and not is_num(a):
                errors.append(f"team_stats.{k}.away sayi olmali (gelen={a}).")
        pos_obj = tstats.get("possession")
        if isinstance(pos_obj, dict) and is_num(pos_obj.get("home")) and is_num(pos_obj.get("away")):
            tot_pos = pos_obj["home"] + pos_obj["away"]
            if abs(tot_pos - 100) > 2.0:
                warnings.append(f"team_stats.possession toplami {tot_pos} (100 beklenir).")
        sh_obj, sot_obj = tstats.get("shots"), tstats.get("shots_on_target")
        if (
            isinstance(sh_obj, dict)
            and isinstance(sot_obj, dict)
            and is_num(sh_obj.get("home"))
            and is_num(sot_obj.get("home"))
        ):
            if sot_obj["home"] > sh_obj["home"]:
                errors.append("team_stats: ev sahibi isabetli sut, toplam suttan buyuk olamaz.")
            if is_num(sh_obj.get("away")) and is_num(sot_obj.get("away")) and sot_obj["away"] > sh_obj["away"]:
                errors.append("team_stats: deplasman isabetli sut, toplam suttan buyuk olamaz.")

    shots = data.get("shots") or []
    if not isinstance(shots, list):
        errors.append("shots bir liste olmali.")
    else:
        xg_sum = {"home": 0.0, "away": 0.0}
        xg_cnt = {"home": 0, "away": 0}
        for i, s in enumerate(shots):
            ctx = f"shots[{i}]"
            if not isinstance(s, dict):
                errors.append(f"{ctx}: nesne olmali.")
                continue
            tm = s.get("team")
            if tm not in VALID_TEAMS:
                errors.append(f"{ctx}: team='{tm}' gecersiz ('home' veya 'away').")
            res = s.get("result")
            if res not in SHOT_RESULTS:
                errors.append(f"{ctx}: result='{res}' gecersiz ({', '.join(sorted(SHOT_RESULTS))}).")
            if s.get("xg") is None:
                warnings.append(f"{ctx}: xG yok, nötr işaret kullanılır.")
            if res=="unknown": warnings.append(f"{ctx}: şut sonucu bilinmiyor.")
            if s.get("pos") is not None:
                check_pos(s["pos"], f"{ctx}.pos", errors, warnings, attacking_half_only=True)
            xg = s.get("xg")
            if xg is not None:
                if not is_num(xg) or xg < 0 or xg > 1:
                    errors.append(f"{ctx}: xg 0-1 arasinda olmali (gelen={xg}).")
                elif tm in VALID_TEAMS and not kendi_kalesine_sut(data, s):
                    xg_sum[tm] += float(xg)
                    xg_cnt[tm] += 1
        xg_stat = tstats.get("xg") if isinstance(tstats, dict) else None
        if isinstance(xg_stat, dict):
            for side in ("home", "away"):
                if xg_cnt[side] > 0 and is_num(xg_stat.get(side)):
                    diff = abs(xg_sum[side] - float(xg_stat[side]))
                    if diff > 0.005 * (xg_cnt[side] + 1) + 1e-9:    # her sut iki haneye yuvarli
                        warnings.append(
                            f"xG tutarlilik uyarisi ({side}): kaynagin takim toplami {xg_stat[side]}, sutlarin toplami "
                            f"{xg_sum[side]:.2f} (fark {diff:.2f}). Videoda kaynagin takim toplami yazar."
                        )

    events = data.get("events") or []
    if not isinstance(events, list):
        errors.append("events bir liste olmali.")
    else:
        for i, ev in enumerate(events):
            ctx = f"events[{i}]"
            if not isinstance(ev, dict):
                errors.append(f"{ctx}: nesne olmali.")
                continue
            if ev.get("type") not in EVENT_TYPES:
                warnings.append(f"{ctx}: type='{ev.get('type')}' standart disi.")
            if ev.get("team") not in VALID_TEAMS and ev.get("type") not in {"period"}:
                warnings.append(f"{ctx}: team='{ev.get('team')}' gecersiz.")
            zincir = ev.get("sequence")
            if zincir is not None and not (isinstance(zincir, list) and all(isinstance(z, dict) for z in zincir)):
                errors.append(f"{ctx}.sequence: nesnelerden olusan liste olmali.")
            else:
                for zi, z in enumerate(zincir or []):
                    for k in ("from", "to", "keeper"):
                        if z.get(k) is not None:
                            check_pos(z[k], f"{ctx}.sequence[{zi}].{k}", errors, warnings)

    if not errors:
        for side in ("home","away"):
            n = (tstats.get("shots") or {}).get(side)
            plotted = sum(1 for r in takim_sutlari(data) if r.get("team")==side and r.get("pos") and r["pos"][0]>=50)
            if n is not None and n!=plotted:
                warnings.append(f"{side}: koordinatlı şut {plotted}, kaynak toplamı {n}.")
            starters = [p for p in (lineups.get(side) or []) if p.get("starter",True)]
            slots = [p.get("slot") for p in starters if p.get("slot")]
            if len(set(slots))!=len(slots): errors.append(f"{side}: mükerrer mevki")
            if any(p.get("number") is None for p in starters):
                warnings.append(f"{side}: forma numarası eksik, numarasız gösterilir.")
            if any(p.get("slot")=="GK" and str(p.get("position")).upper() in ("D","M","F","FORVET") for p in starters):
                errors.append(f"{side}: kaleci mevkisi tutarsız.")
        if not match.get("date"): warnings.append("Maç tarihi bilinmiyor.")
        if any(type(score[k]) is not int or score[k]<0 for k in VALID_TEAMS):
            errors.append("Skor negatif olmayan tam sayı olmalı.")
        for r in shots:
            if r.get("goal_y") is not None and (not is_num(r["goal_y"]) or not 0<=r["goal_y"]<=100):
                errors.append("goal_y 0..100 olmalı.")
        for side in VALID_TEAMS:
            recorded=[e for e in events if e.get("team")==side and e.get("type")=="goal"]
            if any(e.get("type")=="goal" for e in events) and len(recorded)!=score[side]:
                warnings.append(f"{side}: gol olayları ve skor tutarsız.")
            if any(p.get("starter",True) and not p.get("slot") for p in lineups.get(side,[])):
                warnings.append(f"{side}: ilk 11 mevkisi eksik, tahtaya alınmayacak.")
        for r in events+shots:
            for k in ("minute","added"):
                if r.get(k) is not None and (type(r[k])!=int or r[k]<0):
                    errors.append(f"{k}: negatif olmayan tam sayı olmalı.")
    missing = detect_missing_fields(data, formations)
    return errors, warnings, missing


def apply_patch(data, alan, val_str, kaynak=None):
    """Tek bir eksik alani kullanicidan gelen metinle gunceller."""
    val_str = val_str.strip()
    if not val_str:
        return False

    if alan == "match.score":
        h, a = parse_pair(val_str, 0)
        data.setdefault("match", {}).setdefault("score", {})["home"] = int(h)
        data["match"]["score"]["away"] = int(a)
        return True

    if alan == "source.citation":
        data.setdefault("source", {})["citation"] = val_str
        return True

    m_fm = re.match(r"^teams\.(home|away)\.formation$", alan)
    if m_fm:
        side = m_fm.group(1)
        data.setdefault("teams", {}).setdefault(side, {})["formation"] = val_str
        return True

    m_st = re.match(r"^team_stats\.([a-z0-9_]+)$", alan)
    if m_st:
        key = m_st.group(1)
        meta = {k: (lbl, pref, dec) for k, lbl, pref, dec, _ in CORE_TEAM_STATS}
        lbl, pref, dec = meta.get(key, (key, "", 0))
        h, a = parse_pair(val_str, dec)
        ts = data.setdefault("team_stats", {})
        cur = ts.get(key) if isinstance(ts.get(key), dict) else {}
        cur["home"] = h
        cur["away"] = a
        cur.setdefault("label", lbl)
        if pref:
            cur.setdefault("prefix", pref)
        if dec:
            cur.setdefault("decimals", dec)
        if kaynak:
            cur["kaynak"] = kaynak
        ts[key] = cur
        return True

    raise ValueError(f"'{alan}' alani otomatik tek-satir doldurmayi desteklemiyor; JSON dosyasindan duzenleyin.")


def interactive_fill(data, missing, default_kaynak=None):
    """Eksik alanlari terminalde kullaniciya tek tek sorar."""
    fillable_prefixes = ("match.score", "source.citation", "teams.", "team_stats.")
    changed = 0
    user_kaynak = default_kaynak

    print("\n--- EKSIK VERI TAMAMLAMA (Gecmek icin Enter'a basin) ---")
    for item in missing:
        alan = item["alan"]
        if not alan.startswith(fillable_prefixes) or "[]" in alan:
            print(f"  [Bilgi] {alan}: {item['aciklama']} -> {item['varsayilan_davranis']}")
            continue
        print(f"\n[{item['onem'].upper()}] {alan}")
        print(f"  Durum : {item['aciklama']}")
        try:
            ans = input(f"  {item['soru']} ").strip()
        except EOFError:
            break
        if not ans:
            print(f"  -> Gecildi ({item['varsayilan_davranis']})")
            continue
        if alan.startswith("team_stats.") and not user_kaynak:
            k_in = input("  Bu verinin birincil kaynagi nedir? (orn: TFF / Mac Ozeti, 13.12.2026): ").strip()
            if k_in:
                user_kaynak = k_in
        try:
            if apply_patch(data, alan, ans, kaynak=user_kaynak):
                changed += 1
                print(f"  -> Kaydedildi: {alan} = {ans}" + (f" (Kaynak: {user_kaynak})" if alan.startswith("team_stats.") and user_kaynak else ""))
        except ValueError as e:
            print(f"  ! Gecersiz bicim ({e}); alan atlandi.")
    return changed


def main():
    ap = argparse.ArgumentParser(description="mac_verisi.json dogrulayici ve eksik veri tamamlayici.")
    ap.add_argument("dosya", help="mac_verisi.json yolu")
    ap.add_argument("--json", action="store_true", help="Makine okunur JSON raporu yaz")
    ap.add_argument("--tamamla", action="store_true", help="Eksik verileri terminalde kullaniciya sorup kaydet")
    ap.add_argument("--doldur", action="append", default=[], help="Toplu doldurma: alan=deger (birden fazla verilebilir)")
    ap.add_argument("--kaynak", default=None, help="--doldur veya --tamamla ile girilen verilerin birincil kaynagi")
    ap.add_argument("--guncelle-eksikler", action="store_true", help="Tespit edilen eksik_alanlar listesini dosyaya yazar")
    args = ap.parse_args()

    path = Path(args.dosya)
    if not path.is_file():
        sys.exit(f"HATA: dosya bulunamadi: {path}")

    data = mac_oku(path)

    dirty = False
    if args.doldur:
        for spec in args.doldur:
            if "=" not in spec:
                sys.exit(f"HATA: --doldur bicimi 'alan=deger' olmali (gelen: {spec})")
            k, v = spec.split("=", 1)
            apply_patch(data, k.strip(), v.strip(), kaynak=args.kaynak)
            dirty = True

    errors, warnings, missing = validate_match_data(data)

    if args.tamamla and missing:
        if interactive_fill(data, missing, default_kaynak=args.kaynak) > 0:
            dirty = True
            errors, warnings, missing = validate_match_data(data)

    if dirty or args.guncelle_eksikler:
        data["eksik_alanlar"] = missing
        with open(path, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
            f.write("\n")

    zorunlu_eksik = [m for m in missing if m.get("onem") == "zorunlu"]
    istege_eksik = [m for m in missing if m.get("onem") != "zorunlu"]

    if args.json:
        out = {
            "ok": len(errors) == 0 and len(zorunlu_eksik) == 0,
            "errors": errors,
            "warnings": warnings,
            "eksik_alanlar": missing,
        }
        print(json.dumps(out, ensure_ascii=False, indent=2))
        sys.exit(0 if out["ok"] else 1)

    print(f"Dosya: {path}")
    print(f"Sonuc: {len(errors)} HATA, {len(warnings)} UYARI, {len(missing)} EKSIK ALAN ({len(zorunlu_eksik)} zorunlu, {len(istege_eksik)} istege bagli)")

    if errors:
        print("\nHATALAR:")
        for e in errors:
            print(f"  [HATA] {e}")
    if warnings:
        print("\nUYARILAR:")
        for w in warnings:
            print(f"  [UYARI] {w}")
    if missing:
        print("\nEKSIK ALANLAR (Kullaniciya sorulabilir veya bos birakilip gecilebilir):")
        for m in missing:
            print(f"  [{m['onem'].upper()}] {m['alan']} -> {m['aciklama']}")
            print(f"      Soru: {m['soru']}")
            print(f"      Gecilirse: {m['varsayilan_davranis']}")

    sys.exit(1 if (errors or zorunlu_eksik) else 0)


if __name__ == "__main__":
    main()
