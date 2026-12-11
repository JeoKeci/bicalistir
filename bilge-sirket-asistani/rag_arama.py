"""BİLGE ile şirket belgelerinde arama (RAG'in "bulan" yarısı), internetsiz. Ekran kaydı için okunaklı çıktı verir.

Belgeler: "Şirket Belgeleri" klasörü (PDF, Word, Excel). Model: Bilge-embedding-1B (yerel klasörden, internet kapalı).
Sorular: sorular.md'deki 8 test sorusu. Her soru için en yakın 3 parça, benzerlik puanı ve kaynak belge gösterilir.
Kullanım (clone-venv): python rag_arama.py [--yavas] [--soru "kendi sorun"]
"""
import os
import re
import sys
import time
import zipfile
from pathlib import Path
from xml.etree import ElementTree as ET

# Modelin kendi kodu transformers 4.57'ye bağlı (modelin sayfası da 4.57.1 / sentence-transformers 5.0.0 diyor).
# clone-venv'deki 5.2'yi bozmamak için test edilen sürümler ayrı klasörde; torch ve geri kalanı clone-venv'den gelir.
sys.path.insert(0, r"C:/araclar/bilge-paketler")
os.environ["HF_HUB_OFFLINE"] = "1"          # internet yok: model yalnız yerel klasörden
os.environ["TRANSFORMERS_OFFLINE"] = "1"
sys.stdout.reconfigure(encoding="utf-8")
os.system("")                               # Windows konsolunda renkleri aç

HERE = Path(__file__).resolve().parent
BELGE = HERE / "Şirket Belgeleri"
MODEL = Path(r"C:/araclar/models/bilge-embedding-1b")
YAVAS = "--yavas" in sys.argv
ESIK = 0.40   # bu benzerliğin altındaki en iyi eşleşme "belgelerde yok" sayılır

C = {"b": "\033[1m", "d": "\033[2m", "y": "\033[92m", "s": "\033[93m", "k": "\033[91m", "m": "\033[96m", "x": "\033[0m"}

SORULAR = [
    ("Ahmet izinde. VPN'e bağlanamıyorum, sunucu adresi ve port neydi?", "Bilgi İşlem"),
    ("4 yıldır çalışıyorum. Kaç gün yıllık iznim var, ne kadar önceden istemeliyim?", "Personel"),
    ("Müşteri 10 gün önce aldığı filtreyi iade etmek istiyor, ambalajı açılmamış. Ne yapmalıyım?", "İade"),
    ("BÇ-500 ekranında E-12 alarmı çıktı, ne yapayım?", "BÇ-500"),
    ("Ankara'ya müşteri ziyaretine gidiyorum. Otel ve günlük harcama için ne kadar hakkım var?", "Personel"),
    ("Satış Müdürü Ahmet Yılmaz izinde. Satışla ilgili kime ulaşmalıyım?", "Telefon Rehberi"),
    ("BÇ-500'ün hidrolik yağı ne zaman değişir, hangi parçalar lazım?", "BÇ-500"),
    ("Şirketin bu yılki cirosu ne kadar?", None),
]


def yaz(s="", bekle=0.0):
    print(s, flush=True)
    if YAVAS and bekle:
        time.sleep(bekle)


# ------------------------------------------------------------------ belgeleri okuma
BASLIK = re.compile(r"^(\d+(?:\.\d+)?)\.?\s+([A-ZÇĞİÖŞÜ].{2,70})$")
# sayfa alt bilgisi; PDF'te sayfa geçişinde tablonun ilk satırı bununla aynı satıra yapışabiliyor
ALT_BILGI = re.compile(r"(?:Bi' Çalıştır Makine Sanayi ve Ticaret A\.Ş\.\s*)?Bu belge kurgusal bir örnektir[^.]*\.")


def bol(metin, kaynak, ayrac=" "):
    """Başlıklara göre parçala; çok uzun bölümleri ~700 harfte böl. PDF'te satırlar korunur (ayrac="\\n")."""
    parcalar, baslik, govde = [], "", []

    def kapat():
        t = ayrac.join(govde).strip()
        while t:
            k = len(t)
            if k > 700:   # satır ya da cümle sonunda böl, kelimeyi ortadan kesme
                k = max(t.rfind("\n", 0, 700), t.rfind(". ", 0, 700) + 1)
                k = k if k > 300 else 700
            parca, t = t[:k].strip(), t[k:].strip()
            parcalar.append({"kaynak": kaynak, "baslik": baslik, "metin": parca})
    for satir in metin.splitlines():
        # alt bilgiyi satırla birlikte atınca ona yapışan tablo satırı da gidiyordu ("Şehir içi yemek ... 450 TL");
        # artık yalnız alt bilgi cümlesi silinir, kalan metin tutulur
        satir = ALT_BILGI.sub("", satir).strip()
        if not satir or satir.startswith("Kurum içi belge"):
            continue
        m = BASLIK.match(satir)
        if m:
            kapat()
            baslik, govde = f"{m.group(1)} {m.group(2)}", []
        else:
            govde.append(satir)
    kapat()
    return parcalar


def pdf_oku(p):
    """Sayfa düzenini koruyarak oku: düz okumada tablo satırları birbirine yapışıyordu (bakım tablosunda yağ ve filtre
    satırları karışıyordu). Şimdi her tablo satırı ayrı satırda kalır, sütunlar ' | ' ile ayrılır."""
    from pypdf import PdfReader
    satirlar = []
    for sayfa in PdfReader(str(p)).pages:
        for satir in (sayfa.extract_text(extraction_mode="layout") or "").splitlines():
            satir = re.sub(r"\s{3,}", " | ", satir.strip())
            if satir:
                satirlar.append(satir)
    return bol("\n".join(satirlar), p.name, ayrac="\n")


def docx_oku(p):
    ns = {"w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main"}
    kok = ET.fromstring(zipfile.ZipFile(p).read("word/document.xml"))
    satirlar = []
    for el in kok.find("w:body", ns):
        if el.tag.endswith("}p"):
            stil = el.find("w:pPr/w:pStyle", ns)
            t = "".join(x.text or "" for x in el.iter("{%s}t" % ns["w"])).strip()
            if t:
                satirlar.append(t)
        elif el.tag.endswith("}tbl"):
            for tr in el.iter("{%s}tr" % ns["w"]):
                hucre = ["".join(x.text or "" for x in tc.iter("{%s}t" % ns["w"])) for tc in tr.iter("{%s}tc" % ns["w"])]
                satirlar.append(": ".join(hucre) if len(hucre) == 2 else " | ".join(hucre))
    return bol("\n".join(satirlar), p.name)


def xlsx_oku(p):
    ns = {"s": "http://schemas.openxmlformats.org/spreadsheetml/2006/main"}
    kok = ET.fromstring(zipfile.ZipFile(p).read("xl/worksheets/sheet1.xml"))
    satirlar = []
    for row in kok.iter("{%s}row" % ns["s"]):
        hucreler = []
        for c in row.findall("s:c", ns):
            t = c.find("s:is/s:t", ns)
            v = c.find("s:v", ns)
            hucreler.append(t.text if t is not None else (v.text if v is not None else ""))
        satirlar.append(hucreler)
    baslik = satirlar[0][0] if satirlar else p.stem
    basliklar = next(r for r in satirlar if len(r) > 3)
    parcalar = []
    for r in satirlar[satirlar.index(basliklar) + 1:]:
        metin = "; ".join(f"{h}: {v}" for h, v in zip(basliklar, r) if v)
        parcalar.append({"kaynak": p.name, "baslik": baslik, "metin": metin})
    return parcalar


def belgeleri_oku():
    tum = []
    okuyucu = {".pdf": pdf_oku, ".docx": docx_oku, ".xlsx": xlsx_oku}
    for p in sorted(BELGE.iterdir()):
        if p.suffix.lower() in okuyucu:
            parcalar = okuyucu[p.suffix.lower()](p)
            tum += parcalar
            yaz(f"   {p.name:<42} {C['d']}{len(parcalar):>3} parça{C['x']}", 0.35)
    return tum


# ------------------------------------------------------------------ ana akış
def main():
    import torch
    from sentence_transformers import SentenceTransformer

    yaz(f"\n{C['b']}{C['m']}  BİLGE ile şirket belgelerinde arama  (internet kapalı){C['x']}\n", 0.8)
    if "--bekle" in sys.argv:   # ekran kaydı başlayana kadar başlık ekranda kalsın
        time.sleep(float(sys.argv[sys.argv.index("--bekle") + 1]))
    yaz(f"{C['b']}[1/3] Belgeler okunuyor:{C['x']} {BELGE.name}", 0.5)
    parcalar = belgeleri_oku()
    yaz(f"   {C['b']}Toplam {len({x['kaynak'] for x in parcalar})} belge, {len(parcalar)} parça{C['x']}\n", 0.8)

    cihaz = "cuda" if torch.cuda.is_available() else "cpu"
    ad = torch.cuda.get_device_name(0) if cihaz == "cuda" else "işlemci"
    yaz(f"{C['b']}[2/3] BİLGE modeli yükleniyor:{C['x']} Bilge-embedding-1B, 1,3 milyar parametre ({ad})")
    t0 = time.time()
    model = SentenceTransformer(str(MODEL), trust_remote_code=True, device=cihaz,
                                model_kwargs={"dtype": torch.float16 if cihaz == "cuda" else torch.float32})
    yaz(f"   {C['d']}{time.time() - t0:.1f} sn{C['x']}\n", 0.5)

    yaz(f"{C['b']}[3/3] Belgeler anlam parmak izine çevriliyor{C['x']}")
    t0 = time.time()
    belge_emb = model.encode_document([f"{x['baslik']}\n{x['metin']}" for x in parcalar], batch_size=8,
                                      convert_to_tensor=True, normalize_embeddings=True)
    yaz(f"   {C['d']}{len(parcalar)} parça, {time.time() - t0:.1f} sn, her parça {belge_emb.shape[1]} sayı{C['x']}\n", 1.0)

    sorular = SORULAR
    if "--soru" in sys.argv:
        sorular = [(sys.argv[sys.argv.index("--soru") + 1], None)]
    dogru = 0
    for i, (soru, beklenen) in enumerate(sorular, 1):
        yaz(f"{C['b']}{C['s']}Soru {i}:{C['x']} {C['b']}{soru}{C['x']}", 0.6)
        t0 = time.time()
        q = model.encode_query([soru], convert_to_tensor=True, normalize_embeddings=True)
        puan = (q @ belge_emb.T)[0].float().cpu()
        sira = puan.argsort(descending=True)[:3].tolist()
        sure = (time.time() - t0) * 1000
        en_iyi = float(puan[sira[0]])
        for k, j in enumerate(sira, 1):
            x = parcalar[j]
            renk = C["y"] if k == 1 else C["d"]
            metin = x["metin"][:150] + ("..." if len(x["metin"]) > 150 else "")
            yaz(f"   {renk}{k}. %{float(puan[j]) * 100:.0f}  {x['kaynak']}  >  {x['baslik']}{C['x']}")
            if k == 1:
                yaz(f"      {C['d']}\"{metin}\"{C['x']}")
        if beklenen is None:
            durum = (f"{C['y']}belgelerde yok (en iyi eşleşme %{en_iyi * 100:.0f}, eşik %{ESIK * 100:.0f}){C['x']}"
                     if en_iyi < ESIK else f"{C['k']}eşik üstünde bir parça buldu, cevap uydurma riski{C['x']}")
            if en_iyi < ESIK:
                dogru += 1
        else:
            ok = beklenen.lower() in parcalar[sira[0]]["kaynak"].lower()
            dogru += ok
            durum = f"{C['y']}doğru belge{C['x']}" if ok else f"{C['k']}yanlış belge (beklenen: {beklenen}){C['x']}"
        yaz(f"   {durum}  {C['d']}{sure:.0f} ms{C['x']}\n", 1.6)
    if len(sorular) > 1:
        yaz(f"{C['b']}{C['m']}Sonuç: {dogru}/{len(sorular)} soruda doğru kaynak, internet kullanılmadı.{C['x']}\n")
    if YAVAS:
        time.sleep(6)
    if "--bitti" in sys.argv:
        Path(sys.argv[sys.argv.index("--bitti") + 1]).write_text("bitti", encoding="utf-8")


if __name__ == "__main__":
    main()
