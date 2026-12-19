"""Maç saati, yayın akışı ve kareden bağımsız tekrar için ortak model."""
from math import isfinite

SIDES = ("home","away")
KINDS = {"line":2, "offside":1, "lane":2, "shadow":2, "vision":2,
         "compact":3, "gap":2, "count":2, "alternative":2}
def num(x):
    return type(x) in (int,float) and isfinite(x)

def clock(row):
    return row.get("minute") or 0, row.get("added") or 0

def make_feed(data):
    score=data["match"]["score"]
    rows=[dict(e) for e in data.get("events",[]) if e.get("type") in
          ("goal","card","substitution","var","penalty_missed") and e.get("team") in SIDES
          and num(e.get("minute"))]
    # Olay listesi yoksa şut kayıtları tek kaynak. İki listeyi üst üste toplama.
    if not any(r["type"]=="goal" for r in rows):
        for s in data.get("shots",[]):
            if s.get("result")=="goal" and num(s.get("minute")):
                rows.append(dict(s,type="goal"))
    rows.sort(key=clock)
    valid=all(sum(e["type"]=="goal" and e["team"]==side for e in rows)==score[side] for side in SIDES)
    for e in rows:
        if e["type"]=="substitution":
            sub=next((p for p in data.get("lineups",{}).get(e["team"],[]) if p["name"]==e.get("player")),None)
            if sub: e["number"]=sub.get("number")
    return {"source":data["source"]["citation"],"items":rows,"score":score,
            "complete":valid,"momentum":data.get("momentum") or [],
            "xgflow":data.get("xgflow") or {},"cues":[],"clips":[],"tools":[]}

def integrate(scene,data):
    feed=scene["broadcast"]=make_feed(data)
    dur=scene["meta"]["duration"]
    teams=[r for r in scene["events"] if r["type"]=="place_team"]
    feed["cues"].append({"t":0,"minute":0,"tag":"BAŞLANGIÇ DİZİLİŞİ · ŞEMATİK" if teams else "KADRO VERİSİ EKSİK","hideBall":True})
    for r in scene["events"]:
        if r["type"]=="phase_banner" and r["t"]<4:
            r["title"]=" · ".join(scene["teams"][k]["short"] for k in SIDES)
        if r["type"]=="move_player" and not any(x.get("tag")=="ORTALAMA KONUMLAR" for x in feed["cues"]):
            feed["cues"].append({"t":r["t"],"tag":"ORTALAMA KONUMLAR","minute":0,"hideBall":True})
    # Özet kartları maç sonu, vuruş ise kendi maç saatine ait.
    markers=[e for e in scene["events"] if e["type"]=="highlight_zone"]
    if markers:
        ev=markers[0]
        if ev.get("_minute") is not None:
            feed["cues"].append({"t":ev["t"]-.3,"minute":ev["_minute"],"added":ev.get("_added"),
                                 "tag":"ŞUT NOKTASI · TEMSİLİ YERLEŞİM","compact":True})
            feed["cues"].append({"t":ev["until"],"final":True})
    for e in scene["events"]:
        if e["type"]=="data_card":
            feed["cues"].append({"t":e["t"],"final":True,"hidePlayers":True,"hideBall":True})
    # Vuruşun ardından tahtayı aynı kaynak karelerinden tekrar oynat.
    shot=next((r for r in scene["events"] if r.get("id")=="sut_vurus"),None)
    if shot and markers and markers[0].get("_minute") is not None:
        zone=markers[0]
        # Vuruş ve tekrarda şutör sahada ve vuruş konumunun hemen gerisinde kalır.
        side="home" if shot["to"][0]>50 else "away"
        chosen=next((s for s in data.get("shots",[]) if s.get("team")==side and s.get("minute")==zone["_minute"]
                     and s.get("added")==zone.get("_added") and s.get("pos") and
                     abs((s["pos"][0] if side=="home" else 100-s["pos"][0])-shot["from"][0])<.11),None)
        player=next((p for e in teams if e.get("team")==side for p in e["players"]
                     if chosen and p["label"]==chosen.get("player")),None)
        if player:
            center=shot["from"]
            scene["events"].append({"type":"move_player","t":round(shot["t"]-.55,2),
                                    "player":player["id"],"duration":.48,
                                    "to":[center[0]+(-2.7 if side=="home" else 2.7),center[1]]})
            scene["events"].sort(key=lambda r:r["t"])
            for r in feed["cues"]:
                if r.get("minute")==zone["_minute"] and r.get("compact"): r["names"]=[player["id"]]
        start=round(shot["t"]+2.18,2)
        delay=3.4
        for r in scene["events"]:
            if r["t"]>=start: r["t"]=round(r["t"]+delay,2)
        for r in feed["cues"]:
            if r["t"]>=start or (r.get("final") and r["t"]>shot["t"]):
                r["t"]=round(r["t"]+delay,2)
        feed["cues"].append({"t":round(start+delay,2),"final":True,"hideBall":True})
        feed["clips"]=[
          {"t":start,"until":start+1.2,"at":shot["t"]+.09,"rate":0},
          {"t":start+1.2,"until":start+delay,"at":shot["t"]+.09,"rate":.5}]
        for off,tag in ((0,"DURDUR · ŞUT AÇISI"),(1.2,"TEKRAR · AĞIR ÇEKİM")):
            feed["cues"].append({"t":start+off,"minute":zone["_minute"],"added":zone.get("_added"),
                                 "tag":tag,"text":"Temsili yerleşim","compact":True,"names":[player["id"]] if player else []})
        feed["tools"].append({"kind":"vision","t":start,"until":start+1.2,"refs":[shot["from"],shot["to"]],"width":4})
        dur+=delay
    t=round(dur-1.8,2)
    for chart,key in (("momentum","momentum"),("xg","xgflow")):
        if feed[key]:
            feed["cues"].append({"t":t,"final":True,"chart":chart,"duration":5,"hidePlayers":True,"hideBall":True})
            t+=5.3
    feed["cues"].append({"t":round(t,2),"final":True,"text":"Maç sonu"})
    feed["cues"].sort(key=lambda c:c["t"])
    scene["meta"]["duration"]=round(t+2.1,2)
    return scene

def check_feed(feed,dur,players,passes,errors,warnings):
    if not isinstance(feed,dict) or not feed.get("source"):
        errors.append("broadcast.source zorunlu")
        return
    if not isinstance(feed.get("score"),dict) or not all(num(feed["score"].get(side)) for side in SIDES):
        errors.append("broadcast.score eksik")
    for field in ("items","clips","cues","tools","momentum"):
        if not isinstance(feed.get(field),list):
            errors.append(f"broadcast.{field} liste olmalı")
            return
    for item in feed["items"]:
        if not isinstance(item,dict) or not num(item.get("minute")) or item.get("team") not in SIDES:
            errors.append("broadcast.items dakika veya takım eksik")
    if not feed.get("complete"): warnings.append("Gol listesi skorla eşleşmedi. Ara skor gizlendi.")
    for key in ("cues","clips","tools"):
        end=0
        for x in feed.get(key,[]):
            if not isinstance(x,dict) or not num(x.get("t")) or not 0<=x["t"]<dur:
                errors.append(f"broadcast.{key}: geçersiz zaman")
                continue
            if key=="cues":
                if x["t"]<end: errors.append("Yayın işaretleri sıralı olmalı")
                end=x["t"]
                if x.get("chart") and (x["chart"] not in ("xg","momentum") or not feed.get("xgflow" if x["chart"]=="xg" else "momentum")):
                    errors.append("Grafik türü veya verisi eksik")
                continue
            if not num(x.get("until")) or not x["t"]<x["until"]<=dur:
                errors.append(f"{key}: geçersiz bitiş")
                continue
            if key=="clips":
                if x["t"]<end or not num(x.get("at")) or not num(x.get("rate")) or x["rate"]<0 or not 0<=x["at"]<=x["at"]+x["rate"]*(x["until"]-x["t"])<=dur:
                    errors.append("Tekrar aralığı çakışıyor veya kaynak dışında")
                end=x["until"]
            else:
                refs=x.get("refs",[])
                if x.get("kind") not in KINDS or len(refs)<KINDS.get(x.get("kind"),1):
                    errors.append("Geçersiz taktik aracı veya eksik referans")
                for ref in refs:
                    if isinstance(ref,str) and ref in players: continue
                    if not (isinstance(ref,list) and len(ref)==2 and all(num(v) and 0<=v<=100 for v in ref)):
                        errors.append(f"Geçersiz taktik referansı {ref}")
    for r in feed.get("momentum",[]):
        if not isinstance(r,dict) or not all(num(r.get(k)) for k in ("m","v")):
            errors.append("momentum: m ve v sayısal olmalı")
            break
    flow=feed.get("xgflow")
    if flow:
        for side in SIDES:
            prev=[-1,-1]
            if not isinstance(flow,dict) or not flow.get(side):
                errors.append("xgflow: iki takım gerekli")
                break
            for pt in flow[side]:
                if not (isinstance(pt,list) and len(pt)==2 and all(num(v) and v>=prev[i] and v>=0 for i,v in enumerate(pt))):
                    errors.append(f"xgflow.{side}: dakika ve birikimli xG azalamaz")
                    break
                prev=pt
