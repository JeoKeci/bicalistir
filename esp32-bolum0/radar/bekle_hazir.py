"""Kart yeniden başlayıp (uptime sıfırlanıp) ayarını bitirene kadar bekler; sonra durumu yazar."""
import json, time, urllib.request, sys
sys.stdout.reconfigure(encoding="utf-8")
ip = json.load(open("cihaz.json", encoding="utf-8"))["ip"]
taban = f"http://{ip}:62587/espectre/v1"
def get(yol, govde=None):
    rq = urllib.request.Request(taban + yol, data=json.dumps(govde).encode() if govde is not None else None, method="GET")
    rq.add_header("Origin", "https://espectre.dev")
    if govde is not None: rq.add_header("Content-Type", "application/json")
    return json.load(urllib.request.urlopen(rq, timeout=4))
onceki, yeniden, bitis = None, False, time.time() + 25 * 60
while time.time() < bitis:
    try:
        h = get("/health"); up = h["uptime_s"]
        if onceki is not None and up < onceki: yeniden = True
        onceki = up
        if yeniden:
            s = get("/sensing")
            if s.get("ready") and not s.get("calibrating"):
                d = get("/diagnostics", {"fields": ["*"]})
                w = get("/wifi")
                print(f"HAZIR: kart yeniden başladı (açık {up} sn), eşik {s['threshold']:.3f}, "
                      f"veri oranı %{d.get('csi_occupancy', 0)*100:.0f}, sinyal {w.get('rssi_dbm')} dBm", flush=True)
                break
    except Exception:
        if onceki is not None and not yeniden:
            pass  # kart fişten çekilmiş olabilir
    time.sleep(2)
else:
    print("25 dk içinde kart yeniden başlayıp hazır olmadı", flush=True)
