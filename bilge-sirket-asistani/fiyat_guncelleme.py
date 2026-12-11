"""Belge güncelleme denemesi (11 Aralık 2026): fiyat listesinde bir fiyat değişir, asistan modeli yeniden eğitmeden
yeni fiyatı söyler.

Akış: soru sorulur (eski fiyat), Excel'deki tek fiyat hücresi değiştirilir, BİLGE yalnız değişen belgeyi yeniden tarar,
aynı soru yeniden sorulur (yeni fiyat). Deneme bitince Excel eski haline döner (cevap anahtarı 1.240 TL'ye göre).
Kullanım (clone-venv): python fiyat_guncelleme.py [--yavas] [--bekle 6] [--bitti dosya]
"""
import re
import shutil
import sys
import time
import zipfile
from collections import Counter

import rag_arama as R
import rag_cevap as RC

C = R.C
DOSYA = R.BELGE / "Yedek Parça Fiyat Listesi 2026.xlsx"
YEDEK = R.HERE / ".fiyat_listesi_yedek.xlsx"   # belge klasörünün dışında, okunmasın
KOD, AD, ESKI, YENI = "YP-HF-500", "Hidrolik filtre", 1240, 1390
SORU = "YP-HF-500 hidrolik filtre kaç lira?"


def tl(x):
    return f"{x:,}".replace(",", ".") + " TL"


def fiyat_yaz(yol, kod, eski, yeni):
    """Excel dosyasında kodun satırındaki fiyat hücresini değiştir; başka hiçbir şeye dokunma."""
    with zipfile.ZipFile(yol) as z:
        girdiler = [(i, z.read(i.filename)) for i in z.infolist()]
    degisti = False
    for n, (bilgi, veri) in enumerate(girdiler):
        if bilgi.filename == "xl/worksheets/sheet1.xml":
            xml = veri.decode("utf-8")
            satir = re.search(r"<row[^>]*>(?:(?!</row>).)*?" + re.escape(kod) + r".*?</row>", xml, re.S).group(0)
            yeni_satir = satir.replace(f"<v>{eski}</v>", f"<v>{yeni}</v>", 1)
            degisti = yeni_satir != satir
            girdiler[n] = (bilgi, xml.replace(satir, yeni_satir).encode("utf-8"))
    if not degisti:
        raise SystemExit(f"{kod} satırında {eski} bulunamadı")
    gecici = yol.with_name(yol.stem + ".yaziliyor")
    with zipfile.ZipFile(gecici, "w", zipfile.ZIP_DEFLATED) as z:
        for bilgi, veri in girdiler:
            z.writestr(bilgi, veri)
    gecici.replace(yol)


def main():
    import torch
    from sentence_transformers import SentenceTransformer

    R.yaz(f"\n{C['b']}{C['m']}  Belge güncelleme: modeli yeniden eğitmeden yeni fiyat{C['x']}\n", 0.8)
    if "--bekle" in sys.argv:
        time.sleep(float(sys.argv[sys.argv.index("--bekle") + 1]))
    shutil.copy2(DOSYA, YEDEK)
    sunucu = None
    try:
        R.yaz(f"{C['b']}[1/4] Belgeler okunuyor ve BİLGE ile taranıyor{C['x']}", 0.3)
        parcalar = R.belgeleri_oku()
        t0 = time.time()
        model = SentenceTransformer(str(R.MODEL), trust_remote_code=True, device="cuda",
                                    model_kwargs={"dtype": torch.float16})
        emb = model.encode_document([f"{x['baslik']}\n{x['metin']}" for x in parcalar], batch_size=8,
                                    convert_to_tensor=True, normalize_embeddings=True).float().cpu()
        model.to("cpu").float()     # ekran kartı sohbet modeline kalsın
        torch.cuda.empty_cache()
        R.yaz(f"   {C['d']}{len(parcalar)} parça, {RC.sn(time.time() - t0)} sn{C['x']}\n", 0.5)

        R.yaz(f"{C['b']}[2/4] {RC.UZUN_AD} yükleniyor{C['x']} (llama.cpp, ekran kartında, yalnız bu bilgisayarda)")
        t0 = time.time()
        sunucu = RC.sunucu_baslat()
        R.yaz(f"   {C['d']}{RC.sn(time.time() - t0)} sn{C['x']}\n", 0.5)

        def sor(parcalar, emb):
            sys.stdout.write(f"{C['b']}{C['s']}Soru:{C['x']} ")
            RC.yazarak(f"{C['b']}{SORU}{C['x']}")
            t0 = time.time()
            q = model.encode_query([SORU], device="cpu", convert_to_tensor=True, normalize_embeddings=True)
            puan = (q.float() @ emb.T)[0]
            sira = puan.argsort(descending=True)[:RC.PARCA_SAYISI].tolist()
            ilk = parcalar[sira[0]]
            R.yaz(f"   {C['d']}BİLGE'nin bulduğu: {ilk['kaynak']} (%{float(puan[sira[0]]) * 100:.0f}, "
                  f"{RC.sn(time.time() - t0)} sn){C['x']}", 0.2)
            R.yaz(f"   {C['d']}\"{ilk['metin']}\"{C['x']}", 0.4)
            belgeler = Counter(parcalar[j]["kaynak"] for j in sira)
            R.yaz(f"   {C['d']}Modele giden {len(sira)} parça: "
                  + ", ".join(f"{k} ({v})" for k, v in belgeler.most_common()) + C["x"], 0.3)
            RC.cevapla(SORU, [parcalar[j] for j in sira])

        R.yaz(f"{C['b']}[3/4] Güncellemeden önce{C['x']}\n", 0.5)
        sor(parcalar, emb)
        if R.YAVAS:
            time.sleep(2)

        R.yaz(f"{C['b']}[4/4] Fiyat listesi güncelleniyor{C['x']}", 0.6)
        fiyat_yaz(DOSYA, KOD, ESKI, YENI)
        R.yaz(f"   {DOSYA.name}, {KOD} {AD}: eski fiyat {tl(ESKI)}, yeni fiyat {C['b']}{C['y']}{tl(YENI)}{C['x']} "
              f"{C['d']}(dosya kaydedildi {time.strftime('%H:%M:%S')}){C['x']}", 1.2)
        t0 = time.time()
        yeni = R.xlsx_oku(DOSYA)
        kalan = [i for i, x in enumerate(parcalar) if x["kaynak"] != DOSYA.name]
        yeni_emb = model.encode_document([f"{x['baslik']}\n{x['metin']}" for x in yeni], device="cpu", batch_size=8,
                                         convert_to_tensor=True, normalize_embeddings=True).float()
        parcalar = [parcalar[i] for i in kalan] + yeni
        emb = torch.cat([emb[kalan], yeni_emb])
        R.yaz(f"   {C['d']}BİLGE yalnız değişen belgeyi yeniden taradı: {len(yeni)} parça, {RC.sn(time.time() - t0)} sn. "
              f"{RC.KISA_AD} aynı model, yeniden eğitim yok.{C['x']}\n", 1.2)

        R.yaz(f"{C['b']}Aynı soru, güncellemeden sonra{C['x']}\n", 0.5)
        sor(parcalar, emb)
        if R.YAVAS:
            time.sleep(5)
    finally:
        if sunucu:
            sunucu.terminate()
        shutil.copy2(YEDEK, DOSYA)     # cevap anahtarı eski fiyata göre: dosya eski haline döner
        YEDEK.unlink(missing_ok=True)
    if "--bitti" in sys.argv:
        from pathlib import Path
        Path(sys.argv[sys.argv.index("--bitti") + 1]).write_text("bitti", encoding="utf-8")


if __name__ == "__main__":
    main()
