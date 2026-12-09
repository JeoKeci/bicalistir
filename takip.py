"""0 TL 7/24 Haber & Duyuru Gözcüsü (Sıfır Harici Kütüphane).

Yalnızca Python standart kütüphanesiyle çalışır (pip install gerekmez).
GitHub Actions ücretsiz cron iş akışında (saatte bir) veya kendi bilgisayarınızda çalışır.
Yeni duyuru yakaladığında Telegram botu üzerinden anlık bildirim gönderir.

Kullanım:
  python takip.py --init             # Mevcut yazıları bildirim atmadan görüldü sayar (durum dosyası boşsa kendiliğinden)
  python takip.py                    # Normal kontrol: yeni yazı varsa Telegram'a atar
  python takip.py --demo             # En son gerçek yazıyı örnek çıktı (demo_haber.json) olarak yazar
"""
from __future__ import annotations

import argparse
import html
import json
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

KOK = Path(__file__).resolve().parent
USER_AGENT = "Mozilla/5.0 (compatible; SifirTLOtomasyon/1.0)"

# Anthropic /news sayfasındaki kategori/filtre yolları (makale değil)
ANTHROPIC_KATEGORI = {
    "/news/announcements",
    "/news/features",
    "/news/security",
    "/news/product",
    "/news/research",
    "/news/policy",
    "/news/company",
}


def indir(url: str, zaman_asimi: int = 15) -> str:
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=zaman_asimi) as resp:
        return resp.read().decode("utf-8", errors="replace")


def meta_cek(sayfa_url: str) -> tuple[str, str]:
    """Bir makale sayfasından <title> ve <meta description> alanlarını çeker."""
    try:
        icerik = indir(sayfa_url, zaman_asimi=12)
    except Exception:
        slug = sayfa_url.rstrip("/").split("/")[-1].replace("-", " ").title()
        return slug, ""

    baslik = ""
    for desen in (
        r'<meta[^>]+property=["\']og:title["\'][^>]+content=["\']([^"\']+)["\']',
        r'<meta[^>]+content=["\']([^"\']+)["\'][^>]+property=["\']og:title["\']',
        r"<title[^>]*>(.*?)</title>",
    ):
        m = re.search(desen, icerik, re.IGNORECASE | re.DOTALL)
        if m:
            baslik = html.unescape(re.sub(r"\s+", " ", m.group(1))).strip()
            break

    ozet = ""
    for desen in (
        r'<meta[^>]+name=["\']description["\'][^>]+content=["\']([^"\']+)["\']',
        r'<meta[^>]+content=["\']([^"\']+)["\'][^>]+name=["\']description["\']',
        r'<meta[^>]+property=["\']og:description["\'][^>]+content=["\']([^"\']+)["\']',
    ):
        m = re.search(desen, icerik, re.IGNORECASE | re.DOTALL)
        if m:
            ozet = html.unescape(re.sub(r"\s+", " ", m.group(1))).strip()
            break

    # Bazı siteler (ör. anthropic.com) meta açıklamaya her sayfada aynı genel cümleyi koyar; yazının gerçek başlığı ve
    # özeti sayfadaki schema.org (JSON-LD) verisinde durur. Varsa onu kullan.
    for blok in re.findall(r'<script[^>]+application/ld\+json[^>]*>(.*?)</script>', icerik, re.IGNORECASE | re.DOTALL):
        try:
            veri = json.loads(blok)
        except ValueError:
            continue
        for oge in veri if isinstance(veri, list) else [veri]:
            if isinstance(oge, dict) and oge.get("@type") in ("NewsArticle", "Article", "BlogPosting"):
                baslik = html.unescape(str(oge.get("headline") or baslik)).strip()
                ozet = html.unescape(str(oge.get("description") or ozet)).strip()
                break

    baslik = re.sub(r"\s*[\\|·-]\s*Anthropic\s*$", "", baslik).strip()
    if not baslik:
        baslik = sayfa_url.rstrip("/").split("/")[-1].replace("-", " ").title()
    return baslik, ozet


def tara_anthropic_news(url: str, maks: int = 10) -> list[dict]:
    """anthropic.com/news sayfasından son duyuru bağlantılarını çıkarır."""
    sayfa = indir(url)
    yollar = list(dict.fromkeys(re.findall(r'href="(/news/[a-z0-9-]+)"', sayfa)))
    makaleler = [y for y in yollar if y not in ANTHROPIC_KATEGORI][:maks]
    sonuc = []
    for yol in makaleler:
        tam_url = urllib.parse.urljoin("https://www.anthropic.com", yol)
        slug = yol.split("/")[-1].replace("-", " ").title()
        sonuc.append({"id": tam_url, "url": tam_url, "baslik": slug, "ozet": ""})
    return sonuc


def _metin(el: ET.Element | None) -> str:
    if el is None:
        return ""
    return html.unescape(" ".join("".join(el.itertext()).split())).strip()


def tara_rss(url: str, maks: int = 10) -> list[dict]:
    """Standart RSS 2.0 ve Atom akışlarını okur."""
    ham = indir(url)
    kok = ET.fromstring(ham)
    sonuc = []

    # RSS 2.0 (<item>)
    for item in kok.findall(".//item")[:maks]:
        baslik = _metin(item.find("title"))
        link = _metin(item.find("link"))
        ozet = re.sub(r"<[^>]+>", " ", _metin(item.find("description")))
        ozet = " ".join(ozet.split())[:320]
        uid = _metin(item.find("guid")) or link or baslik
        if link or baslik:
            sonuc.append({"id": uid, "url": link, "baslik": baslik, "ozet": ozet})

    if sonuc:
        return sonuc

    # Atom (<entry>)
    ns = "{http://www.w3.org/2005/Atom}"
    for entry in kok.findall(f".//{ns}entry")[:maks]:
        baslik = _metin(entry.find(f"{ns}title"))
        link_el = entry.find(f"{ns}link")
        link = link_el.attrib.get("href", "") if link_el is not None else ""
        ozet_el = entry.find(f"{ns}summary")
        if ozet_el is None:
            ozet_el = entry.find(f"{ns}content")
        ozet = re.sub(r"<[^>]+>", " ", _metin(ozet_el))
        ozet = " ".join(ozet.split())[:320]
        uid = _metin(entry.find(f"{ns}id")) or link or baslik
        if link or baslik:
            sonuc.append({"id": uid, "url": link, "baslik": baslik, "ozet": ozet})

    return sonuc


def telegram_gonder(token: str, chat_id: str, mesaj: str) -> bool:
    """Telegram Bot API ile mesaj gönderir (sırlar yalnızca ortam değişkeninden okunur)."""
    api_url = f"https://api.telegram.org/bot{token}/sendMessage"
    veri = urllib.parse.urlencode({
        "chat_id": chat_id,
        "text": mesaj,
        "parse_mode": "HTML",
        "disable_web_page_preview": "false",
    }).encode("utf-8")
    req = urllib.request.Request(api_url, data=veri, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=15) as r:
            return r.status == 200
    except urllib.error.URLError as e:
        print(f"[UYARI] Telegram gönderilemedi: {e}", file=sys.stderr)
        return False


def bildirim_metni(kaynak_ad: str, kayit: dict) -> str:
    baslik = html.escape(kayit["baslik"])
    kaynak = html.escape(kaynak_ad)
    ozet = html.escape(kayit.get("ozet") or "")
    url = html.escape(kayit["url"])
    satirlar = [
        f"<b>Yeni Duyuru · {kaynak}</b>",
        "",
        f"<b>{baslik}</b>",
    ]
    if ozet:
        satirlar += ["", ozet[:350]]
    satirlar += ["", url]
    return "\n".join(satirlar)


def main() -> int:
    ap = argparse.ArgumentParser(description="0 TL 7/24 Kaynak Gözcüsü")
    ap.add_argument("--kaynaklar", default=str(KOK / "sources.json"))
    ap.add_argument("--durum", default=str(KOK / "gorulenler.json"))
    ap.add_argument("--init", action="store_true", help="Mevcut tüm kayıtları bildirim atmadan görüldü işaretle")
    ap.add_argument("--demo", action="store_true", help="En güncel gerçek kaydı simüle et ve JSON olarak kaydet")
    ap.add_argument("--cikti", default="", help="Yeni/demo kaydın yazılacağı JSON dosyası")
    ap.add_argument("--telegram", action="store_true", help="Demo modunda da Telegram göndermeyi dene")
    args = ap.parse_args()

    t0 = time.perf_counter()
    kaynaklar = json.loads(Path(args.kaynaklar).read_text(encoding="utf-8")).get("kaynaklar", [])
    durum_yolu = Path(args.durum)
    gorulenler: dict[str, list[str]] = (
        json.loads(durum_yolu.read_text(encoding="utf-8")) if durum_yolu.exists() else {}
    )

    # İlk çalıştırma (durum dosyası boş): mevcut yazılar bildirim atılmadan görüldü sayılır, Telegram'a toplu mesaj gitmez.
    if not gorulenler and not args.demo and not args.init:
        args.init = True
        print("[BİLGİ] İlk çalıştırma: mevcut yazılar görüldü olarak işaretleniyor, bildirim gönderilmeyecek.")

    token = os.environ.get("TELEGRAM_BOT_TOKEN", "").strip()
    chat_id = os.environ.get("TELEGRAM_CHAT_ID", "").strip()

    yeniler = []
    toplam_taranan = 0

    for k in kaynaklar:
        ad = k["ad"]
        tur = k["tur"]
        url = k["url"]
        maks = int(k.get("maks", 10))
        try:
            kayitlar = tara_anthropic_news(url, maks) if tur == "anthropic_news" else tara_rss(url, maks)
        except Exception as e:
            print(f"[HATA] {ad} taranamadı: {e}", file=sys.stderr)
            continue

        toplam_taranan += len(kayitlar)
        eski_set = set(gorulenler.get(ad, []))

        if args.demo:
            if kayitlar and not yeniler:
                secilen = dict(kayitlar[0])
                if tur == "anthropic_news":
                    secilen["baslik"], secilen["ozet"] = meta_cek(secilen["url"])
                secilen["kaynak"] = ad
                secilen["yakalanma_utc"] = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
                yeniler.append(secilen)
            continue

        for kayit in kayitlar:
            if kayit["id"] not in eski_set:
                if not args.init:
                    if tur == "anthropic_news":
                        kayit["baslik"], kayit["ozet"] = meta_cek(kayit["url"])
                    kayit["kaynak"] = ad
                    kayit["yakalanma_utc"] = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
                    yeniler.append(kayit)
                eski_set.add(kayit["id"])

        if not args.demo:
            # Son 200 kimliği tut (dosya şişmesin)
            gorulenler[ad] = sorted(eski_set)[-200:]

    if not args.demo:
        durum_yolu.write_text(json.dumps(gorulenler, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    gonderilen = 0
    for y in yeniler:
        metin = bildirim_metni(y["kaynak"], y)
        if token and chat_id and (not args.demo or args.telegram):
            if telegram_gonder(token, chat_id, metin):
                gonderilen += 1
        print(f"\n--- YENİ DUYURU ({y['kaynak']}) ---")
        print(f"Başlık: {y['baslik']}")
        if y.get("ozet"):
            print(f"Özet  : {y['ozet'][:220]}")
        print(f"Link  : {y['url']}")

    if args.cikti and yeniler:
        Path(args.cikti).write_text(
            json.dumps(yeniler[0], ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )

    sure = time.perf_counter() - t0
    print(f"\n[ÖZET] Taranan kaynak: {len(kaynaklar)} | Öğe: {toplam_taranan} | Yeni: {len(yeniler)} | Telegram: {gonderilen} | Süre: {sure:.2f} sn")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
