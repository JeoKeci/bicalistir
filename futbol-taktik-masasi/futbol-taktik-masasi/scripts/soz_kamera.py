"""Konuşmadaki kamera komutlarını çekim listesine çevirir (sahne3d.py --konusma kullanır; tek başına da denenir).

  python soz_kamera.py transkript.json            # bulunan komutları ve saniyelerini yazar

Girdi, ses_coz.py çıktısıdır (kelime zaman damgalı). Söylenebilecekler:
  zaman   : "dur", "dondur" · "oynat", "devam et" · "yavaş çekim", "ağır çekim" · "geri sar", "başa al"
  kamera  : "üç boyuta çevir" · "etrafında dön" · "kalecinin gözünden" · "9 numaranın gözünden" · "topun arkasından"
            "yukarıdan göster", "kuşbakışı" · "kalenin arkasından" · "10 numaranın arkasından" · "yayın kamerası"
            "fotoğrafı sahaya ser" · "ofsayt çizgisini çek", "ofsayt var mı" (yalnız fotoğraftan kurulan sahnede)
            "fotoğrafa dön"
  sahne   : "yağmur yağsın", "yağmuru durdur" · "tribünler coşsun"
  çizim   : "9 numarayı işaretle" · "kaleciyle top arasını ölç", "topun kaleye uzaklığı kaç metre" · "isimleri göster",
            "isimleri gizle" · "çizimleri sil"
Komut, söylenen son kelimeden hemen sonra uygulanır; arada söylenen başka cümleler etkilemez.
"""

import difflib
import json
import re
import sys
import unicodedata
from pathlib import Path

GECIKME = 0.12                                   # komutun son kelimesinden sonra (sn)
SAYILAR = {"bir": 1, "iki": 2, "üç": 3, "dört": 4, "beş": 5, "altı": 6, "yedi": 7, "sekiz": 8, "dokuz": 9,
           "on": 10, "yirmi": 20, "otuz": 30, "kırk": 40, "elli": 50, "altmış": 60, "yetmiş": 70, "seksen": 80, "doksan": 90}

# (ad, tür, kalıp): kalıplar sade metinde aranır; önce yazılan önce tutar
KOMUTLAR = [
    ("temizle", "cizim", r"\b(çizim|işaret|çizgi|ölçü)\w* (\w+ )?(sil|temizle|kaldır)\w*|\b(hepsini|her şeyi|ekranı) (sil|temizle|kaldır)\w*"),
    ("ofsayt", "kamera", r"\b(of+ ?sa[yi][td]|offside|var çizgi)\w*( (çizgi|pozisyon|hat)\w*)?( (\w+ )?(çiz|çek|göster|bak|ölç|var|yok|kontrol|incele)\w*)?( m[ıiuü]\b)?"),
    ("isim_gizle", "cizim", r"\b(isim|ad)\w* (\w+ )?(gizle|kapat|kaldır|sil)\w*"),
    ("isim", "cizim", r"\b(isim|ad)(ler|lar)\w* (\w+ )?(göster|yaz|aç|getir)\w*"),
    ("olc", "cizim", r"\b(arası\w*|mesafe\w*|uzaklı\w*) (\w+ )?(ölç\w*|göster\w*|kaç metre|ne kadar)|\bkaç metre\w*|\bölç\w*"),
    ("isaretle", "cizim", r"\bişaretle\w*|\bişaret (koy|et)\w*"),
    ("yagmur_dur", "sahne", r"\byağmur\w* (dur|kes|kapat|bitir|bitsin|din)\w*"),
    ("yagmur", "sahne", r"\byağmur\w* (yağ|başla|aç|ver|olsun|getir)\w*"),
    ("cosku", "sahne", r"\b(tribün|seyirci|taraftar)\w* (\w+ )?(coş|bağır|ayağa|patla|zıpla|çılgın)\w*"),
    ("ser", "kamera", r"\b(saha\w*|yere|zemin\w*|çim\w*) (ser|yatır|yay)\w*"),
    ("don", "kamera", r"\b(fotoğraf\w*|kare\w*) (geri )?dön\w*"),
    ("acil", "kamera", r"\b(üç|3) ?(boyut\w*|de\b|d\b)( (çevir|yap|dönüştür|getir|al)\w*)?"),
    ("goz", "kamera", r"\bgöz(ün|ler)\w*"),
    ("yorunge", "kamera", r"\b(etraf|çevre)\w*( \w+)? (dön|döndür|dolaş|dolan|gez|tur at)\w*|\bdöndür\w*"),
    ("top", "kamera", r"\btop(un|u) (\w+ )?(arka|peş|takip)\w*( et)?"),
    ("tepe", "kamera", r"\b(yukarıdan|tepeden|kuş ?bakış\w*|üstten)"),
    ("omuz", "kamera", r"\b(omz|omuz)\w*"),
    ("kale", "kamera", r"\bkale(nin)? arka\w*"),
    ("omuz", "kamera", r"\barkasından"),
    ("yayin", "kamera", r"\b(yayın|ana|normal|televizyon) (kamera|görüntü|açı)\w*"),
    ("geri", "zaman", r"\b(geri (sar|al)|başa (al|sar|dön))\w*"),
    ("yavas", "zaman", r"\b(ağır çekim|yavaş çekim|yavaşlat|yavaş)\w*"),
    ("oynat", "zaman", r"\b(oynat|devam|başlat)\w*|\boyna\b"),
    ("dur", "zaman", r"\b(dur|durdur\w*|dondur\w*|dursun)\b"),
]
# komut → oynatma hızı (vuruştan önce, top havadayken, sonra)
HIZLAR = {"oynat": (1.0, 0.5, 0.9), "yavas": (0.5, 0.2, 0.35), "dur": (0, 0, 0), "geri": (-2.4, -2.4, -2.4)}
OYNAR = ("goz", "omuz", "top", "yayin", "kale")                            # kendi başına da oynayan çekimler


def sade(s):
    """Küçük harf (Türkçe), noktalama yok."""
    s = s.replace("I", "ı").replace("İ", "i").lower().replace("’", "'")
    return re.sub(r"[^\wçğıöşü']", "", s).split("'")[0] if "'" in s else re.sub(r"[^\w]", "", s)


def katla(s):
    """Aksansız karşılaştırma: 'Çalhanoğlu' ~ 'calhanoglu'."""
    s = sade(s).replace("ı", "i")
    return "".join(c for c in unicodedata.normalize("NFKD", s) if not unicodedata.combining(c))


def sayi_oku(kelimeler):
    """Sondaki sayı kelimeleri: ['on','bir'] → 11, ['9'] → 9."""
    if not kelimeler:
        return None
    son = kelimeler[-1]
    if son.isdigit():
        return int(son)
    if son in SAYILAR:
        v = SAYILAR[son]
        if v < 10 and len(kelimeler) > 1 and SAYILAR.get(kelimeler[-2], 0) >= 10:
            v += SAYILAR[kelimeler[-2]]
        return v
    return None


def kim_mi(L, i, kisiler, es):
    """L[i] kelimesi kimi / neyi anlatıyor: kimlik, 'top', 'kale' ya da None."""
    k = L[i]
    if re.match(r"top(un|u|a|la|tan)?$", k):
        return "top"
    if re.match(r"kal[ei]ci", k):                                          # "kalici": tanıma programının sık yaptığı yanlış
        return es.get("kaleci") or next((o["id"] for t in ("kb", "ka") for o in kisiler if o["takim"] == t), None)
    if re.match(r"kale(ye|nin|den|yle|yi)?$", k):
        return "kale"
    if k.startswith("hakem"):
        return next((o["id"] for o in kisiler if o["takim"] == "h"), None)
    if re.match(r"(vuran|penaltıcı|golcü|forvet|şutör|atan)", k):
        return es.get("vuran")
    if k.startswith("numara"):
        n = sayi_oku(L[:i])
        adaylar = [o for o in kisiler if n is not None and str(o.get("no")) == str(n) and o["takim"] != "h"]
        v = next((o["takim"] for o in kisiler if o["id"] == es.get("vuran")), "a")               # iki takımda da varsa topa vuranın takımı
        return min(adaylar, key=lambda o: o["takim"] != v)["id"] if adaylar else None
    kk = katla(k)
    for o in kisiler:
        for parca in (o.get("ad") or "").split():
            a = katla(parca)
            if len(a) >= 4 and (kk.startswith(a[:max(4, len(a) - 1)]) or (len(a) >= 5 and difflib.SequenceMatcher(None, kk[:len(a)], a).ratio() >= 0.8)):
                return o["id"]
    return None


def kisi_bul(once, kisiler, es):
    """Komuttan önceki en çok beş kelimeden kimin kastedildiği. Dönüş: kimlik, 'top' ya da None."""
    once = once[-5:]
    for i in range(len(once) - 1, -1, -1):
        k = kim_mi(once, i, kisiler, es)
        if k and k != "kale":
            return k
        if once[i].startswith("numara"):                                  # numara söylendi ama sahada yok: başkasına kayma
            return None
    return None


def cumle(W, i0, i1):
    """Komutun geçtiği cümlenin kelime aralığı (en çok 9 önce, 6 sonra)."""
    a, b = i0, i1
    while a > max(0, i0 - 9) and W[a - 1]["w"][-1:] not in ".?!…":
        a -= 1
    while b < min(len(W) - 1, i1 + 6) and W[b]["w"][-1:] not in ".?!…":
        b += 1
    return a, b


def olculecek(W, S, i0, i1, kisiler, es):
    """'Kaleciyle top arasını ölç' → ['3', 'top']; tek ad geçerse öbür uç kale, hiç geçmezse top ile kale."""
    a, b = cumle(W, i0, i1)
    L = []
    for i in range(a, b + 1):
        k = kim_mi(S[a:b + 1], i - a, kisiler, es)
        if k and k not in L:
            L.append(k)
    L = L[:2]
    for ek in ("kale", "top"):
        if len(L) < 2 and ek not in L:
            L.append(ek)
    return L


DAGAR = ("kalecinin kaleciyle kaleciyi gözünden etrafında çevresinde oynat durdur dondur yavaş çekim geri sar topun topla arkasından yukarıdan tepeden "
         "göster fotoğrafa fotoğrafı sahaya yağmur yağsın durdur tribünler coşsun işaretle ölç arasını isimleri gizle çizimleri temizle numaranın numarayı "
         "boyuta çevir ofsayt çizgisini yayın kamerası kalenin hakemin").split()


def yakin_yaz(metin, kisiler):
    """Kısa komutta yanlış duyulan sözcükleri en yakın komut sözcüğüyle değiştirir ('Oynaç' → 'Oynat'). Yalnız hiç komut çıkmayan cümlede denenir."""
    out = []
    for w in metin.split():
        k = sade(w)
        bilinen = len(k) < 4 or k in DAGAR or k.isdigit() or k in SAYILAR or kim_mi([k], 0, kisiler, {}) is not None
        y = [] if bilinen else difflib.get_close_matches(k, DAGAR, 1, 0.76)
        out.append((y[0].capitalize() if w[:1].isupper() else y[0]) + (w[-1] if w[-1] in ".,!?" else "") if y else w)
    return " ".join(out)


def yazim(W):
    """Tanıma programının sık yaptığı yanlışlar ekrana çıkmasın: 'kalicinin' → 'kalecinin', 'maç kalesini üç boyuta' → 'maç karesini', 'çekim de oynat' → 'çekimde oynat'."""
    out = []
    for i, w in enumerate(W):
        y, once = re.sub(r"^([Kk])al[ıi]ci", r"\1aleci", w["w"]), sade(out[-1]["w"]) if out else ""
        if once == "maç" and any(re.match(r"boyut|çevir|dönüştür|3", sade(x["w"])) for x in W[i + 1:i + 6]):
            y = re.sub(r"^([Kk])ales", r"\1ares", y)
        if once in ("çekim", "hız") and sade(y) in ("de", "da") and i + 1 < len(W) and re.match(r"oyna|göster|ver|devam", sade(W[i + 1]["w"])):
            out[-1] = {**out[-1], "w": out[-1]["w"] + sade(y), "e": w["e"]}
            continue
        out.append({**w, "w": y})
    return out


def komut_bul(transkript, kisiler, es):
    """([{ad, tur, t, s, kim, kelime:[i0,i1]}], kelimeler): konuşma sırasıyla; kelimelerin yazımı düzeltilmiş döner."""
    W = yazim([w for seg in transkript.get("segments", []) for w in (seg.get("words") or [])])
    S = [sade(w["w"]) for w in W]
    metin, konum = "", []
    for i, s in enumerate(S):
        konum.append(len(metin))
        metin += s + " "
    dolu, out = [False] * len(W), []
    for ad, tur, kalip in KOMUTLAR:
        for m in re.finditer(kalip, metin):
            i0 = max(i for i, k in enumerate(konum) if k <= m.start())
            i1 = max(i for i, k in enumerate(konum) if k < m.end())
            if any(dolu[i0:i1 + 1]):
                continue
            kim = kisi_bul(S[:i0], kisiler, es) if ad in ("goz", "omuz", "yorunge", "isaretle") else None
            if ad == "isaretle" and kim in (None, "top"):
                a, b = cumle(W, i0, i1)
                kim = next((x for x in (kim_mi(S[a:b + 1], i - a, kisiler, es) for i in range(i1 + 1, b + 1)) if x not in (None, "top", "kale")), None)   # "işaretle dokuz numarayı"
                if kim is None:
                    continue
            if ad == "goz" and kim in (None, "top"):
                continue                                                  # "gözünü", "gözler" gibi sözler komut değildir
            if ad == "omuz":
                if kim == "top":
                    ad = "top"
                elif kim is None:
                    continue
            for i in range(i0, i1 + 1):
                dolu[i] = True
            j = i0                                                        # ekranda "9 numaranın gözünden" birlikte vurgulanır
            if kim and kim != "top" and j and not dolu[j - 1] and kim_mi(S, j - 1, kisiler, es) == kim:
                j -= 1
                if S[j].startswith("numara"):
                    j -= 2 if j > 1 and S[j - 1] in SAYILAR and SAYILAR[S[j - 1]] < 10 <= SAYILAR.get(S[j - 2], 0) else 1
            out.append({"ad": ad, "tur": tur, "t": round(W[i1]["e"] + GECIKME, 3), "s": W[i0]["s"], "kim": kim, "kelime": [j, i1],
                        **({"uc": olculecek(W, S, i0, i1, kisiler, es)} if ad == "olc" else {})})
    out.sort(key=lambda k: k["t"])
    L = []
    for k in out:                                                         # "yavaş yavaş oynat", "yavaş çekimde devam et": tek komut
        o = L[-1] if L else None
        if o and o["ad"] == "yavas" and k["ad"] in ("yavas", "oynat") and k["s"] - W[o["kelime"][1]]["e"] < 0.9:
            o.update(t=k["t"], kelime=[o["kelime"][0], k["kelime"][1]])
        else:
            L.append(k)
    return L, W


class Saat:
    """Oyun saati: film saniyesi → oyun saniyesi (parça parça doğrusal)."""

    def __init__(self, olay, alt, ust, g=0.0):
        self.v, self.k = (olay["vurusG"], olay["temasG"]) if olay else (None, None)
        self.alt, self.ust, self.t, self.g, self.hiz, self.lim, self.n = alt, ust, 0.0, g, None, None, [(0.0, g)]

    def _nokta(self):
        self.n.append((round(self.t, 4), round(self.g, 4)))

    def ilerle(self, tk):
        while self.hiz and self.t < tk - 1e-6:
            faz = 0 if self.v is None or self.g < self.v - 0.02 - 1e-6 else 1 if self.g < self.k + 0.05 - 1e-6 else 2
            h = self.hiz[faz]
            if not h:
                break
            if h > 0:
                sinir = [x for x in ([self.v - 0.02, self.k + 0.05] if self.v is not None else []) if x > self.g + 1e-6]
                sinir = min(sinir + [self.lim if self.lim is not None else self.ust])
            else:
                sinir = self.alt
            ts = self.t + (sinir - self.g) / h
            if ts <= self.t + 1e-6:
                self.hiz = None
                break
            if ts < tk:
                self.t, self.g = ts, sinir
                self._nokta()
                if abs(sinir - (self.alt if h < 0 else self.lim if self.lim is not None else self.ust)) < 1e-6:
                    self.hiz = None
            else:
                self.g += h * (tk - self.t)
                self.t = tk
        self.t = max(self.t, tk)
        self._nokta()

    def git(self, hedef, sure):
        self.t, self.g, self.hiz, self.lim = self.t + sure, hedef, None, None
        self._nokta()

    def komut(self, ad):
        self.lim = None
        if ad in ("oynat", "yavas") and self.g >= self.ust - 0.02:         # sonda "oynat": önce hızla başa sarar
            self.git(self.alt, 0.35)
        self.hiz = HIZLAR[ad] if ad != "dur" else None

    def oku(self, x):
        for (a, ga), (b, gb) in zip(self.n, self.n[1:]):
            if a <= x <= b:
                return ga if b - a < 1e-6 else ga + (gb - ga) * (x - a) / (b - a)
        return self.n[-1][1]

    def tablo(self, a, b):
        n = sorted({0.0, 1.0} | {round((x - a) / (b - a), 5) for x, _ in self.n if a < x < b})
        L = [[f, round(self.oku(a + f * (b - a)), 4)] for f in n]
        return L if max(v for _, v in L) - min(v for _, v in L) > 1e-3 else L[0][1]


def cizim_yap(k, kisiler):
    """Çizim komutunun sahnedeki karşılığı; zamanlar komut anına göredir (canlı oda ve film aynı şeyi kullanır)."""
    yer = lambda u: [52.5, 0.0] if u == "kale" else "top" if u == "top" else f"oyuncu:{u}"
    etiket = lambda o: o.get("ad") or ("Kaleci" if o["takim"][0] == "k" else f"{o['no']} numara" if o.get("no") else None)
    kisi = {o["id"]: o for o in kisiler}
    if k["ad"] == "isaretle":
        ad = etiket(kisi[k["kim"]])
        return {"isaret": [{"tur": "halka", "kim": k["kim"], "renk": "#FFD542", "yaricap": 0.8}],
                "katman": [{"tur": "isim", "sinif": "ana", "kim": k["kim"], "metin": ad}] if ad else []}
    if k["ad"] == "olc":
        u = [yer(x) for x in k["uc"]]
        return {"isaret": [{"tur": "cizgi", "a": u[0], "b": u[1], "kalin": 0.12}], "katman": [{"tur": "nokta", "olc": u, "metin": ""}]}
    if k["ad"] == "isim":
        return {"isaret": [], "katman": [{"tur": "isim", "kim": o["id"], "metin": etiket(o), "grup": "isim"} for o in kisiler if o["takim"] != "h" and etiket(o)]}
    return {"isaret": [], "katman": []}


def cizimler(komutlar, kisiler, son):
    """Çizim komutları → filmin işaret ve yazı katmanları (t0/t1 film zamanı). Silme komutuna ya da filmin sonuna kadar kalır."""
    acik, I, Y = [], [], []
    for k in komutlar:
        if k["tur"] != "cizim":
            continue
        t = k["t"]
        if k["ad"] in ("temizle", "isim_gizle"):
            for q in [q for q in acik if k["ad"] == "temizle" or q.get("grup") == "isim"]:
                q["t1"] = round(t + 0.3, 3)
                acik.remove(q)
            continue
        c = cizim_yap(k, kisiler)
        for q, L in [(q, I) for q in c["isaret"]] + [(q, Y) for q in c["katman"]]:
            q.update(t0=round(t, 3), t1=son)
            L.append(q)
            acik.append(q)
    return I, Y


def sahne_yollari(komutlar, saat=None):
    """Yağmur ve tribün komutları → film zamanına bağlı değerler ({"yagmurYol": [[t, 0…1], …], "coskuYol": …, "ortamYol": …}).
    saat: cekimlere_cevir'in oyun saati düğümleri; oyuncular donmuşken yağmurun ve tribünün yürümesi için ("dur" onları da dondurur)."""
    yag, cos, out, yurur = [[0, 0]], [[0, 0]], {}, []
    for k in komutlar:
        t = k["t"]
        if k["ad"] in ("yagmur", "yagmur_dur"):
            yag += [[t, yag[-1][1]], [round(t + 2.0, 2), 1 if k["ad"] == "yagmur" else 0]]
        elif k["ad"] == "cosku":
            cos = [n for n in cos if n[0] < t] + [[t, 0], [round(t + 0.6, 2), 1], [round(t + 6.0, 2), 1], [round(t + 8.0, 2), 0]]
        if k["ad"] in ("yagmur", "cosku", "dur"):                          # ortam saati: yağmur / tribün komutu başlatır, "dur" durdurur
            if yurur and yurur[-1][1] is None:
                yurur[-1][1] = t
            if k["ad"] != "dur":
                yurur.append([t, None])
    if len(yag) > 1:
        out["yagmurYol"] = yag
    if len(cos) > 1:
        out["coskuYol"] = cos
    if yurur and saat:
        son, ek, yol = saat[-1][0], 0.0, [[0, 0]]
        yurur = [[a, son if b is None else b] for a, b in yurur]
        for (a, ga), (b, gb) in zip(saat, saat[1:]):                       # oyun saatinin durduğu parçalar
            if abs(gb - ga) > 1e-6:
                continue
            for x, y in yurur:
                x, y = max(a, x), min(b, y)
                if y > x:
                    yol += [[round(x, 3), round(ek, 3)], [round(y, 3), round(ek + y - x, 3)]]
                    ek += y - x
        if ek:
            out["ortamYol"] = yol
    return out


def saat_siniri(olay, g0, g1):
    """Fotoğraf sahnesinde oynatılabilen aralık: vuruştan biraz önce … temasın hemen sonrası."""
    return max(g0, min(olay["vurusG"] - 0.8, 0.0 if olay.get("once") else 9) if olay else -1.2), min(g1, (olay["temasG"] + 0.55) if olay else 1.0)


def cekimlere_cevir(komutlar, sure, olay, g0, g1, foto=True):
    """Komut listesi → Kurgu.ekle girdileri. Film süresi = ses süresi + 0,6 sn.
    Zaman komutları tek bir oyun saatini sürer; kamera komutları çekim başlatır.
    foto=False: fotoğrafsız sahne (maç verisinden gol): yayın kamerasıyla başlar, [g0, g1] bütünüyle oynar."""
    son = round(sure + 0.6, 3)
    kam = [k for k in komutlar if k["tur"] == "kamera"]
    zam = [k for k in komutlar if k["tur"] == "zaman"]
    alt, ust = saat_siniri(olay, g0, g1) if foto else (g0, g1)
    ilk = "foto" if foto else "yayin"
    if not foto:
        kam = [{**k, "ad": "yayin"} if k["ad"] == "don" else k for k in kam if k["ad"] not in ("acil", "ser", "ofsayt")]

    # kamera parçaları
    P = [{"ad": ilk, "t0": 0.0}]
    for k in kam:
        if k["ad"] == "acil":
            if len(P) == 1:
                P.append({"ad": "tara", "t0": k["t"]})
            continue
        if k["t"] - P[-1]["t0"] < 0.5 and len(P) > 1:                      # üst üste iki komut: sonuncusu geçer
            P.pop()
        P.append({"ad": k["ad"], "t0": k["t"], "kim": k["kim"]})
    if len(P) == 1 and foto:
        P.append({"ad": "tara", "t0": min(1.2, son * 0.2)})
    if foto and P[1]["ad"] != "tara" and P[1]["t0"] > 3.8:                 # doğrudan kamera komutu: araya hızlı açılış
        P.insert(1, {"ad": "tara", "t0": P[1]["t0"] - 3.2})
    for i, p in enumerate(P):
        p["t1"] = P[i + 1]["t0"] if i + 1 < len(P) else son
        L = p["t1"] - p["t0"]
        p["gecis"] = round(min(2.4 if i and P[i - 1]["ad"] in ("tara", "foto") else 1.9 if p["ad"] == "don" else 1.1, L * (0.56 if p["ad"] == "don" else 0.45)), 3)

    # oyun saati: zaman komutları ve kendi başına oynayan çekimler sırayla
    s, sonki = Saat(olay, alt, ust, 0.0 if foto else g0), None
    E = sorted([(z["t"], 1, z) for z in zam if z["t"] < son] + [(p["t0"], 0, p) for p in P], key=lambda e: e[:2])
    for t, tur, e in E:
        s.ilerle(t)
        if tur:
            s.komut(e["ad"])
            sonki = e["ad"]
            continue
        ic = any(e["t0"] - 0.05 <= z["t"] < e["t1"] for z in zam)          # bu çekimin içinde kendi zaman komutu var
        topta = bool(olay) and e["ad"] == "top"                            # top kamerası yalnız uçuşu gösterir: vuruştan temasa
        s.alt, s.ust = (olay["vurusG"] - 0.25, olay["temasG"] - 0.005) if topta else (alt, ust)
        if e["ad"] in ("don", "ofsayt"):                                    # ikisi de fotoğraf anını gösterir
            s.git(0.0, e["gecis"])
        elif olay and e["ad"] in OYNAR and (foto or t > 0) and (not s.hiz or (s.g > olay["vurusG"] if e["ad"] == "top" else e["ad"] != "yayin" and s.g > olay["temasG"] - 0.1)):
            bas = olay["vurusG"] + (-0.25 if e["ad"] == "top" else -0.75 if e["ad"] in ("goz", "omuz", "yayin") else -0.1)
            if sonki == "dur":
                if e["ad"] == "top" and not olay["vurusG"] < s.g < olay["temasG"]:
                    s.git(0.0 if foto else olay["vurusG"] + 0.35 * (olay["temasG"] - olay["vurusG"]), e["gecis"])
            elif not ic:                                                   # komut verilmediyse çekim kendi oynar
                bit = olay["temasG"] - (0.005 if e["ad"] == "top" else 0)
                s.git(max(alt, bas), e["gecis"])
                L = max(0.6, (e["t1"] - e["t0"]) * 0.86 - e["gecis"])
                h = (bit - max(alt, bas)) / L
                s.hiz, s.lim = (h, h, h), bit
            elif e["ad"] == "top":
                s.git(bas, e["gecis"])
    s.ilerle(son)

    out = []
    for i, p in enumerate(P):
        L = round(p["t1"] - p["t0"], 3)
        if p["ad"] == "tara":
            ta = round(min(2.4, L * 0.5), 3)
            out += [{"ad": "tara", "sure": ta}, {"ad": "acil", "sure": round(L - ta, 3)}]
            continue
        q = {"ad": p["ad"], "sure": L}
        if p.get("kim") and p["kim"] != "top":
            q["kim"] = p["kim"]
        if not foto:
            q["g"] = s.tablo(p["t0"], p["t1"])
        if i:
            q["gecis"], q["g"] = p["gecis"], s.tablo(p["t0"], p["t1"])
        out.append(q)
    return out, s.n, son


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    tr = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
    kisiler = [{"id": "k", "takim": "kb", "ad": None}] + [{"id": str(n), "takim": "a", "no": n} for n in range(1, 30)]
    L, W = komut_bul(tr, kisiler, {"kaleci": "k", "vuran": "9"})
    for k in L:
        print(f"{k['t']:7.2f} sn  {k['ad']:8s} {k['kim'] or '':5s} «{' '.join(w['w'] for w in W[k['kelime'][0]:k['kelime'][1] + 1])}»")
    if not L:
        print("Komut bulunamadı.")


if __name__ == "__main__":
    main()
