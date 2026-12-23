#!/usr/bin/env python3
"""mac_verisi.json -> kirilma_adaylari.json: macin kirilma ani adaylari (v1.6).

Kullanim:
  python kirilma_ani.py <mac_verisi.json> -o <kirilma_adaylari.json>
  python kirilma_ani.py <mac_verisi.json> -o <kirilma_adaylari.json> --en-cok 3 --pencere 10

Ilkeler:
  - Nedenler yalniz mac dosyasindaki dort alandan cikar: events, momentum, xgflow, shots.
    Her neden hangi alandan geldigini yazar. Dosyada olmayan bir sey (taktik, sakatlik,
    hakem kararinin icerigi) neden olarak yazilmaz.
  - Pencere ortalamalari ve farklar hesaplanmis sayilardir. Yalniz siralama icindir,
    ekrana konmaz ("ekrana_uygun": false). Ekrana yalniz kaynakta birebir duran degerler
    gider: dakika, oyuncu, skor, sutun xG'si, birikimli xG akisindaki degerler.
  - Cikti son karar degildir: 2-3 aday ve nedenleri. Hangisinin anlatilacagina kullanici karar verir.
"""

import argparse
import json
import math
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")

SCRIPT_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(SCRIPT_DIR))
from mac_senaryo_uret import fmt_tr  # noqa: E402
from mac_verisi_dogrula import golun_sutu, kendi_kalesine  # noqa: E402

GOL_KUME_DK = 3        # aradaki fark en cok bu kadar olan art arda goller tek aday
DEGISIKLIK_KUME_DK = 5  # oyuncu degisiklikleri icin ayni kural
MOMENTUM_ESIK = 5       # ortalama bu degerin icindeyse "dengede" sayilir
MOMENTUM_OLCEK = 50     # siralama puaninda momentum farki bu sayiya bolunur
SAYI_ADI = {2: "İki", 3: "Üç", 4: "Dört", 5: "Beş"}
# Turkce ek: sayinin okunusundaki son unluye gore ("0-1'den", "2-1'e")
AYRILMA_EKI = {0: "dan", 1: "den", 2: "den", 3: "ten", 4: "ten", 5: "ten", 6: "dan", 7: "den", 8: "den", 9: "dan"}
YONELME_EKI = {0: "a", 1: "e", 2: "ye", 3: "e", 4: "e", 5: "e", 6: "ya", 7: "ye", 8: "e", 9: "a"}


def is_num(x):
    return isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x)


def an(ev):
    """Olayin dakika eksenindeki yeri. Uzatma dakikasi bir sonraki tam dakikadan once kalir (45+2 -> 45,02)."""
    return float(ev.get("minute") or 0) + min(ev.get("added") or 0, 99) / 100


def dk_yaz(ev):
    m, a = ev.get("minute"), ev.get("added")
    return f"{m}+{a}'" if a else f"{m}'"


def skor_yaz(sk):
    return f"{sk[0]}-{sk[1]}"


def ayrilma(sk):
    return f"{skor_yaz(sk)}'{AYRILMA_EKI[sk[1] % 10]}"


def yonelme(sk):
    return f"{skor_yaz(sk)}'{YONELME_EKI[sk[1] % 10]}"


def ort(vals):
    return sum(vals) / len(vals) if vals else None


class Mac:
    def __init__(self, data):
        self.data = data
        teams = data.get("teams") or {}
        self.ad = {s: (teams.get(s) or {}).get("name") or ("Ev sahibi" if s == "home" else "Deplasman")
                   for s in ("home", "away")}
        self.kaynak = ((data.get("source") or {}).get("citation") or "").strip()
        self.events = [e for e in (data.get("events") or []) if isinstance(e, dict)]
        self.shots = [s for s in (data.get("shots") or []) if isinstance(s, dict)]
        self.mom = sorted((float(x["m"]), float(x["v"])) for x in (data.get("momentum") or [])
                          if isinstance(x, dict) and is_num(x.get("m")) and is_num(x.get("v")))
        xf = data.get("xgflow") or {}
        self.xg = {}
        for s in ("home", "away"):
            pairs = [p for p in (xf.get(s) or []) if isinstance(p, list) and len(p) == 2
                     and is_num(p[0]) and is_num(p[1])]
            self.xg[s] = sorted(pairs, key=lambda p: (p[0], p[1]))
        self.xg_toplam = {s: xf.get(f"total_{s}") for s in ("home", "away")
                          if is_num(xf.get(f"total_{s}"))}
        self.uyarilar = []
        if not self.mom:
            self.uyarilar.append("momentum yok: momentum ölçüsü ve nedeni atlandı.")
        if not (self.xg["home"] and self.xg["away"]):
            self.uyarilar.append("xgflow eksik: xG ölçüsü ve nedeni atlandı.")
        self.akis = self._skor_akisi()
        self.kazanan = self._kazanan()
        self.kalici = self._kalici_gol()

    # --- skor ---
    def _skor_akisi(self):
        goller = [(i, e) for i, e in enumerate(self.events)
                  if e.get("type") == "goal" and e.get("team") in ("home", "away")]
        goller.sort(key=lambda ie: (an(ie[1]), ie[0]))
        h = a = 0
        akis = []
        for _, e in goller:
            once = (h, a)
            if e["team"] == "home":
                h += 1
            else:
                a += 1
            akis.append({"olay": e, "once": once, "sonra": (h, a)})
        return akis

    def _kazanan(self):
        sc = (self.data.get("match") or {}).get("score") or {}
        son = self.akis[-1]["sonra"] if self.akis else (0, 0)
        if is_num(sc.get("home")) and is_num(sc.get("away")):
            if (sc["home"], sc["away"]) != son:
                self.uyarilar.append(f"Olaylardaki goller {skor_yaz(son)} ediyor, maç skoru "
                                     f"{sc['home']}-{sc['away']}; skor nedenleri olay listesine göre yazıldı.")
            fh, fa = sc["home"], sc["away"]
        else:
            fh, fa = son
        if fh == fa:
            return None
        return "home" if fh > fa else "away"

    def durum(self, sk):
        """Kazananin gozunden skor durumu: 1 onde, 0 berabere, -1 geride. Beraberlikte ev sahibinin gozunden."""
        fark = sk[0] - sk[1]
        if self.kazanan == "away":
            fark = -fark
        return (fark > 0) - (fark < 0)

    def _kalici_gol(self):
        if not self.kazanan:
            return None
        sec = None
        for g in self.akis:
            if g["olay"]["team"] == self.kazanan and self.durum(g["once"]) <= 0 < self.durum(g["sonra"]):
                sec = g
        return sec

    def skor_an(self, t):
        """t dakikasindan hemen onceki skor."""
        sk = (0, 0)
        for g in self.akis:
            if an(g["olay"]) < t:
                sk = g["sonra"]
        return sk

    # --- momentum ---
    def mom_once(self, t, p):
        return ort([v for m, v in self.mom if t - p <= m < t])

    def mom_sonra(self, t, p):
        return ort([v for m, v in self.mom if t < m <= t + p])

    def yon(self, o):
        if o is None:
            return None
        if o > MOMENTUM_ESIK:
            return "home"
        if o < -MOMENTUM_ESIK:
            return "away"
        return "denge"

    # --- xG ---
    def xg_kadar(self, s, t, dahil=True):
        """t dakikasina kadarki birikimli xG ve kaynaktaki cift: (deger, cift_dakikasi)."""
        val, dk = 0.0, 0
        for m, x in self.xg[s]:
            if m < t or (dahil and m == t):
                val, dk = x, m
        return val, dk

    def xg_kazanc(self, s, bas, bit, bas_dahil, bit_dahil):
        return self.xg_kadar(s, bit, bit_dahil)[0] - self.xg_kadar(s, bas, bas_dahil)[0]

    # --- sut ---
    def golun_sutu(self, ev):
        return golun_sutu(self.data, ev)


def gol_adi(mac, e, asist=False):
    """"M. Salah golü" ya da "kendi kalesine gol (M. Škriniar)"; ikincisinde oyuncu golü yiyen takımdandır."""
    if kendi_kalesine(e):
        return "kendi kalesine gol" + (f" ({e['player']})" if e.get("player") else "")
    return f"{e.get('player') or mac.ad[e['team']]} golü" + (f", asist {e['assist']}" if asist and e.get("assist") else "")


def kumele(olaylar, esik):
    kumeler = []
    for e in sorted(olaylar, key=an):
        if kumeler and an(e) - an(kumeler[-1][-1]) <= esik:
            kumeler[-1].append(e)
        else:
            kumeler.append([e])
    return kumeler


def aday_kur(mac, tur, olaylar, p, t0=None, t1=None):
    t0 = an(olaylar[0]) if olaylar else t0
    t1 = an(olaylar[-1]) if olaylar else t1
    if olaylar:
        dakika = dk_yaz(olaylar[0]) if len(olaylar) == 1 or t0 == t1 else f"{dk_yaz(olaylar[0])}–{dk_yaz(olaylar[-1])}"
    else:
        dakika = f"{int(t0)}'"
    kid = f"{tur}_{int(t0)}" + (f"_{int(t1)}" if int(t1) != int(t0) else "")
    return {"id": kid, "tur": tur, "dakika": dakika, "bas": t0, "bit": t1,
            "olaylar": olaylar, "nedenler": [], "_p": p}


def neden(metin, alan, ekrana_uygun, **ek):
    n = {"metin": metin, "alan": alan, "ekrana_uygun": ekrana_uygun}
    n.update(ek)
    return n


def olcum_ve_puan(mac, a):
    p = a["_p"]
    t0, t1 = a["bas"], a["bit"]
    skor_puan = 0.0
    golcu_olaylar = [g for g in mac.akis if g["olay"] in a["olaylar"]]

    # 1) olaylar (events)
    for g in golcu_olaylar:
        e = g["olay"]
        a["nedenler"].append(neden(
            f"{dk_yaz(e)} {gol_adi(mac, e, asist=True)}: skor {ayrilma(g['once'])} {yonelme(g['sonra'])}.",
            "events", True))
        once_d, sonra_d = mac.durum(g["once"]), mac.durum(g["sonra"])
        if once_d != sonra_d:
            skor_puan += 1
        if mac.kalici is g:
            skor_puan += 1
            a["nedenler"].append(neden(
                f"{mac.ad[mac.kazanan]} bu golle öne geçti ve maçı önde bitirdi: maçı kazandıran gol.",
                "events + match.score", True))
        elif once_d != sonra_d and mac.kazanan:
            kaz, rak = mac.ad[mac.kazanan], mac.ad["away" if mac.kazanan == "home" else "home"]
            if sonra_d == 0:
                metin = f"{kaz} bu golle beraberliği yakaladı." if g["olay"]["team"] == mac.kazanan \
                    else f"{rak} bu golle beraberliği yakaladı."
            elif sonra_d < 0:
                metin = f"{rak} bu golle öne geçti."
            else:
                metin = f"{kaz} bu golle öne geçti."
            a["nedenler"].append(neden(metin, "events", True))
        sut = mac.golun_sutu(e)
        if sut and kendi_kalesine(e):
            g["sut"] = sut  # kaynak kendi kalesine golün xG'sini takıma saymaz; neden olarak yazılmaz
        elif sut and is_num(sut.get("xg")):
            a["nedenler"].append(neden(f"{dk_yaz(e)} golünün şutu: xG {fmt_tr(sut['xg'], 2)}.", "shots", True))
            g["sut"] = sut
    if len(golcu_olaylar) > 1 and any(an(g["olay"]) <= 45.5 for g in golcu_olaylar) \
            and any(an(g["olay"]) >= 46 for g in golcu_olaylar):
        a["nedenler"].append(neden("Goller devre arasının iki yanında.", "events", True))

    for e in a["olaylar"]:
        tip, takim = e.get("type"), mac.ad.get(e.get("team"), "")
        if tip == "substitution":
            a["nedenler"].append(neden(
                f"{dk_yaz(e)} {takim} değişikliği: {e.get('out') or '?'} çıktı, {e.get('player') or '?'} girdi.",
                "events", True))
        elif tip == "card":
            a["nedenler"].append(neden(f"{dk_yaz(e)} {e.get('player') or takim} kırmızı kart gördü ({takim}).",
                                       "events", True))
        elif tip == "var":
            a["nedenler"].append(neden(
                f"{dk_yaz(e)} VAR kaydı ({takim}, {e.get('player') or 'oyuncu yok'}). İncelemenin sonucu dosyada yok.",
                "events", True))
        elif tip == "penalty_missed":
            a["nedenler"].append(neden(f"{dk_yaz(e)} {e.get('player') or takim} penaltı kaçırdı ({takim}).",
                                       "events", True))

    # Gol olmayan adayda sonraki pencerede gol oldu mu
    if not golcu_olaylar:
        sonraki = [g for g in mac.akis if t1 < an(g["olay"]) <= t1 + p]
        if sonraki:
            for g in sonraki:
                e = g["olay"]
                a["nedenler"].append(neden(
                    f"Sonraki {p} dakikada {dk_yaz(e)} {gol_adi(mac, e)} geldi "
                    f"({skor_yaz(g['sonra'])}).", "events", True))
        else:
            a["nedenler"].append(neden(f"Sonraki {p} dakikada gol olmadı; skor {skor_yaz(mac.skor_an(t1 + 0.005))} kaldı.",
                                       "events", True))

    # 2) momentum
    mo, ms = (mac.mom_once(t0, p), mac.mom_sonra(t1, p)) if mac.mom else (None, None)
    mom_puan = 0.0
    if mo is not None and ms is not None:
        mom_puan = abs(ms - mo) / MOMENTUM_OLCEK
        m_ilk, m_son = mac.mom[0][0], mac.mom[-1][0]
        a_bas, a_bit = int(math.ceil(t0 - p)), int(math.ceil(t0)) - 1
        s_bas, s_bit = int(math.floor(t1)) + 1, int(math.floor(t1 + p))
        once_ar = f"ilk {a_bit} dakikada" if t0 - p <= m_ilk else f"{a_bas}–{a_bit}. dakikalarda"
        sonra_ar = f"{s_bas}. dakikadan maç sonuna kadar" if t1 + p >= m_son else f"{s_bas}–{s_bit}. dakikalarda"
        yo, ys = mac.yon(mo), mac.yon(ms)

        def ifade(y, zaman):
            if y == "denge":
                return "dengedeydi" if zaman == "once" else "dengeye geldi"
            return f"{mac.ad[y]} lehineydi" if zaman == "once" else f"{mac.ad[y]} lehine döndü"
        if yo == ys:
            ikinci = "de öyle kaldı" if yo != "denge" else "de dengede kaldı"
            metin = f"Momentum {once_ar} {ifade(yo, 'once')}, {sonra_ar} {ikinci}."
        else:
            metin = f"Momentum {once_ar} {ifade(yo, 'once')}, {sonra_ar} {ifade(ys, 'sonra')}."
        a["nedenler"].append(neden(metin, "momentum", False,
                                   ekranda="Kaynağın dakika dakika momentum grafiği gösterilebilir; ortalamalar gösterilmez."))

    # 3) xG akisi
    xg_puan = 0.0
    xg_once = xg_sonra = None
    if mac.xg["home"] and mac.xg["away"]:
        xg_once = {s: round(mac.xg_kazanc(s, t0 - p, t0, False, False), 2) for s in ("home", "away")}
        xg_sonra = {s: round(mac.xg_kazanc(s, t1, t1 + p, True, True), 2) for s in ("home", "away")}
        xg_puan = abs((xg_sonra["home"] - xg_sonra["away"]) - (xg_once["home"] - xg_once["away"]))
        d0 = int(math.ceil(t0)) - 1
        d1 = int(math.floor(t1 + p))
        (h0, hm0), (a0, am0) = mac.xg_kadar("home", t0, False), mac.xg_kadar("away", t0, False)
        son_dk = max(mac.xg["home"][-1][0], mac.xg["away"][-1][0])
        mac_sonu = d1 >= son_dk
        (h1, hm1), (a1, am1) = mac.xg_kadar("home", min(d1, son_dk)), mac.xg_kadar("away", min(d1, son_dk))
        etiket1 = "maç sonunda" if mac_sonu else f"{d1}. dakika sonunda"
        a["nedenler"].append(neden(
            f"Birikimli xG {d0}. dakika sonunda {mac.ad['home']} {fmt_tr(h0, 2)} – {mac.ad['away']} {fmt_tr(a0, 2)}; "
            f"{etiket1} {mac.ad['home']} {fmt_tr(h1, 2)} – {mac.ad['away']} {fmt_tr(a1, 2)}.",
            "xgflow", True,
            degerler={"once": {"dakika": d0, "home": [hm0, h0], "away": [am0, a0]},
                      "sonra": {"dakika": d1 if not mac_sonu else "maç sonu", "home": [hm1, h1], "away": [am1, a1]},
                      "not": "[dakika, değer] çiftleri maç dosyasındaki xgflow kayıtlarıdır."}))
        a["_xg_kart"] = {"d0": d0, "d1": d1, "mac_sonu": mac_sonu, "once": (h0, a0), "sonra": (h1, a1)}

    a["olcum"] = {
        "not": "Hesaplanmış sayılar: yalnız sıralama için, ekrana konmaz.",
        "pencere_dk": p,
        "momentum_ort_once": None if mo is None else round(mo, 1),
        "momentum_ort_sonra": None if ms is None else round(ms, 1),
        "xg_once": xg_once, "xg_sonra": xg_sonra,
    }
    a["puan"] = {"skor": round(skor_puan, 2), "momentum": round(mom_puan, 2), "xg": round(xg_puan, 2),
                 "toplam": round(skor_puan + mom_puan + xg_puan, 2)}

    # Tekrar sahnesi onerisi: kalici gol aday icindeyse o, yoksa adaydaki son gol
    goller = [g for g in golcu_olaylar if g.get("sut")]
    sec = next((g for g in goller if g is mac.kalici), goller[-1] if goller else None)
    if sec:
        e = sec["olay"]
        a["tekrar_onerisi"] = {"dakika": dk_yaz(e), "oyuncu": e.get("player"), "asist": e.get("assist"),
                               "takim": e["team"], "skor": f"{skor_yaz(sec['once'])} → {skor_yaz(sec['sonra'])}",
                               "sut": sec["sut"]}


def baslik(mac, a):
    goller = [g for g in mac.akis if g["olay"] in a["olaylar"]]
    if a["tur"] == "gol_kumesi":
        return f"{SAYI_ADI.get(len(goller), len(goller))} golle {ayrilma(goller[0]['once'])} {yonelme(goller[-1]['sonra'])}"
    if a["tur"] == "gol":
        g = goller[0]
        ad = gol_adi(mac, g["olay"])
        return f"{ad[0].upper() + ad[1:]}: {ayrilma(g['once'])} {yonelme(g['sonra'])}"
    if a["tur"] == "degisiklik":
        takimlar = []
        for e in a["olaylar"]:
            if mac.ad.get(e.get("team")) and mac.ad[e["team"]] not in takimlar:
                takimlar.append(mac.ad[e["team"]])
        n = len(a["olaylar"])
        return f"{' ve '.join(takimlar)}: {n} oyuncu değişikliği" if n > 1 else f"{takimlar[0]} oyuncu değişikliği"
    e = a["olaylar"][0] if a["olaylar"] else {}
    if a["tur"] == "kirmizi_kart":
        return f"{e.get('player')} kırmızı kart gördü"
    if a["tur"] == "var":
        return f"VAR kaydı · {e.get('player') or mac.ad.get(e.get('team'), '')}"
    if a["tur"] == "penalti_kacti":
        return f"{e.get('player')} penaltı kaçırdı"
    return f"Momentum dönüşü ({a['dakika']})"


def veri_karti(mac, a):
    """Ilk aday icin stat_compare karti. Satirlardaki sayilar kaynakta birebir durur."""
    rows = []
    goller = [g for g in mac.akis if g["olay"] in a["olaylar"]]
    if goller:
        rows.append({"label": "Skor · önce", "home": goller[0]["once"][0], "away": goller[0]["once"][1]})
        rows.append({"label": "Skor · sonra", "home": goller[-1]["sonra"][0], "away": goller[-1]["sonra"][1]})
    else:
        sk = mac.skor_an(a["bas"])
        rows.append({"label": "Skor", "home": sk[0], "away": sk[1]})
    xk = a.get("_xg_kart")
    if xk:
        # Şut akışının değerleri. Kaynağın özet tablosundaki xG farklı olabilir (FB–TS: 2,25 ve 2,56),
        # o yüzden satır "xG akışı" diye adlandırılır ve maç sonu toplamı karta konmaz.
        rows.append({"label": f"xG akışı · {xk['d0']}. dk", "home": xk["once"][0], "away": xk["once"][1], "decimals": 2})
        rows.append({"label": "xG akışı · maç sonu" if xk["mac_sonu"] else f"xG akışı · {xk['d1']}. dk",
                     "home": xk["sonra"][0], "away": xk["sonra"][1], "decimals": 2})
    return {
        "t": None,
        "type": "data_card",
        "id": "kart_kirilma",
        "kind": "stat_compare",
        "duration": 5.0,
        "eyebrow": f"KIRILMA ANI · {a['dakika']}",
        "title": a["baslik"],
        "data": {"rows": rows[:5]},
        "kaynak": mac.kaynak or "KAYNAK YOK: karti ekrana koyma",
    }


def soru_cevabi(mac, adaylar):
    gol = next((a for a in adaylar if a["tur"] in ("gol", "gol_kumesi")), None)
    deg = next((a for a in adaylar if a["tur"] == "degisiklik"), None)
    if not gol and not deg:
        return None
    out = {"soru": "Önce gollere mi baksın, oyuncu değişikliklerine mi?",
           "en_guclu_gol_adayi": gol and gol["id"], "en_guclu_degisiklik_adayi": deg and deg["id"]}
    if gol and deg:
        sonra_gol = any(deg["bit"] < an(g["olay"]) <= deg["bit"] + deg["_p"] for g in mac.akis)
        if gol["puan"]["toplam"] >= deg["puan"]["toplam"]:
            ek = "" if sonra_gol else " ama skor değişmedi"
            out["cevap"] = (f"Bu maçta önce gollere bakmak gerekiyor. {gol['dakika']}: {gol['baslik']}. "
                            f"En güçlü değişiklik penceresi {deg['dakika']}{ek}.")
        else:
            out["cevap"] = (f"Bu maçta oyuncu değişiklikleri daha büyük kırılma: {deg['dakika']} ({deg['baslik']}). "
                            f"En güçlü gol adayı {gol['dakika']}: {gol['baslik']}.")
    else:
        tek = gol or deg
        out["cevap"] = f"Dosyada yalnız bir tür aday var: {tek['dakika']} ({tek['baslik']})."
    out["not"] = "Karşılaştırma sıralama puanına göre; puan hesaplanmış bir sayıdır, ekrana konmaz."
    return out


def bul(data, p=10, en_cok=3):
    mac = Mac(data)
    adaylar = []
    for kume in kumele([g["olay"] for g in mac.akis], GOL_KUME_DK):
        adaylar.append(aday_kur(mac, "gol_kumesi" if len(kume) > 1 else "gol", kume, p))
    subs = [e for e in mac.events if e.get("type") == "substitution"]
    for kume in kumele(subs, DEGISIKLIK_KUME_DK):
        adaylar.append(aday_kur(mac, "degisiklik", kume, p))
    for e in mac.events:
        if e.get("type") == "card" and e.get("detail") == "red":
            adaylar.append(aday_kur(mac, "kirmizi_kart", [e], p))
        elif e.get("type") == "var":
            adaylar.append(aday_kur(mac, "var", [e], p))
        elif e.get("type") == "penalty_missed":
            adaylar.append(aday_kur(mac, "penalti_kacti", [e], p))

    # Olaydan bagimsiz en sert momentum donusu
    en_sert = None
    if mac.mom:
        son = int(max(m for m, _ in mac.mom))
        for t in range(p + 1, son - p + 1):
            o, s = mac.mom_once(t, p), mac.mom_sonra(t, p)
            if o is None or s is None:
                continue
            if en_sert is None or abs(s - o) > abs(en_sert[1]):
                en_sert = (t, s - o)
        if en_sert:
            t = en_sert[0]
            yakin = [a for a in adaylar if a["bas"] - 3 <= t <= a["bit"] + 3]
            if yakin:
                for a in yakin:
                    a["_en_sert"] = t
            else:
                adaylar.append(aday_kur(mac, "momentum_donusu", [], p, t0=float(t), t1=float(t)))

    for a in adaylar:
        olcum_ve_puan(mac, a)
        a["baslik"] = baslik(mac, a)
        if a.get("_en_sert") is not None:
            a["nedenler"].append(neden(
                f"Maçtaki en sert momentum dönüşü ({a['_en_sert']}. dakika çevresi) bu ana denk geliyor.",
                "momentum", False, ekranda="Grafikte gösterilebilir; fark sayısı gösterilmez."))
        if a["tur"] == "momentum_donusu":
            a["nedenler"].insert(0, neden("Bu dakikanın 3 dakika çevresinde dosyada olay yok; aday yalnız "
                                          "momentumdan çıktı.", "events + momentum", False))

    adaylar.sort(key=lambda a: (-a["puan"]["toplam"], a["bas"]))
    cevap = soru_cevabi(mac, adaylar)
    secilen = adaylar[:en_cok]
    kart = veri_karti(mac, secilen[0]) if secilen else None

    def temiz(a, sira):
        out = {"sira": sira, "id": a["id"], "tur": a["tur"], "dakika": a["dakika"], "baslik": a["baslik"],
               "olaylar": a["olaylar"], "nedenler": a["nedenler"], "olcum": a["olcum"], "puan": a["puan"]}
        if a.get("tekrar_onerisi"):
            out["tekrar_onerisi"] = a["tekrar_onerisi"]
        return out

    sc = (data.get("match") or {}).get("score") or {}
    return {
        "version": "1.0",
        "uretici": "kirilma_ani.py",
        "mac": {"home": mac.ad["home"], "away": mac.ad["away"],
                "skor": f"{sc.get('home')}-{sc.get('away')}" if is_num(sc.get("home")) else None,
                "tarih": (data.get("match") or {}).get("date")},
        "kaynak": mac.kaynak or None,
        "yontem": {
            "pencere_dk": p,
            "gol_kumesi_dk": GOL_KUME_DK,
            "degisiklik_kumesi_dk": DEGISIKLIK_KUME_DK,
            "puan": "skor (durumu değiştiren her gol 1, maçı kazandıran gol +1) + |momentum ortalaması farkı| / "
                    f"{MOMENTUM_OLCEK} + |iki takımın xG farkındaki değişim|",
            "alanlar": ["events", "momentum", "xgflow", "shots"],
        },
        "uyarilar": mac.uyarilar,
        "adaylar": [temiz(a, i + 1) for i, a in enumerate(secilen)],
        "diger_adaylar": [{"id": a["id"], "dakika": a["dakika"], "baslik": a["baslik"], "puan": a["puan"]["toplam"]}
                          for a in adaylar[en_cok:]],
        "soru_cevabi": cevap,
        "veri_karti": kart,
        "veri_karti_notu": "t değeri kurguda verilir; karttaki sayılar kaynakta birebir durur (xG satırları "
                           "birikimli akışın o dakikadaki değeri).",
    }


def main():
    ap = argparse.ArgumentParser(description="Maç dosyasından kırılma anı adayları çıkarır.")
    ap.add_argument("mac_verisi")
    ap.add_argument("-o", "--out", required=True, help="kirilma_adaylari.json")
    ap.add_argument("--pencere", type=int, default=10, help="önce/sonra penceresi, dakika (varsayılan 10)")
    ap.add_argument("--en-cok", type=int, default=3, help="kaç aday yazılsın (varsayılan 3)")
    args = ap.parse_args()

    data = json.loads(Path(args.mac_verisi).read_text(encoding="utf-8"))
    if not isinstance(data.get("events"), list) or not data["events"]:
        print("HATA: maç dosyasında 'events' yok ya da boş; kırılma anı olaylar olmadan aranmaz.")
        sys.exit(2)
    sonuc = bul(data, p=args.pencere, en_cok=max(1, args.en_cok))
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(sonuc, ensure_ascii=False, indent=2), encoding="utf-8")

    print(f"{sonuc['mac']['home']} {sonuc['mac']['skor']} {sonuc['mac']['away']} · kaynak: {sonuc['kaynak']}")
    for u in sonuc["uyarilar"]:
        print(f"UYARI: {u}")
    for a in sonuc["adaylar"]:
        print(f"\n{a['sira']}. {a['dakika']}  {a['baslik']}  (puan {a['puan']['toplam']}: skor {a['puan']['skor']}, "
              f"momentum {a['puan']['momentum']}, xG {a['puan']['xg']})")
        for n in a["nedenler"]:
            isaret = "" if n["ekrana_uygun"] else "  [ekrana sayı konmaz]"
            print(f"   - [{n['alan']}] {n['metin']}{isaret}")
    if sonuc["diger_adaylar"]:
        print("\nDiğer adaylar: " + ", ".join(f"{d['dakika']} {d['baslik']} ({d['puan']})"
                                             for d in sonuc["diger_adaylar"]))
    if sonuc["soru_cevabi"]:
        print(f"\nSoru: {sonuc['soru_cevabi']['soru']}\nCevap: {sonuc['soru_cevabi']['cevap']}")
    print(f"\nYazıldı: {out}")


if __name__ == "__main__":
    main()
