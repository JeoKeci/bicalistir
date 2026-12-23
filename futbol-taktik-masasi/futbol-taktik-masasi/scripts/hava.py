"""3D sahnenin ışığı: golün atıldığı saatte güneş neredeydi, hava nasıldı? Yalnız hesap; ağa çıkmaz, paket istemez.

Kullanım (denemek için):
  python hava.py <mac_verisi.json> --dakika 19          # o golün saati, güneşin yüksekliği ve sahne ışığı

Girdi maç dosyasındaki üç alan (kaynak_bzzoiro.py yazar, elle de doldurulabilir):
  match.kickoff_utc       "2026-12-06T13:00:00Z"   başlama saati
  match.second_half_utc   "2026-12-06T14:04:22Z"   ikinci yarının başlama saati (yoksa başlama + 62 dk alınır)
  match.weather           {"description": "cloudy", "temperature_c": 12}

Güneşin yeri tarih, saat ve ev sahibinin şehrinden hesaplanır (yaklaşık 0,1° doğrulukta; sahnede fark edilmez).
Stadyumun hangi yöne baktığı bilinmediği için saha kuzey-güney doğrultusunda sayılır: güneşin yönü temsilidir, yüksekliği değil.
"""

import argparse
import json
import math
import re
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

# Şehirlerin yaklaşık yeri (enlem, boylam). Güneş hesabı için 0,1° yeter.
SEHIR = {
    "İstanbul": (41.0, 29.0), "Ankara": (39.9, 32.9), "İzmir": (38.4, 27.1), "Trabzon": (41.0, 39.7), "Samsun": (41.3, 36.3), "Konya": (37.9, 32.5),
    "Rize": (41.0, 40.5), "Alanya": (36.5, 32.0), "Antalya": (36.9, 30.7), "Diyarbakır": (37.9, 40.2), "Erzurum": (39.9, 41.3), "Gaziantep": (37.1, 37.4),
    "Çorum": (40.6, 35.0), "Kocaeli": (40.8, 29.9), "Kayseri": (38.7, 35.5), "Sivas": (39.7, 37.0), "Adana": (37.0, 35.3), "Mersin": (36.8, 34.6),
    "Hatay": (36.2, 36.2), "Bodrum": (37.0, 27.4), "Bursa": (40.2, 29.0), "Eskişehir": (39.8, 30.5), "Sakarya": (40.7, 30.4), "Bolu": (40.7, 31.6),
    "Manisa": (38.6, 27.4), "Giresun": (40.9, 38.4), "Malatya": (38.4, 38.3), "Denizli": (37.8, 29.1), "Balıkesir": (39.6, 27.9), "Iğdır": (39.9, 44.0),
    "Van": (38.5, 43.4), "Şanlıurfa": (37.2, 38.8), "Ordu": (41.0, 37.9), "Elazığ": (38.7, 39.2), "Kahramanmaraş": (37.6, 36.9), "Muğla": (37.2, 28.4),
}
# Takım adında geçen sözcük → şehir (adında şehir geçmeyenler; şehir adı geçenler aşağıda kendiliğinden bulunur)
TAKIM = {"beşiktaş": "İstanbul", "fenerbahçe": "İstanbul", "galatasaray": "İstanbul", "başakşehir": "İstanbul", "kasımpaşa": "İstanbul", "eyüpspor": "İstanbul",
         "karagümrük": "İstanbul", "pendik": "İstanbul", "ümraniye": "İstanbul", "istanbulspor": "İstanbul", "sarıyer": "İstanbul", "esenler": "İstanbul",
         "göztepe": "İzmir", "altay": "İzmir", "altınordu": "İzmir", "karşıyaka": "İzmir", "amedspor": "Diyarbakır", "gençlerbirliği": "Ankara",
         "ankaragücü": "Ankara", "keçiören": "Ankara", "hatayspor": "Hatay"}
# Türkiye dışı ligler: ülkenin ortası (saat hatası en çok 20-30 dakikalık güneş farkı demektir)
LIG = {"premier league": (52.5, -1.5), "championship": (52.5, -1.5), "la liga": (40.2, -3.7), "bundesliga": (51.0, 10.0), "serie a": (43.0, 12.0), "ligue 1": (46.5, 2.5),
       "eredivisie": (52.1, 5.3), "primeira liga": (40.0, -8.3)}
TR_LIG = {"süper lig", "trendyol süper lig", "1. lig", "tff 1. lig", "türkiye kupası", "ziraat türkiye kupası", "turkish cup"}
HAVA_AD = {"acik": "AÇIK", "parcali": "PARÇALI BULUTLU", "bulutlu": "BULUTLU", "yagmurlu": "YAĞMURLU", "karli": "KARLI", "sisli": "SİSLİ"}


def zaman_oku(s):
    """ISO saat → UTC datetime; saat dilimi yazmıyorsa UTC sayılır. Okunamazsa None."""
    try:
        t = datetime.fromisoformat(str(s).strip().replace("Z", "+00:00"))
    except ValueError:
        return None
    if len(str(s).strip()) < 16:                                        # yalnız tarih: saat bilinmiyor
        return None
    return t.astimezone(timezone.utc) if t.tzinfo else t.replace(tzinfo=timezone.utc)


def gunes_yeri(utc, enlem, boylam):
    """(yükseklik°, azimut° kuzeyden saat yönünde). Düşük duyarlıklı astronomik formül, 1950-2050 arası 0,01-0,1°."""
    g = utc.timestamp() / 86400 + 2440587.5 - 2451545.0                  # J2000'den bu yana gün
    M = math.radians((357.528 + 0.9856003 * g) % 360)
    lam = math.radians((280.460 + 0.9856474 * g + 1.915 * math.sin(M) + 0.020 * math.sin(2 * M)) % 360)
    eps = math.radians(23.439 - 4e-7 * g)
    ra, dek = math.atan2(math.cos(eps) * math.sin(lam), math.cos(lam)), math.asin(math.sin(eps) * math.sin(lam))
    H = math.radians(((18.697374558 + 24.06570982441908 * g) % 24) * 15 + boylam) - ra
    fi = math.radians(enlem)
    yuk = math.asin(math.sin(fi) * math.sin(dek) + math.cos(fi) * math.cos(dek) * math.cos(H))
    az = math.atan2(-math.sin(H), math.tan(dek) * math.cos(fi) - math.sin(fi) * math.cos(H))
    return math.degrees(yuk), math.degrees(az) % 360


def _kucuk(s):
    return str(s or "").replace("I", "ı").replace("İ", "i").lower()


def konum_bul(data):
    """(ad, enlem, boylam, Türkiye mi). Ev sahibinin şehri; bilinmiyorsa ligin ülkesi; o da yoksa None."""
    ev, lig = _kucuk(((data.get("teams") or {}).get("home") or {}).get("name")), _kucuk((data.get("match") or {}).get("competition"))
    for k, sehir in TAKIM.items():
        if k in ev:
            return (sehir, *SEHIR[sehir], True)
    for sehir, yer in SEHIR.items():
        if _kucuk(sehir) in ev:
            return (sehir, *yer, True)
    if lig in TR_LIG:
        return ("Türkiye", 39.5, 33.0, True)
    for k, yer in LIG.items():
        if lig == k:
            return (lig, *yer, False)
    return None


def dakika_oku(dk):
    m = re.match(r"\s*(\d+)(?:\s*\+\s*(\d+))?", str(dk))
    return (int(m.group(1)), int(m.group(2) or 0)) if m else (0, 0)


def gol_saati(match, dakika):
    """Golün UTC saati. İkinci yarının başlangıcı dosyada varsa oradan sayılır."""
    bas = zaman_oku(match.get("kickoff_utc"))
    if not bas:
        return None
    dk, ek = dakika_oku(dakika)
    if dk <= 45:
        return bas + timedelta(minutes=dk + ek)
    iki = zaman_oku(match.get("second_half_utc"))
    if not iki or not timedelta(minutes=50) < iki - bas < timedelta(minutes=100):
        iki = bas + timedelta(minutes=62)
    return iki + timedelta(minutes=dk - 45 + ek)


def hava_oku(w):
    """Kaynağın hava yazısı → (tür, bulut 0…1, yağmur 0…1). Bilinmeyen yazıda (None, 0, 0)."""
    d = _kucuk((w or {}).get("description") if isinstance(w, dict) else w)
    if not d or d == "unknown":
        return None, 0.0, 0.0
    if any(k in d for k in ("rain", "drizzle", "shower", "thunder", "storm", "yağmur", "sağanak")):
        return "yagmurlu", 1.0, 0.45 if any(k in d for k in ("light", "drizzle", "hafif")) else 0.85
    if "snow" in d or "kar" in d.split():
        return "karli", 1.0, 0.0
    if "fog" in d or "mist" in d or "sis" in d:
        return "sisli", 1.0, 0.0
    if "partly" in d or "parçalı" in d or "few" in d:
        return "parcali", 0.4, 0.0
    if "cloud" in d or "overcast" in d or "bulut" in d or "kapalı" in d:
        return "bulutlu", 0.9, 0.0
    return "acik", 0.0, 0.0


HAVA_ZORLA = {"acik": (0.0, 0.0), "parcali": (0.4, 0.0), "bulutlu": (0.9, 0.0), "yagmurlu": (1.0, 0.85)}


def isik_sec(data, dakika, hucum="home", isik="oto", hava="oto"):
    """Sahnenin ışığı: (stadyum seçenekleri, pozlama, kayıt). isik / hava 'oto' değilse o seçenek zorlanır.

    kayit["yazi"] ekrana konacak kısa satırdır ("16.19 · BULUTLU · 12°C"); yalnız saat ve hava dosyadan geldiyse dolar.
    """
    match = data.get("match") or {}
    tur, bulut, yagmur = hava_oku(match.get("weather"))
    kayit = {"kaynakli": False, "yazi": ""}
    if hava != "oto":
        tur, (bulut, yagmur) = hava, HAVA_ZORLA[hava]
    an, yer = gol_saati(match, dakika), konum_bul(data)
    yuk = az = None
    if an and yer:
        yuk, az = gunes_yeri(an, yer[1], yer[2])
        kayit.update(gol_saati_utc=an.strftime("%Y-%m-%dT%H:%MZ"), konum=yer[0], gunes_yukseklik=round(yuk, 1), gunes_azimut=round(az, 1))
    if isik == "oto":
        isik = "gece" if yuk is None or yuk < -11.5 else "aksam" if yuk < 12 else "gunduz"
        kayit["kaynakli"] = yuk is not None
    elif yuk is None or (isik == "gunduz") != (yuk >= 12):               # ışık elle seçildi: güneş de ona uysun
        yuk, az = {"gece": (-30.0, 270.0), "aksam": (0.0, 255.0), "gunduz": (42.0, 215.0)}[isik]
    # Dünya: +x golün atıldığı kale. Ev sahibi ilk yarı kuzeye hücum eder sayılır; z ekseni +x'in sağıdır, bu yüzden açı kuzeyden saat yönünde aynen geçer
    kuzey = (hucum == "home") == (dakika_oku(dakika)[0] <= 45)
    azw = round(((az if az is not None else 250.0) + (0 if kuzey else 180)) % 360, 1)
    st = {"isik": isik, "gunes": {"azimut": azw, "yukseklik": round(max(8.0, yuk if yuk is not None else 8.0), 1)}}
    if bulut:
        st["bulut"] = bulut
    if yagmur:
        st["yagmur"] = yagmur
    if isik == "aksam":
        st["alaca"] = round(min(1.0, max(0.04, (yuk + 12) / 24)), 3)
    pozlama = round(1 + 0.18 * bulut, 3) if isik == "gunduz" else 1.0
    if kayit["kaynakli"] and hava == "oto":
        yerel = f"{(an + timedelta(hours=3)):%H.%M}" if yer[3] else ""
        w = match.get("weather") if isinstance(match.get("weather"), dict) else {}
        der = w.get("temperature_c")
        kayit["yazi"] = " · ".join(x for x in (yerel, HAVA_AD.get(tur, ""), f"{round(float(der))}°C" if isinstance(der, (int, float)) else "") if x)
    kayit["stadyum"] = st
    return st, pozlama, kayit


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description="Golün saatindeki güneş ve hava → 3D sahne ışığı")
    ap.add_argument("mac_verisi")
    ap.add_argument("--dakika", required=True)
    a = ap.parse_args()
    print(json.dumps(isik_sec(json.loads(Path(a.mac_verisi).read_text(encoding="utf-8")), a.dakika)[2], ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
