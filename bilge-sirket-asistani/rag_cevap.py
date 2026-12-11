"""İnternetsiz şirket asistanı: BİLGE bulur, küçük bir sohbet modeli cevap yazar (RAG'in iki yarısı). Ekran kaydı için okunaklı.

Bulan: Bilge-embedding-1B (rag_arama.py ile aynı belge okuma ve parçalama).
Yazan: Qwen3-4B ya da Gemma 3 4B (Q4_K_M), llama.cpp sunucusuyla (Vulkan, ekran kartında), yalnız 127.0.0.1 üzerinde;
internet kullanılmaz.
Ekran kartı 6 GB: BİLGE belgeleri ekran kartında tarar, sonra işlemciye geçer, kart sohbet modeline kalır.
Belgelerde yeterince yakın parça yoksa (en iyi benzerlik eşiğin altındaysa) model çağrılmaz, "belgelerde yok" denir.
Kullanım (clone-venv):
  python rag_cevap.py [--model qwen|gemma] [--yavas] [--bekle 6] [--bitti dosya]    # sorular.md'deki 8 soru
  python rag_cevap.py --soru "kendi sorun"
  python rag_cevap.py --canli                                   # soruları klavyeden yaz, boş satır bitirir
"""
import json
import os
import subprocess
import sys
import time
import urllib.error
import urllib.request
from collections import Counter
from pathlib import Path

import rag_arama as R   # belge okuma, parçalama, renkler (ayrıca transformers 4.57 yolunu ekler)

sys.path.insert(0, str(R.HERE / "ince_ayar"))
from istem import BASLA, BITIR, SISTEM as BILGE_SISTEM, istem as bilge_istem, kaynaklari_ayir   # noqa: E402
# Deneme için sistem cümlesine ek (eğitimdeki sistem cümlesi değişmeden kalır; ek yalnız sonuna eklenir)
BILGE_SISTEM_EK = os.environ.get("BILGE_SISTEM_EK", "").strip()

# BİLGE'nin Türkçe ön ayırıcısı llama.cpp'ye 11 Aralık'ta eklendi; destekli sürüm LLAMA_SERVER ile verilebilir.
LLAMA = Path(os.environ.get("LLAMA_SERVER", r"C:/araclar/llama-cpp-b13171-vulkan/llama-server.exe"))
MODELLER = {   # ad: (kısa ad, ekranda görünen ad, dosya)
    "qwen": ("Qwen", "Qwen3-4B", Path(r"C:/araclar/models/qwen3-4b-gguf/Qwen3-4B-Q4_K_M.gguf")),
    # D: diski dolu olduğu için Gemma C: diskinde
    "gemma": ("Gemma", "Gemma 3 4B", Path(r"C:/araclar/models/gemma-3-4b-gguf/gemma-3-4b-it-Q4_K_M.gguf")),
    # BİLGE 9B temel modeli + bizim ince ayarımız (ince_ayar/egit.py). IQ4_XS (5,04 GB) 6 GB karta sığıyor ve 5/8;
    # Q3_K_M 4/8 (11 Aralık). '-llamabpe' kopyası: b13171 'bilge' ön ayırıcısını tanımadığı için (gguf_on_ayirici.py);
    # destekli llama.cpp gelince özgün dosya kullanılır.
    "bilge": ("BİLGE", "BİLGE asistan 9B", Path(os.environ.get("BILGE_GGUF",
              r"C:/araclar/models/bicalistir-asistan-9b/20261211-170329/bicalistir-asistan-9b-IQ4_XS-llamabpe.gguf"))),
}
# Açgözlü, tekrar cezası YOK: ceza belgeden aynen aktarılması gereken kelimeleri, kodları ve <|im_end|>'i cezalandırıyor
# (bulut sınavında 1.1 ile "BÇ-500" "Bç50" oldu, model durmadı; 11 Aralık dersi).
BILGE_AYAR = {"temperature": 0, "repeat_penalty": 1.0, "n_predict": 500}
MODEL_ADI = sys.argv[sys.argv.index("--model") + 1] if "--model" in sys.argv else "gemma"   # ölçümde Gemma önde
KISA_AD, UZUN_AD, MODEL_YOLU = MODELLER[MODEL_ADI]
PORT = 8090
LOG = R.HERE / "llama_sunucu.log"
C = R.C
YAVAS = "--yavas" in sys.argv
CANLI = "--canli" in sys.argv
# Qwen3'ün düşünme modu: cevaptan önce kendi içinde akıl yürütür (hesaplı sorularda işe yarar). Gemma 3'te yok.
DUSUN = "--dusun" in sys.argv and MODEL_ADI == "qwen"
GOSTER = "--dusunceyi-goster" in sys.argv   # düşünce metnini (çoğunlukla İngilizce) ekranda soluk yazdır; yoksa yalnız sayaç
DUSUNCE_DOSYASI = R.HERE / "qwen_dusunceler.txt"   # her sorunun düşünce metni, kurguda kullanmak için
PARCA_SAYISI = 4   # modele giden en yakın parça sayısı (olcum.py: Gemma'da 4 parça 7/8, 6 parça 6/8)
# Qwen3'ün önerdiği ayarlar düşünürken 0.6 / 0.95. Düşünmeden rastgelelik sıfır: her seferinde aynı cevap,
# kayıttaki cevaplar olcum.py'deki skor tablosuyla birebir aynı olur.
AYAR_DUSUNEREK = {"temperature": 0.6, "top_p": 0.95, "top_k": 20, "max_tokens": 2500}
AYAR_DUSUNMEDEN = {"temperature": 0, "max_tokens": 500}

# sorular.md'deki 8 soru; 7. soru burada tam hali (iki belgeyi birleştirip hesap ister)
SORULAR = [s if not s.startswith("BÇ-500'ün hidrolik") else
           "BÇ-500'ün hidrolik yağı ne zaman değişir, hangi parçalar lazım ve kaça mal olur?" for s, _ in R.SORULAR]

SISTEM = ("Sen Bi' Çalıştır Makine Sanayi ve Ticaret A.Ş. çalışanlarına yardım eden şirket içi asistansın. "
          "Yalnızca sana verilen belge parçalarına dayanarak doğru Türkçe cevap ver. "
          "Soruyla ilgili belgede geçen koşulları, süreleri, ücretleri, form kodlarını ve dahili numaraları da ekle. "
          "Sayıları, kodları ve adları belgedeki gibi yaz. "
          "Tutarlarda nokta binlik ayırıcıdır (2.850 TL iki bin sekiz yüz elli liradır); hesap gerekiyorsa işlemi göster. "
          "Belgelerde olmayan bir şeyi uydurma. "
          "Soruyu tekrar etme, doğrudan cevapla. Bir çalışana konuşur gibi kısa ve düzgün cümleler kur. "
          "Düz metin yaz: yıldız (*) ya da kare (#) gibi biçim işaretleri kullanma. "
          "Cevabın sonuna ayrı bir satırda 'Kaynak:' yazıp kullandığın belgelerin adını ve bölümünü ekle.")


def sn(x):
    return f"{x:.1f}".replace(".", ",")


def yildiz_temizle(s):
    """Kalın yazı işaretlerini (**) at; parça '*' ile bitiyorsa o yıldızları sonraki parçaya sakla."""
    k = len(s) - len(s.rstrip("*"))
    bekleyen, s = (s[-k:], s[:-k]) if k else ("", s)
    return s.replace("**", ""), bekleyen


def yazarak(s, hiz=0.03):
    """--yavas'ta soruyu klavyeden yazılıyormuş gibi harf harf göster."""
    if not YAVAS:
        print(s, flush=True)
        return
    for ch in s:
        sys.stdout.write(ch)
        sys.stdout.flush()
        time.sleep(hiz)
    print(flush=True)


def sunucu_baslat():
    log = open(LOG, "w", encoding="utf-8")
    arg = [str(LLAMA), "-m", str(MODEL_YOLU), "--host", "127.0.0.1", "--port", str(PORT), "-ngl", "99", "--no-webui"]
    # BİLGE: kendi istem biçimimizi /completion ile veriyoruz, sohbet şablonu gerekmez. BİLGE'nin Türkçe sözlüğü az parça
    # harcıyor: 4 parçalı istem 340 ile 490 kelime parçası (Gemma'da 800); istem ve cevap 2048'e sığar, bellek az gider.
    arg += (["-c", "2048"] + os.environ.get("BILGE_EK", "").split()) if MODEL_ADI == "bilge" else ["-c", "6144", "--jinja"]
    p = subprocess.Popen(arg, stdout=log, stderr=subprocess.STDOUT, creationflags=subprocess.CREATE_NO_WINDOW)
    for _ in range(240):
        try:
            with urllib.request.urlopen(f"http://127.0.0.1:{PORT}/health", timeout=2) as r:
                if r.status == 200:
                    return p
        except Exception:
            pass
        if p.poll() is not None:
            raise SystemExit(f"llama.cpp sunucusu açılamadı, ayrıntı: {LOG}")
        time.sleep(0.5)
    p.kill()
    raise SystemExit(f"llama.cpp sunucusu zamanında hazır olmadı, ayrıntı: {LOG}")


_BOS = None


def bilge_istemi(soru, parcalar):
    """BİLGE asistanın istemi (eğitimdeki biçim). Sunucu başlangıç parçasını (<|im_start|>) kendisi ekliyorsa
    metindeki ilk <|im_start|> atılır; eğitimde dizinin başında tek bir başlangıç parçası vardı."""
    global _BOS
    if _BOS is None:
        req = urllib.request.Request(f"http://127.0.0.1:{PORT}/tokenize", headers={"Content-Type": "application/json"},
                                     data=json.dumps({"content": "a", "add_special": True}).encode("utf-8"))
        with urllib.request.urlopen(req, timeout=10) as r:
            ids = json.load(r).get("tokens") or []
        _BOS = bool(ids) and ids[0] == 0
    sistem = f"{BILGE_SISTEM} {BILGE_SISTEM_EK}" if BILGE_SISTEM_EK else BILGE_SISTEM
    metin = bilge_istem(soru, [f"Belge: {x['kaynak']}, Bölüm: {x['baslik']}\n{x['metin']}" for x in parcalar], sistem)
    return metin[len(BASLA):] if _BOS else metin


def kaynak_satiri(nolar, parcalar):
    """Modelin yazdığı [n] numaralarını belge ve bölüm adına çevirir."""
    adlar = []
    for n in nolar:
        if 1 <= n <= len(parcalar):
            ad = f"{parcalar[n - 1]['kaynak']}, Bölüm: {parcalar[n - 1]['baslik']}"
            if ad not in adlar:
                adlar.append(ad)
    return ("Kaynak: " + "; ".join(adlar)) if adlar else ""


def gorunen(metin):
    """Akış sırasında ekrana yazılacak kısım: "Kaynak: [n]" satırı (ve yarım gelmiş başı) saklanır."""
    i = metin.find("\nKaynak:")
    if i >= 0:
        return metin[:i]
    if "Kaynak:".startswith(metin.lstrip()[:7]) and metin.strip():
        return ""
    for k in range(min(len(metin), 8), 0, -1):
        if "\nKaynak:".startswith(metin[-k:]):
            return metin[:-k]
    return metin


def bilge_tamamla(istem_metni, akis=False):
    """BİLGE asistana /completion ile sorar. akis=True: kelime parçaları ekrana yazılırken akar."""
    govde = {"prompt": istem_metni, "stream": akis, "cache_prompt": False, "stop": [BITIR], **BILGE_AYAR}
    req = urllib.request.Request(f"http://127.0.0.1:{PORT}/completion", data=json.dumps(govde).encode("utf-8"),
                                 headers={"Content-Type": "application/json"})
    t0, ilk, n, metin, yazilan = time.time(), None, 0, "", 0
    with urllib.request.urlopen(req, timeout=900) as r:
        if not akis:
            d = json.load(r)
            return d.get("content", ""), time.time() - t0, d.get("tokens_predicted", 0)
        sys.stdout.write(f"   {C['y']}")
        for satir in r:
            satir = satir.decode("utf-8").strip()
            if not satir.startswith("data: "):
                continue
            parca = json.loads(satir[6:]).get("content") or ""
            if not parca:
                continue
            ilk = ilk or time.time()
            n += 1
            metin += parca
            g = gorunen(metin).lstrip()
            if len(g) > yazilan:
                sys.stdout.write(g[yazilan:].replace("\n", "\n   "))
                sys.stdout.flush()
                yazilan = len(g)
    return metin, time.time() - t0, n / max(0.01, time.time() - (ilk or t0))


def cevapla_bilge(soru, parcalar):
    try:
        metin, sure, hiz = bilge_tamamla(bilge_istemi(soru, parcalar), akis=True)
    except urllib.error.HTTPError as e:
        print(f"{C['x']}\n   {C['k']}Sunucu hatası {e.code}: {e.read().decode('utf-8', 'replace')[:300]}{C['x']}\n")
        return ""
    cevap, nolar = kaynaklari_ayir(metin)
    kaynak = kaynak_satiri(nolar, parcalar)
    print(f"{C['x']}" + (f"\n\n   {C['y']}{kaynak}{C['x']}" if kaynak else ""))
    print(f"   {C['d']}{sn(sure)} sn, saniyede ~{hiz:.0f} kelime parçası{C['x']}\n", flush=True)
    return cevap + (f"\n{kaynak}" if kaynak else "")


def mesajlar(soru, parcalar):
    # numarasız başlık: küçük modeller "[1] > 3.1" gibi numaraları kaynak diye kopyalıyordu
    baglam = "\n\n".join(f"Belge: {x['kaynak']}, Bölüm: {x['baslik']}\n{x['metin']}" for x in parcalar)
    return [{"role": "system", "content": SISTEM},
            {"role": "user", "content": f"Belge parçaları:\n\n{baglam}\n\nSoru: {soru}"}]


def cevapla(soru, parcalar):
    if MODEL_ADI == "bilge":   # fiyat_guncelleme.py gibi başka betikler de bu işlevi çağırıyor
        return cevapla_bilge(soru, parcalar)
    # cache_prompt kapalı: önceki sorudan kalan önbellek küçük sayısal farklarla cevabı değiştirebiliyordu;
    # kapalıyken aynı soru her seferinde aynı cevabı verir (kayıt = olcum.py tablosu)
    govde = {"messages": mesajlar(soru, parcalar), "stream": True, "cache_prompt": False,
             "chat_template_kwargs": {"enable_thinking": DUSUN}}
    govde.update(AYAR_DUSUNEREK if DUSUN else AYAR_DUSUNMEDEN)
    req = urllib.request.Request(f"http://127.0.0.1:{PORT}/v1/chat/completions", data=json.dumps(govde).encode("utf-8"),
                                 headers={"Content-Type": "application/json"})
    t0, ilk, n, durum, son = time.time(), None, 0, None, 0.0   # durum: None, "dus" (düşünüyor), "cev" (cevap yazıyor)
    dusunce, yildiz, cevap = [], "", []
    try:
        with urllib.request.urlopen(req, timeout=600) as r:
            for satir in r:
                satir = satir.decode("utf-8").strip()
                if not satir.startswith("data: ") or satir == "data: [DONE]":
                    continue
                secenek = json.loads(satir[6:]).get("choices") or [{}]
                d = secenek[0].get("delta") or {}
                dus, cev = d.get("reasoning_content") or "", d.get("content") or ""
                if dus:
                    ilk = ilk or time.time()
                    n += 1
                    dusunce.append(dus)
                    if durum is None:
                        durum = "dus"
                        sys.stdout.write(f"   {C['d']}" + ("düşünüyor: " if GOSTER else f"{KISA_AD} düşünüyor... 0 sn"))
                    if GOSTER:
                        sys.stdout.write(dus.replace("\n", " "))
                    elif time.time() - son > 0.25:      # aynı satırda sayaç
                        sys.stdout.write(f"\r   {C['d']}{KISA_AD} düşünüyor... {time.time() - t0:.0f} sn")
                        son = time.time()
                    sys.stdout.flush()
                if cev:
                    if durum != "cev":
                        cev = cev.lstrip()
                        if not cev:
                            continue
                        if durum == "dus":
                            sys.stdout.write(f"{C['x']}\n   {C['d']}({sn(time.time() - t0)} sn düşündü){C['x']}\n" if GOSTER else
                                             f"\r   {C['d']}{KISA_AD} {sn(time.time() - t0)} sn düşündü, cevabı:     {C['x']}\n")
                        sys.stdout.write(f"   {C['y']}")
                        durum = "cev"
                    ilk = ilk or time.time()
                    n += 1
                    cev, yildiz = yildiz_temizle(yildiz + cev)
                    cevap.append(cev)
                    sys.stdout.write(cev.replace("\n", "\n   "))
                    sys.stdout.flush()
    except urllib.error.HTTPError as e:
        print(f"{C['x']}\n   {C['k']}Sunucu hatası {e.code}: {e.read().decode('utf-8', 'replace')[:300]}{C['x']}\n")
        return ""
    if dusunce:
        with open(DUSUNCE_DOSYASI, "a", encoding="utf-8") as f:
            f.write(f"=== {time.strftime('%d.%m.%Y %H:%M')} | {soru}\n{''.join(dusunce).strip()}\n\n")
    sure = time.time() - t0
    hiz = n / max(0.01, time.time() - (ilk or t0))
    print(f"{C['x']}\n   {C['d']}{sn(sure)} sn, saniyede ~{hiz:.0f} kelime parçası{C['x']}\n", flush=True)
    return "".join(cevap)


def main():
    import torch
    from sentence_transformers import SentenceTransformer

    R.YAVAS = YAVAS
    R.yaz(f"\n{C['b']}{C['m']}  İnternetsiz şirket asistanı: BİLGE bulur, {KISA_AD} yazar{C['x']}\n", 0.8)
    if "--bekle" in sys.argv:
        time.sleep(float(sys.argv[sys.argv.index("--bekle") + 1]))
    R.yaz(f"{C['b']}[1/3] Belgeler okunuyor ve BİLGE ile taranıyor{C['x']}", 0.3)
    parcalar = R.belgeleri_oku()
    t0 = time.time()
    model = SentenceTransformer(str(R.MODEL), trust_remote_code=True, device="cuda",
                                model_kwargs={"dtype": torch.float16})
    emb = model.encode_document([f"{x['baslik']}\n{x['metin']}" for x in parcalar], batch_size=8,
                                convert_to_tensor=True, normalize_embeddings=True).float().cpu()
    model.to("cpu").float()     # ekran kartı sohbet modeline kalsın; tek soruyu işlemcide anlamlandırmak yeterince hızlı
    torch.cuda.empty_cache()
    R.yaz(f"   {C['d']}{len(parcalar)} parça, {sn(time.time() - t0)} sn{C['x']}\n", 0.5)

    R.yaz(f"{C['b']}[2/3] {UZUN_AD} yükleniyor{C['x']} (llama.cpp, ekran kartında, yalnız bu bilgisayarda)")
    t0 = time.time()
    sunucu = sunucu_baslat()
    R.yaz(f"   {C['d']}{sn(time.time() - t0)} sn{C['x']}\n", 0.5)
    R.yaz(f"{C['b']}[3/3] Sorular{C['x']}\n", 0.5)

    def sor(soru):
        t0 = time.time()
        q = model.encode_query([soru], device="cpu", convert_to_tensor=True, normalize_embeddings=True)
        puan = (q.float() @ emb.T)[0]
        sira = puan.argsort(descending=True)[:PARCA_SAYISI].tolist()
        en_iyi = float(puan[sira[0]])
        R.yaz(f"   {C['d']}BİLGE'nin bulduğu: {parcalar[sira[0]]['kaynak']} > {parcalar[sira[0]]['baslik']} "
              f"(%{en_iyi * 100:.0f}, {sn(time.time() - t0)} sn){C['x']}", 0.3)
        if en_iyi < R.ESIK:
            R.yaz(f"   {C['y']}Bu bilgi şirket belgelerinde yok.{C['x']} {C['d']}(en yakın parça %{en_iyi * 100:.0f}, "
                  f"eşik %{R.ESIK * 100:.0f}; model çağrılmadı){C['x']}\n", 1.5)
            return
        belgeler = Counter(parcalar[j]["kaynak"] for j in sira)
        R.yaz(f"   {C['d']}Modele giden {len(sira)} parça: "
              + ", ".join(f"{k} ({v})" for k, v in belgeler.most_common()) + C["x"], 0.3)
        (cevapla_bilge if MODEL_ADI == "bilge" else cevapla)(soru, [parcalar[j] for j in sira])
        if YAVAS:
            time.sleep(1.5)

    try:
        if CANLI:
            while True:
                try:
                    soru = input(f"{C['b']}{C['s']}Sorunuz:{C['x']} ").strip()
                except EOFError:
                    break
                if not soru:
                    break
                sor(soru)
        else:
            sorular = SORULAR
            if "--soru" in sys.argv:
                sorular = [sys.argv[sys.argv.index("--soru") + 1]]
            for i, soru in enumerate(sorular, 1):
                sys.stdout.write(f"{C['b']}{C['s']}Soru {i}:{C['x']} ")
                yazarak(f"{C['b']}{soru}{C['x']}")
                sor(soru)
    finally:
        sunucu.terminate()
    if YAVAS:
        time.sleep(5)
    if "--bitti" in sys.argv:
        Path(sys.argv[sys.argv.index("--bitti") + 1]).write_text("bitti", encoding="utf-8")


if __name__ == "__main__":
    main()
