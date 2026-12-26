"""Sanal araba: arabanın gerçek telefon sayfası (main/sayfa.html) ve gerçek karar kodu, bilgisayardaki sahte odada (25 Aralık 2026, Claude).
Kullanım: python -X utf8 sanal.py   ->  http://127.0.0.1:8074 (solda telefon sayfası, sağda oda), yalnız sayfa: /araba"""
import ctypes as C
import json
import math
import subprocess
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from sahte_araba import KOD, Araba, D, Oda, coz

sys.stdout.reconfigure(encoding="utf-8")
B = Path(__file__).resolve().parent
class Ozet(C.Structure): _fields_ = [(k, C.c_int32) for k in ("mod", "adim", "n", "carpma", "engel", "sikisma", "esik", "hiz")] + [("kalan", C.c_float), ("x", C.c_float), ("y", C.c_float), ("durum", C.c_char * 48), ("neden", C.c_char * 96), ("prog", C.c_char * 96)]
ODA = Oda(520, 420, kutular=[(80, 380, 80, 40, 0), (470, 60, 50, 60, 0), (30, 110, 30, 70, 0)], ayaklar=[(x, y, 1.8) for x in (230, 330) for y in (180, 250)] + [(280, 320, 2)], alcaklar=[(330, 398, 75, 22, 0)])
A = Araba(ODA, 150, 220, 20, tohum=4, takili=dict(akim=1, anahtar=0, sarsinti=1, yol=0), goz_sira=1, menzil=110, on=5.0, kaz=.85, olu=26, fark=.05)
K = threading.Lock(); NABIZ = [0.0]; WEB = [False]; IZ = []

BEYIN = dict(no=0, cumle="", komut="", neden="", ms=0, parca=0, dusunuyor=0); BK = threading.Lock(); BP = [None]

def dusun(c):
    """Cümleyi arabadaki beyin koduna sorar (cikti/beyin_dene.exe, main/ içindeki modelle); süre arabadakine benzesin diye 0,4 sn beklenir."""
    with BK:
        if BP[0] is None: BP[0] = subprocess.Popen([str(B / "cikti/beyin_dene.exe"), str(B.parent / "main/arabakomut.bin"), str(B.parent / "main/arabakomut_tok.bin")], stdin=subprocess.PIPE, stdout=subprocess.PIPE)
        BEYIN.update(cumle=c, komut="", neden="", dusunuyor=1); t = time.time(); p = BP[0]; p.stdin.write((" ".join(c.split()) + "\n").encode()); p.stdin.flush(); _, k, n = p.stdout.readline().decode().rstrip("\r\n").split("\t")[:3]; time.sleep(max(0, .4 - time.time() + t))
        with K:
            r, pr = coz(k); d = None if r else (D.hareket_dur(A.h, C.byref(A.d), "dur komutu".encode()) and None) if pr.n == 1 and pr.a[0].is_ == 5 else D.hareket_baslat(A.h, C.byref(pr), C.byref(A.d)); WEB[0] = True; NABIZ[0] = time.time()
        BEYIN.update(no=BEYIN["no"] + 1, komut=k, neden="anlayamadım" if r else d.decode() if d else "", ms=int((time.time() - t) * 1000), parca=int(n), dusunuyor=0)

def kos():
    son = time.perf_counter()
    while True:
        time.sleep(.005); simdi = time.perf_counter()
        with K:
            while son + .01 <= simdi:
                son += .01; n = len(A.olaylar)
                if WEB[0] and A.suruyor() and time.time() - NABIZ[0] > 1.5: D.hareket_dur(A.h, C.byref(A.d), "telefon sustu".encode())
                A.d.akim_var = 1; A.d.akim_ma = (abs(A.m.sol) + abs(A.m.sag)) * 3.1 + (300 if A.degiyor else 0) if hasattr(A, "m") else 0
                A.adim()
                for o in A.olaylar[n:]: IZ.append(o)
                if len(A.izler) > 4000: del A.izler[:1000]

def hal(gor):
    o = Ozet(); D.hareket_ozet(A.h, C.byref(A.d), C.byref(o)); d, m = A.d, getattr(A, "m", None); s = lambda b: b.decode("utf-8")
    son = len(IZ); gor = 0 if gor > son else max(gor, son - 8)
    return dict(mod=o.mod, durum=s(o.durum), neden=s(o.neden), prog=s(o.prog), adim=o.adim, n=o.n, sol=d.sol_mm, sag=d.sag_mm, esik=o.esik, hiz=o.hiz, an=[d.on_sol, d.on_sag, d.arka], aci=round(d.aci, 1), yol=round(d.yol_cm, 1), akim=round(d.akim_ma),
                pil=6.1, devrik=d.devrik, m=[m.sol, m.sag, m.fren] if m else [0, 0, 0], carpma=o.carpma, engel=o.engel, kalan=round(o.kalan), x=round(o.x, 1), y=round(o.y, 1), var=dict(sol=d.sol_takili, sag=d.sag_takili, an=d.anahtar_var, aci=d.aci_var, acikart=1, yol=d.yol_var, akim=1),
                olay=[[i + 1, KOD.index(IZ[i][1]), IZ[i][2]] for i in range(gor, son)], son=son, beyin=BEYIN)

ODA_SAYFA = """<!doctype html><meta charset=utf-8><title>Sanal araba</title><style>body{margin:0;background:#0d1017;display:flex;height:100vh;font:14px system-ui;color:#93a0b5}iframe{border:0;width:470px;height:100%}main{flex:1;display:grid;place-items:center;min-width:0}canvas{max-width:96%;max-height:92vh;border-radius:14px}@media(max-width:950px){body{flex-direction:column-reverse}iframe{width:100%;height:62vh}main{max-height:38vh}canvas{max-height:36vh}}</style>
<iframe src=/araba></iframe><main><canvas id=c width=1040 height=840></canvas></main><script>
const c=document.getElementById('c').getContext('2d'),f=q=>[q[0]*2,840-q[1]*2];let O;
function cok(p,d,k){c.beginPath();p.forEach((q,i)=>i?c.lineTo(...f(q)):c.moveTo(...f(q)));c.closePath();if(d){c.fillStyle=d;c.fill()}if(k){c.strokeStyle=k;c.lineWidth=2;c.stroke()}}
async function ciz(){const s=await(await fetch('/konum')).json();O=O||await(await fetch('/odaveri')).json();c.fillStyle='#efe6d2';c.fillRect(0,0,1040,840);
O.kutu.forEach(k=>cok(k,'#6d7890'));O.alcak.forEach(k=>cok(k,'#dcb98f','#a87b45'));O.ayak.forEach(a=>{c.beginPath();c.arc(...f(a),a[2]*2,0,7);c.fillStyle='#5a3c28';c.fill()});
c.beginPath();s.iz.forEach((q,i)=>i?c.lineTo(...f(q)):c.moveTo(...f(q)));c.strokeStyle='#ff8a1f';c.lineWidth=3;c.stroke();cok(s.govde,s.deger?'#ff5a4d':'#c23a2e','#5a120c');c.beginPath();c.arc(...f(s.on),7,0,7);c.fillStyle='#35b56a';c.fill();setTimeout(ciz,60)}ciz()</script>"""

class H(BaseHTTPRequestHandler):
    def log_message(s, *a): pass
    def ver(s, b, tur="application/json", kod=200):
        b = b if isinstance(b, bytes) else (b if isinstance(b, str) else json.dumps(b, ensure_ascii=False)).encode(); s.send_response(kod); s.send_header("Content-Type", tur + "; charset=utf-8"); s.send_header("Content-Length", str(len(b))); s.send_header("Cache-Control", "no-store"); s.end_headers(); s.wfile.write(b)
    def do_GET(s):
        u = urlparse(s.path); q = {k: v[0] for k, v in parse_qs(u.query).items()}; y = u.path
        if y == "/": return s.ver(ODA_SAYFA, "text/html")
        if y == "/araba": return s.ver((B.parent / "main/sayfa.html").read_bytes(), "text/html")
        if y == "/s": threading.Thread(target=dusun, args=(q.get("m", ""),), daemon=True).start(); return s.ver(dict(oldu=True))
        with K:
            if y == "/d":
                if "n" in q: NABIZ[0] = time.time()
                return s.ver(hal(int(q.get("o", 0))))
            if y == "/konum":
                c, n = math.cos(A.a), math.sin(A.a); g = lambda u_, v: [round(A.x + u_ * c - v * n, 1), round(A.y + u_ * n + v * c, 1)]
                return s.ver(dict(iz=[[round(x, 1), round(y_, 1)] for x, y_ in A.izler[-1500:]] + [[A.x, A.y]], govde=[g(A.on, -7.5), g(A.on, 7.5), g(-A.arka, 7.5), g(-A.arka, -7.5)], on=g(A.on - 2, 0), deger=A.degiyor))
            if y == "/odaveri": return s.ver(dict(kutu=[Oda.kose(k) for k in ODA.kutular], alcak=[Oda.kose(k) for k in ODA.alcaklar], ayak=ODA.ayaklar))
            if y == "/k":
                r, p = coz(q.get("p", ""))
                if r: D.kalip_hata.restype = C.c_char_p; return s.ver(dict(oldu=False, neden=D.kalip_hata(r).decode()))
                if p.n == 1 and p.a[0].is_ == 5: D.hareket_dur(A.h, C.byref(A.d), "dur komutu".encode()); return s.ver(dict(oldu=True, neden=""))
                n = D.hareket_baslat(A.h, C.byref(p), C.byref(A.d)); WEB[0] = True; NABIZ[0] = time.time(); return s.ver(dict(oldu=n is None, neden=n.decode() if n else ""))
            if y == "/dur": D.hareket_dur(A.h, C.byref(A.d), "telefondan DUR".encode()); return s.ver(b"", kod=204)
            if y == "/m": D.hareket_elle(A.h, C.byref(A.d), int(q.get("s", 0)), int(q.get("g", 0)), 400); return s.ver(b"", kod=204)
            if y == "/ayar": return s.ver(dict(hiz_yavas=[45, 30, 100], hiz_normal=[58, 30, 100], esik_taban=[150, 30, 600], teker_var=[1, 0, 1]))
        s.ver(b"", kod=204)

if __name__ == "__main__":
    threading.Thread(target=kos, daemon=True).start(); print("Sanal araba: http://127.0.0.1:8074", flush=True); ThreadingHTTPServer(("127.0.0.1", 8074), H).serve_forever()
