"""Canlı oda: 3D sahneyi konuşarak yönet. "Kalecinin gözünden göster" dersin, kamera uçar.

Kullanım:
  python canli.py <klasör>                         # sahne3d.py ya da tekrar3d.py çıktısı (içinde hf/ olan klasör)
  python canli.py <klasör> --port 8123 --tarayici yok --mikrofon yok --hafif
  python canli.py <klasör> --film                  # son oturumun konuşmasından yüksek kaliteli film projesi
  python canli.py <klasör> --film kayit.wav        # başka bir ses ya da ses_coz.py çıktısı (.json)

Tarayıcıda "Mikrofonla başla"ya basılır ve konuşulur. Söylenebilecekler: python soz_kamera.py
Tuşlar: boşluk oynat/dur · 1 fotoğraf · 2 çevresinde dön · 3 kaleci gözü · 4 top · 5 tepe · 6 kale arkası · 7 vuranın omzu
        8 yayın · 9 sahaya ser · R geri · Y yağmur · T tribün · Enter komut yaz · G yazıları gizle · H yardım · F tam ekran
Fare: sürükle = etrafında gez, teker = yaklaş.

Ses bu bilgisayardan çıkmaz: konuşma burada, faster-whisper ile yazıya çevrilir. Oturumun sesi ve komutları
<klasör>/canli/ içine yazılır; --film aynı konuşmadan aynı sahneyi film kalitesinde kurar.
"""

import argparse
import copy
import json
import math
import mimetypes
import os
import queue
import re
import sys
import threading
import time
import wave
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlsplit

import numpy as np

import sahne3d as s3
import soz_kamera as sk

IPUCU = ("Maç sahnesi. Kalecinin gözünden göster. Etrafında dön. Dur. Oynat. Yavaş çekim. Geri sar. Topun arkasından bak. "
         "Yukarıdan göster. Kalenin arkasından göster. Üç boyuta çevir. Fotoğrafı sahaya ser. Fotoğrafa dön. "
         "Dokuz numaranın gözünden göster. Yağmur yağsın. Tribünler coşsun. Kaleciyle top arasını ölç. Çizimleri sil.")


# ------------------------------------------------------------------ sahne
def sahne_oku(klasor):
    """(S, assets klasörü): sahne3d.py ya da tekrar3d.py çıktısı."""
    for ad in ("sahne.json", "tekrar3d_sahne.json"):
        if (klasor / ad).is_file():
            S = json.loads((klasor / ad).read_text(encoding="utf-8"))
            S = S.get("sahne", S)
            if "_canli" not in S:
                sys.exit(f"HATA: {klasor / ad} eski sürümle yazılmış; sahne3d.py ya da tekrar3d.py ile yeniden kurun.")
            return S, klasor / "hf" / "assets"
    sys.exit(f"HATA: {klasor} içinde sahne.json ya da tekrar3d_sahne.json yok (önce sahne3d.py ya da tekrar3d.py).")


def kurgu_yap(S):
    """Kayıtlı sahneden çekim üretici: film ve canlı oda aynı kamera ayarlarını kullanır."""
    c, f = S["_canli"], S.get("foto")
    kare = {"kaynak": {"gen": f["gen"], "yuk": f["yuk"]} if f else {"gen": S["genislik"], "yuk": S["yukseklik"]}, "kamera": {"konum": f["konum"] if f else [0, 10, 0]}}
    kr = s3.Kurgu({**S, "_olay": c.get("olay")}, kare, c.get("plan") or {}, S["genislik"] / S["yukseklik"])
    kr.es = {k: str(v) for k, v in (c.get("es") or {}).items()}
    kr.odak = (kr.es.get("kaleci") if c.get("olay") else None) or kr.odak         # olaysız karede filmdeki gibi topa en yakın kişi
    return kr


def sabit_katman(S):
    """Hep duran yazılar. Skor golden sonra değişir; fotoğraf sahnesinde zaman oynayınca 'temsili' yazar."""
    if S.get("foto"):
        kunye = (S["_canli"].get("plan") or {}).get("kunye")
        return [{"tur": "temsili", "metin": "TEMSİLİ HAREKET", "gFark": 0.03}] + ([{"tur": "kunye", "metin": kunye}] if kunye else [])
    out, gol, skor = [], (S.get("gol") or {}).get("g", 1e9), [k for k in S["katman"] if k["tur"] == "skor"]
    for i, k in enumerate(skor):
        out.append({"tur": "skor", "html": k["html"], "gAralik": [-1e9, gol] if i == 0 else [gol, 1e9]})
    return out + [{"tur": k["tur"], "html": k["html"]} for k in S["katman"] if k["tur"] == "temsil"][-1:]      # kısası: neyin kaynaklı olduğu açılış kartında, filmde ilk saniyelerde yazar


def kaynak_notu(S):
    """Gol sahnesinde neyin maç verisinden geldiği (gol3d.py'nin etiketindeki cümle)."""
    m = next((re.search(r"<small>(.*?)</small>", k["html"]) for k in S["katman"] if k["tur"] == "temsil"), None)
    return f"TEMSİLİ CANLANDIRMA · {m.group(1)}" if m else ""


def cekim_tablosu(S, kr):
    """Her kamera komutunun ayarı: {"tepe": {...}, "goz": {"7": {...}, …}}. Süreler çekimin başına göredir."""
    def al(ad, kim=None):
        kr.C, kr.K, kr.I, kr.t = [], [], [], 0.0
        kr.F = {"foto": [], "cerceve": [], "flas": [], "karart": []}
        kr.ekle({"ad": ad, **({"kim": kim} if kim else {})})
        c = {k: v for k, v in kr.C[0].items() if k in ("kam", "sure", "gecis", "diyafram", "odak")}
        K = [{k: v for k, v in q.items() if k != "id"} | ({"kisa": True} if q["tur"] == "cip" else {}) for q in kr.K if q["tur"] not in ("temsili", "kunye", "baslik")]   # çekimin adını altyazı söylüyor
        return {**c, "isaret": kr.I, "katman": K}
    T = {ad: al(ad) for ad in ("top", "tepe", "yayin", "kale") + (("tara", "ser") if S.get("foto") else ()) + (("ofsayt",) if S.get("ofsayt") else ())}
    for ad in ("goz", "omuz", "yorunge"):
        T[ad] = {o["id"]: al(ad, o["id"]) for o in S["oyuncular"]}
    return T


def oda_kur(S, hafif=False):
    """(S', oda): tek uzun çekimli sahne + canli.js'in kullandığı tablo."""
    S, foto, c = copy.deepcopy(S), bool(S.get("foto")), S["_canli"]
    olay, kr = c.get("olay"), kurgu_yap(S)
    alt, ust = sk.saat_siniri(olay, S["g0"], S["g1"]) if foto else (c.get("g0", S["g0"]), S["g1"])
    tablo = cekim_tablosu(S, kr)
    oda = {"olay": olay, "es": {**kr.es, "odak": kr.odak}, "alt": alt, "ust": ust, "bas": 0.0 if foto else alt, "s0": round(kr.s0, 5), "cekim": tablo, "katman": sabit_katman(S),
           "hizlar": sk.HIZLAR, "oynar": sk.OYNAR}
    for k in oda["katman"]:
        k.update(t0=-1, t1=1e9)
    S["cekimler"] = [{"ad": "foto", "sure": 1e7, "g": 0, "kam": {"tur": "foto", "olcek": oda["s0"]}}] if foto else [{"ad": "yayin", "sure": 1e7, "g": alt, "kam": tablo["yayin"]["kam"]}]
    S.update(katman=[], altyazi=[], isaret=[], film={"foto": [{"t0": -1, "t1": 1e9}], "cerceve": [], "arka": {"t0": -1, "t1": 1e9, "cik": 1.1}} if foto else {"foto": [], "cerceve": []})
    for k in ("yagmurYol", "coskuYol", "ortamYol"):
        S.pop(k, None)
    S["stadyum"]["yagmurHazir"] = True
    if hafif:
        S["cozunurluk"], S["kalite"] = 0.67, "orta"
    return S, oda


CSS = """
  html, body { width: 100vw; height: 100vh; background: #05080A; }
  #root { position: absolute; left: 0; top: 0; transform-origin: 0 0; user-select: none; touch-action: none; cursor: grab; }
  #root:active { cursor: grabbing; }
  .gizli, .temiz #oda-mik, .temiz #oda-yardim { display: none !important; }
  body:has(#oda-basla:not(.gizli)) #oda-yardim { visibility: hidden; }
  #oda-altyazi { position: absolute; left: 0; width: 100%; bottom: 92px; text-align: center; font-weight: 800; font-size: 52px; line-height: 1.2; color: #FFFFFF; text-shadow: 0 2px 0 rgba(9,14,17,.7), 0 3px 18px rgba(0,0,0,.75); transition: opacity .25s; opacity: 0; pointer-events: none; }
  #oda-altyazi .not { display: block; margin-top: 6px; font-size: 27px; font-weight: 700; color: var(--vurgu); }
  #oda-altyazi .sari { color: var(--koyu); background: var(--vurgu); padding: 1px 12px 4px; border-radius: 8px; text-shadow: none; }
  #oda-mik { position: absolute; left: 50%; top: 36px; transform: translateX(-50%); display: flex; align-items: center; gap: 14px; font-family: "JetBrains Mono", monospace; font-weight: 700; font-size: 20px; letter-spacing: .08em; color: var(--acik); background: var(--cam); padding: 12px 20px 12px 16px; border-radius: 999px; pointer-events: none; }
  #oda-mik i { width: 14px; height: 14px; border-radius: 50%; background: #6B7780; transition: transform .08s; }
  #oda-mik.acik i { background: #FF4D4D; }
  #oda-mik.isik i { background: var(--vurgu); }
  #oda-yardim { position: absolute; right: 40px; top: 40px; width: 560px; box-sizing: border-box; background: var(--cam); border-left: 6px solid var(--vurgu); border-radius: 10px; padding: 24px 28px; color: var(--acik); pointer-events: none; }
  #oda-yardim b { display: block; font-weight: 900; font-size: 30px; margin-bottom: 12px; }
  #oda-yardim p { margin: 9px 0 0; font-weight: 600; font-size: 23px; line-height: 1.35; }
  #oda-yardim small { display: block; margin-top: 16px; font-family: "JetBrains Mono", monospace; font-weight: 700; font-size: 16px; line-height: 1.6; color: rgba(245,247,248,.72); }
  #oda-yaz { position: absolute; left: 50%; bottom: 150px; transform: translateX(-50%); }
  #oda-yaz input { width: 900px; box-sizing: border-box; font: 700 38px "Inter", sans-serif; color: var(--acik); background: rgba(9,14,17,.92); border: 3px solid var(--vurgu); border-radius: 14px; padding: 20px 28px; outline: none; }
  #oda-basla { position: absolute; inset: 0; display: flex; flex-direction: column; align-items: center; justify-content: center; gap: 30px; background: rgba(5,8,10,.62); cursor: default; }
  #oda-basla h1 { margin: 0; font-weight: 900; font-size: 108px; letter-spacing: -.03em; color: #FFFFFF; text-shadow: 0 6px 34px rgba(0,0,0,.6); }
  #oda-basla p { margin: 0; text-align: center; font-weight: 600; font-size: 32px; color: rgba(245,247,248,.86); }
  #oda-basla p small { display: block; margin-top: 16px; font-size: 24px; color: rgba(245,247,248,.72); }
  #oda-basla div { display: flex; gap: 22px; margin-top: 14px; opacity: .35; pointer-events: none; transition: opacity .3s; }
  #oda-basla.hazir div { opacity: 1; pointer-events: auto; }
  #oda-basla button { font: 800 34px "Inter", sans-serif; color: var(--koyu); background: var(--vurgu); border: 0; border-radius: 14px; padding: 22px 38px 24px; cursor: pointer; }
  #oda-basla button + button { color: var(--acik); background: rgba(255,255,255,.14); }
"""

HTML = """  <div id="oda-altyazi"></div>
  <div id="oda-mik" class="gizli"><i></i><span>DİNLİYORUM</span></div>
  <div id="oda-yardim"><b>Ne söyleyebilirsin?</b>__SOZ__<small>BOŞLUK oynat / dur · 2 çevresinde dön · 3 kaleci gözü · 4 top · 5 tepe · 0 ofsayt<br>Y yağmur · T tribün · ENTER komut yaz · G yazıları gizle · H bu kutu<br>FARE sürükle: gez, teker: yaklaş · F tam ekran</small></div>
  <form id="oda-yaz" class="gizli"><input type="text" placeholder="Komut yaz: kalecinin gözünden göster" autocomplete="off" /></form>
  <div id="oda-basla"><h1>KONUŞ, KAMERA UÇSUN</h1><p>__ACIKLAMA__</p><div><button id="oda-sesli" type="button">Mikrofonla başla</button><button id="oda-sessiz" type="button">Yazarak başla</button></div></div>
"""

BETIK = """  import { canliKur } from "./assets/canli.js";
  const veri = JSON.parse(document.getElementById("film3d-veri").textContent), oda = JSON.parse(document.getElementById("oda-veri").textContent);
  Promise.all([document.fonts ? document.fonts.ready : null, canliKur({ veri, varlik: "./assets/varlik/", oda })]).then(([, c]) => { window.__canli = c; window.__film = c.film; window.__film3dHazir(); }, (h) => { console.error(h); window.__film3dHata(h); });"""


def ornek_sozler(S, kr):
    """Yardım kutusundaki örnekler sahnedeki gerçek adlarla yazılır."""
    adlar = [s3.kisi_adi(o) for o in S["oyuncular"] if o["takim"] != "h" and o["id"] != kr.es.get("kaleci") and (o.get("ad") or o.get("no"))]
    vuran = kr.kisi.get(kr.es.get("vuran"))
    ad = (s3.kisi_adi(vuran) if vuran else None) or (adlar[0] if adlar else None)
    L = (["“Üç boyuta çevir”", "“Fotoğrafı sahaya ser”"] if S.get("foto") else ["“Golü oynat”, “yavaş çekim”"])
    L += ["“Kalecinin gözünden göster”"] if kr.es.get("kaleci") else []
    L += [f"“{s3.tamlayan(ad)} etrafında dön”"] if ad else ["“Etrafında dön”"]
    L += ["“Topun arkasından bak”, “dur”, “geri sar”", "“Kaleciyle top arasını ölç”" if kr.es.get("kaleci") else "“Topun kaleye uzaklığını ölç”", "“Yağmur yağsın”, “tribünler coşsun”"]
    L += ["“Ofsayt çizgisini çek”"] if S.get("ofsayt") else []
    return "".join(f"<p>{s3.html.escape(x)}</p>" for x in L)


def canli_sayfa(S, hafif=False):
    kr = kurgu_yap(S)
    C, oda = oda_kur(S, hafif)
    ek = HTML.replace("__SOZ__", ornek_sozler(S, kr)).replace("__ACIKLAMA__", "Fotoğraf üç boyutlu bir sahneye dönüştü. Söyle, göstersin." if S.get("foto") else "Bu golün içindesin. Söyle, göstersin." + (f"<small>{kaynak_notu(S)}</small>" if kaynak_notu(S) else ""))
    ek += f'  <script type="application/json" id="oda-veri">{s3.script_json(oda)}</script>\n'
    return s3.sayfa(C, "foto.jpg" if S.get("foto") else None, s3.yazi_tipi_klasoru() is not None, (S.get("_baslik") or "3D sahne") + " · canlı oda", "canli", (S.get("_css") or "") + CSS, ek, BETIK), oda


# ------------------------------------------------------------------ konuşma
def model_klasoru(secim):
    """ses_coz.py'nin kullandığı model klasörü (kaynak ve taşınabilir paket ayrı yollar kullanır)."""
    import ses_coz
    if hasattr(ses_coz, "model_klasoru"):
        return ses_coz.model_klasoru(ses_coz.machine_paths(), secim)
    import ayarlar
    return ayarlar.whisper_model_klasoru(ayarlar.yukle(None), secim=secim, zorunlu=True)


OFSAYT_YOK = "Oyuncuların yeri burada temsili: ofsayt çizgisi yalnız fotoğraftan kurulan sahnede çizilir"


def komut_coz(metin, S, es, sure=0.0):
    """Cümle → tarayıcının uygulayacağı komutlar + işaretli kelimeler."""
    W = [{"w": w, "s": round(i * 0.3, 2), "e": round(i * 0.3 + 0.25, 2)} for i, w in enumerate(metin.split())]
    if not W:
        return {"metin": "", "kelime": [], "komut": []}
    K, W = sk.komut_bul({"segments": [{"words": W}]}, S["oyuncular"], es)
    metin = " ".join(w["w"] for w in W)
    if not K and len(W) <= 7:                                               # "Oynaç", "Yukardan göstür": bir kez de yakın sözcüklerle dene
        yeni = sk.yakin_yaz(metin, S["oyuncular"])
        if yeni != metin and sk.komut_bul({"segments": [{"words": [{**w, "w": y} for w, y in zip(W, yeni.split())]}]}, S["oyuncular"], es)[0]:
            return komut_coz(yeni, S, es)
    sari = {i for k in K for i in range(k["kelime"][0], k["kelime"][1] + 1)}
    return {"metin": metin, "kelime": [[w["w"], i in sari] for i, w in enumerate(W)], **({} if K else {"not": eksik_kisi(W, S)}),
            **({"not": OFSAYT_YOK} if any(k["ad"] == "ofsayt" for k in K) and not S.get("ofsayt") else {}),
            "komut": [{"ad": k["ad"], "tur": k["tur"], "kim": k["kim"], **({"cizim": sk.cizim_yap(k, S["oyuncular"])} if k["tur"] == "cizim" else {})} for k in K]}


def eksik_kisi(W, S):
    """'9 numaranın gözünden' dendi ama 9 numara sahnede yok: ekrana yazılacak not."""
    s = [sk.sade(w["w"]) for w in W]
    for i, k in enumerate(s):
        n = sk.sayi_oku(s[:i]) if k.startswith("numara") else None
        if n is not None and not any(str(o.get("no")) == str(n) for o in S["oyuncular"]):
            return f"{n} numara sahnede yok"
    return None


def tekrar_kirp(metin):
    """Kısa pencerede tanıma bazen cümleyi yineler: 'Geri sar. Geri sar.' → 'Geri sar.'"""
    W = metin.split()
    s = [sk.sade(w) for w in W]
    n = next((n for n in range(1, len(W) // 2 + 1) if s[:n] == s[n:2 * n]), None)
    return " ".join(W[:n]) if n else metin


class Kulak:
    """Mikrofon akışı → cümleler. Sesin yüksekliğine bakar, susunca cümleyi kapatıp yazıya çevirir."""

    KARE, SUS, EN_UZUN, ON = 0.02, 0.32, 7.0, 0.26                         # sn: ölçüm karesi, cümleyi kapatan sessizlik, en uzun cümle, baştan pay

    def __init__(self, S, es, klasor, secim=None, cekirdek=None):          # secim yoksa small (hızlı); bilgisayarda o yoksa turbo
        self.S, self.es, self.klasor, self.secim, self.cekirdek = S, es, klasor, secim, cekirdek or min(4, max(2, (os.cpu_count() or 4) // 2))      # sahneye de çekirdek kalsın
        self.olay, self.kilit, self.is_ = [], threading.Lock(), queue.Queue()
        self.model, self.hazir, self.cozuyor, self.hata = None, False, False, None
        self.sr, self.kayit, self.n, self.wav = None, None, 0, None
        self.artik, self.biri, self.seviye, self.taban = np.zeros(0, np.float32), [], 0.0, 0.004
        self.konusuyor, self.sessiz, self.sesli = False, 0.0, 0.0
        adlar = sorted({o["ad"] for o in S["oyuncular"] if o.get("ad")})
        self.ipucu = IPUCU + (" Oyuncular: " + ", ".join(adlar) + "." if adlar else "")

    def basla(self):
        threading.Thread(target=self._calis, daemon=True).start()

    def _calis(self):
        t0 = time.monotonic()
        try:
            from faster_whisper import WhisperModel
            self.model = WhisperModel(str(self._model_bul()), device="cpu", compute_type="int8", local_files_only=True, cpu_threads=self.cekirdek)
            asil, self.pay = self.model.encode, 600 if self.secim == "small" else 300
            self.model.encode = lambda f: asil(f[:, :self.cerceve])         # model hep 30 saniye okur; komut 2 saniye: gerisini okutmamak cevabı 4 kat hızlandırır
            self._coz(np.zeros(16000, np.float32))                          # ilk çalıştırma yavaştır, kullanıcı beklemesin
            self.hazir = True
            print(f"Ses modeli hazır ({time.monotonic() - t0:.0f} sn)", flush=True)
        except (Exception, SystemExit) as h:                                # model yoksa oda yazıyla çalışır
            self.hata = str(h)
            print("UYARI: konuşma tanıma açılamadı, komutlar yazılabilir (Enter):", self.hata, file=sys.stderr)
            return
        while True:
            bas, x = self.is_.get()
            self.cozuyor, t0 = True, time.monotonic()
            try:
                metin = self._coz(x)
                if metin:
                    o = {**komut_coz(metin, self.S, self.es), "s": round(bas, 2)}
                    with self.kilit:
                        self.olay.append({"id": len(self.olay) + 1, **o})
                    print(f"{bas:7.1f} sn  «{metin}»  → " + (", ".join(k["ad"] + (f":{k['kim']}" if k["kim"] else "") for k in o["komut"]) or "komut yok") + f"  ({time.monotonic() - t0:.1f} sn)", flush=True)
                    self._defter()
            except Exception as h:
                print("UYARI: cümle çözülemedi:", h, file=sys.stderr)
            self.cozuyor = not self.is_.empty()

    def _model_bul(self):
        if self.secim:                                                      # elle seçilen model yoksa başkasına geçilmez
            return model_klasoru(self.secim)
        try:
            yol, self.secim = model_klasoru("small"), "small"
        except SystemExit as h:
            try:
                yol, self.secim = model_klasoru("turbo"), "turbo"
            except SystemExit:
                raise h from None
            print("Not: small modeli yok, oda turbo ile dinliyor; cevaplar daha geç gelir.", flush=True)
        return yol

    def _coz(self, x):
        tepe = float(np.abs(x).max()) if len(x) else 0
        if tepe > 1e-4:
            x = x * min(12.0, 0.8 / tepe)
        sn = len(x) / 16000
        self.cerceve = min(3000, (int(sn * 100) + self.pay) // 2 * 2)       # 10 ms'lik çerçeve: cümle + pay
        L, _ = self.model.transcribe(x, language="tr", beam_size=1, initial_prompt=self.ipucu, condition_on_previous_text=False, without_timestamps=True, temperature=0.0, max_new_tokens=int(10 + 8 * sn))
        return tekrar_kirp(" ".join(s.text.strip() for s in L if s.no_speech_prob < 0.7 and s.avg_logprob > -1.2).strip())

    def al(self, pcm, sr):
        """Yeni ses parçası (int16, tek kanal)."""
        if self.kayit is None or self.sr != sr:
            self._yeni_kayit(sr)
        self.wav.writeframes(pcm.tobytes())
        x = np.concatenate([self.artik, pcm.astype(np.float32) / 32768])
        m = int(sr * self.KARE)
        for i in range(0, len(x) - m + 1, m):
            self._kare(x[i:i + m])
        self.artik = x[len(x) - len(x) % m:] if len(x) >= m else x

    def _kare(self, x):
        r = float(np.sqrt(np.mean(x * x)))
        self.n += len(x)
        self.seviye = max(r, self.seviye * 0.82)
        esik = max(0.0055, self.taban * 3.2)
        if not self.konusuyor:
            self.taban += (r - self.taban) * (0.25 if r < self.taban else 0.02 if r < esik else 0.002)      # ortam gürültüsü: yavaş çıkar, hızlı iner
        self.biri.append(x)
        if r > (esik if not self.konusuyor else esik * 0.6):
            self.sesli += self.KARE
            self.sessiz = 0.0
            self.konusuyor = self.konusuyor or self.sesli >= 0.06
        else:
            self.sessiz += self.KARE
            if not self.konusuyor:
                self.sesli = 0.0
                del self.biri[:-int(self.ON / self.KARE)]
        boy = len(self.biri) * self.KARE
        if self.konusuyor and (self.sessiz >= self.SUS or boy >= self.EN_UZUN):
            kes = len(self.biri)
            if boy >= self.EN_UZUN:                                        # soluksuz konuşma: son iki saniyenin en sessiz yerinden böl
                g = [float(np.mean(k * k)) for k in self.biri]
                bas = max(0, kes - int(2 / self.KARE))
                kes = bas + int(np.argmin(np.convolve(g[bas:], np.ones(5) / 5, "same"))) + 1
            parca, self.biri = np.concatenate(self.biri[:kes]), self.biri[kes:]
            if self.sesli >= 0.16 and not self.hata:                      # model yüklenirken söylenen de sıraya girer, yüklenince işlenir
                t = np.arange(int(len(parca) * 16000 / self.sr)) * self.sr / 16000
                w = max(1, round(self.sr / 16000))                         # 16 kHz'e inmeden önce kısa ortalama: tiz yansımasın
                self.is_.put(((self.n - len(parca) - sum(map(len, self.biri))) / self.sr, np.interp(t, np.arange(len(parca)), np.convolve(parca, np.ones(w) / w, "same")).astype(np.float32)))
            self.konusuyor, self.sessiz, self.sesli = boy >= self.EN_UZUN, 0.0, 0.0

    def _yeni_kayit(self, sr):
        self.kapat()
        self.klasor.mkdir(parents=True, exist_ok=True)
        self.sr, self.n, self.kayit = sr, 0, self.klasor / f"oturum_{time.strftime('%Y%m%d_%H%M%S')}.wav"
        self.wav = wave.open(str(self.kayit), "wb")
        self.wav.setnchannels(1)
        self.wav.setsampwidth(2)
        self.wav.setframerate(sr)

    def _defter(self):
        if self.kayit:
            self.kayit.with_suffix(".komutlar.json").write_text(json.dumps(self.olay, ensure_ascii=False, indent=1), encoding="utf-8", newline="\n")

    def kapat(self):
        if self.wav:
            self.wav.close()
            self.wav = None

    def yanit(self, son):
        with self.kilit:
            yeni = [o for o in self.olay if o["id"] > son]
        return {"hazir": self.hazir or bool(self.hata), "cozuyor": self.cozuyor or not self.is_.empty(), "konusuyor": self.konusuyor, "seviye": round(self.seviye, 4), "olay": yeni, "hata": "SES MODELİ AÇILAMADI" if self.hata else None}


# ------------------------------------------------------------------ sunucu
def sunucu_yap(S, assets, kulak, port, hafif):
    sayfa, oda = canli_sayfa(S, hafif)
    es = {k: v for k, v in oda["es"].items() if k != "odak"}
    kok = assets.resolve()

    class Istek(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def log_message(self, *a):
            pass

        def yolla(self, veri, tur="application/json; charset=utf-8", kod=200):
            veri = veri if isinstance(veri, bytes) else (veri if isinstance(veri, str) else json.dumps(veri, ensure_ascii=False)).encode("utf-8")
            self.send_response(kod)
            self.send_header("Content-Type", tur)
            self.send_header("Content-Length", str(len(veri)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(veri)

        def bizden(self):
            """Yalnız bu bilgisayardaki bu sayfa konuşabilir."""
            evler = {f"127.0.0.1:{self.server.server_port}", f"localhost:{self.server.server_port}"}
            koken = self.headers.get("Origin")
            return self.headers.get("Host") in evler and (koken is None or urlsplit(koken).netloc in evler)

        def do_GET(self):
            yol = unquote(urlsplit(self.path).path)
            if not self.bizden():
                return self.yolla("yasak", "text/plain; charset=utf-8", 403)
            if yol in ("/", "/index.html"):
                return self.yolla(sayfa, "text/html; charset=utf-8")
            if yol.startswith("/assets/"):
                d = s3.MOTOR / "canli.js" if yol == "/assets/canli.js" else (kok / yol[8:]).resolve()
                if (d == s3.MOTOR / "canli.js" or kok in d.parents) and d.is_file():
                    tur = {".js": "text/javascript", ".webp": "image/webp", ".ttf": "font/ttf", ".bin": "application/octet-stream"}.get(d.suffix) or mimetypes.guess_type(d.name)[0] or "application/octet-stream"
                    return self.yolla(d.read_bytes(), tur + ("; charset=utf-8" if d.suffix == ".js" else ""))
            self.yolla("yok", "text/plain; charset=utf-8", 404)

        def do_POST(self):
            n = int(self.headers.get("Content-Length") or 0)
            govde = self.rfile.read(n) if 0 < n < 4_000_000 else b""
            u = urlsplit(self.path)
            q = {k: v[0] for k, v in parse_qs(u.query).items()}
            if not self.bizden():
                return self.yolla("yasak", "text/plain; charset=utf-8", 403)
            if u.path == "/yazi":
                return self.yolla(komut_coz(str(json.loads(govde or b"{}").get("metin", ""))[:300], S, es))
            if u.path == "/ses" and kulak:
                kulak.al(np.frombuffer(govde[:len(govde) // 2 * 2], "<i2"), min(192000, max(8000, int(float(q.get("sr", 48000))))))
                return self.yolla(kulak.yanit(int(q.get("son", 0))))
            self.yolla({"hazir": True, "cozuyor": False, "konusuyor": False, "seviye": 0, "olay": [], "hata": "ODA MİKROFONSUZ AÇILDI"} if u.path == "/ses" else "yok", kod=200 if u.path == "/ses" else 404)

    class Sunucu(ThreadingHTTPServer):
        daemon_threads = True

        def handle_error(self, istek, adres):                               # sekme kapanınca yarım kalan bağlantılar: hata değil
            if not isinstance(sys.exc_info()[1], (ConnectionError, TimeoutError)):
                super().handle_error(istek, adres)

    return Sunucu(("127.0.0.1", port), Istek)


# ------------------------------------------------------------------ oturumdan film
def film_yap(klasor, S, assets, girdi, args):
    """Konuşma → aynı sahne, film kalitesinde. Dönüş: proje klasörü."""
    import subprocess
    betik = Path(__file__).resolve().parent
    if girdi is None:
        L = sorted((klasor / "canli").glob("oturum_*.wav"))
        if not L:
            sys.exit(f"HATA: {klasor / 'canli'} içinde oturum kaydı yok; --film'e ses dosyası verin.")
        girdi = L[-1]
    girdi, ses = Path(girdi).resolve(), None
    if girdi.suffix.lower() != ".json":
        ses, tr = girdi, girdi.with_suffix(".json")
        adlar = ", ".join(sorted({o["ad"] for o in S["oyuncular"] if o.get("ad")}))
        subprocess.run([sys.executable, str(betik / "ses_coz.py"), str(ses), "-o", str(tr)] + (["--isimler", adlar] if adlar else []) + (["--model", args.model] if args.model else []), check=True)
        girdi = tr
    tr = json.loads(girdi.read_text(encoding="utf-8"))
    F, kr = copy.deepcopy(S), None
    F["_kapak"] = None
    kr = kurgu_yap(F)
    komut, W = sk.komut_bul(tr, F["oyuncular"], kr.es)
    if not komut:
        sys.exit(s3.KOMUT_YOK)
    if not F.get("foto"):
        F["g0"] = F["_canli"].get("g0", F["g0"])
    L = s3.sozle_yonet(F, komut, W, float(tr.get("duration") or W[-1]["e"]), F["_canli"].get("olay"))
    kr = kurgu_yap(F)                                                       # altyazı artık S'de: çekim adları yazılmaz
    sabit = sabit_katman(F)
    s3.film_bagla(F, kr, L)
    if not F.get("foto"):
        F["katman"] = [k for k in F["katman"] if k["tur"] != "temsili"]
        for i, k in enumerate(q for q in sabit if q["tur"] != "temsil"):
            F["katman"].append({"id": f"s{i + 1}", "t0": 0.2, "t1": 1e6, "metin": "", **k})
        F["katman"] += [{**k, "id": f"e{i + 1}"} for i, k in enumerate(q for q in S["katman"] if q["tur"] == "temsil")]
        if F["genislik"] > F["yukseklik"]:                                  # altyazı soldaki etiketin üstünde kalsın
            F["_css"] = (F.get("_css") or "") + "  .altyazi { bottom: 150px; }\n"
        F["film"] = {}
    out = klasor / "canli" / "film"
    out.mkdir(parents=True, exist_ok=True)
    F["kontrol_anlari"] = s3.kontrol_anlari(F)
    s3.proje_yaz(F, assets if F.get("foto") else None, out, F.get("_baslik") or "3D sahne", F.get("_kimlik") or "film3d", F.get("_css") or "")
    for k in F["_komut"]:
        print(f"  {k['t']:6.2f} sn  {k['ad']:10s} {k['kim'] or '':4s} «{k['metin']}»")
    subprocess.run([sys.executable, str(betik / "saha_sesi.py"), str(out / "sahne.json"), "-o", str(out / "ses.wav")] + (["--konusma", str(ses)] if ses else []), check=True)
    print(f"Film projesi kuruldu ({F['sure']:g} sn), video henüz çıkarılmadı: {out}")
    print(f"Kareleri gör: python {betik / 'render_al.py'} {out} --snapshots " + ",".join(f"{x:g}" for x in F["kontrol_anlari"]))
    print(f"Videoyu çıkar: python {betik / 'render_al.py'} {out} --render --audio {out / 'ses.wav'} --no-norm")
    return out


def main():
    ap = argparse.ArgumentParser(description="3D sahneyi konuşarak yönet")
    ap.add_argument("klasor", help="sahne3d.py ya da tekrar3d.py çıktısı")
    ap.add_argument("--port", type=int, default=8123)
    ap.add_argument("--tarayici", choices=["ac", "yok"], default="ac", help="yok: sayfayı kendin aç")
    ap.add_argument("--mikrofon", choices=["var", "yok"], default="var", help="yok: konuşma tanıma yüklenmez, komut yazılır")
    ap.add_argument("--model", help="turbo | small | model klasörü (canlıda varsayılan small: hızlı; yoksa turbo)")
    ap.add_argument("--hafif", action="store_true", help="zayıf ekran kartı: daha düşük çözünürlük")
    ap.add_argument("--film", nargs="?", const="", help="oturumun (ya da verilen sesin) konuşmasından film projesi kur")
    args = ap.parse_args()
    klasor = Path(args.klasor).resolve()
    S, assets = sahne_oku(klasor)
    if args.film is not None:
        film_yap(klasor, S, assets, args.film or None, args)
        return
    kr = kurgu_yap(S)
    kulak = Kulak(S, kr.es, klasor / "canli", args.model) if args.mikrofon == "var" else None
    try:
        s = sunucu_yap(S, assets, kulak, args.port, args.hafif)
    except OSError as h:
        sys.exit(f"HATA: {args.port} numaralı kapı açılamadı ({h}). --port ile başka bir sayı verin.")
    if kulak:
        kulak.basla()
    adres = f"http://127.0.0.1:{s.server_port}/"
    print(f"Canlı oda: {adres}\nKapatmak için Ctrl+C.", flush=True)
    if args.tarayici == "ac":
        webbrowser.open(adres)
    try:
        s.serve_forever(poll_interval=0.2)
    except KeyboardInterrupt:
        pass
    finally:
        s.server_close()
        if kulak:
            kulak.kapat()
            if kulak.kayit and kulak.n > kulak.sr:
                print(f"\nOturum sesi: {kulak.kayit} ({math.floor(kulak.n / kulak.sr)} sn)\nAynı konuşmadan film: python {Path(__file__).resolve()} {klasor} --film")


if __name__ == "__main__":
    main()
