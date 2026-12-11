"""Skor tablosu: aynı 8 soruyu farklı ayarlarla sorar, cevap anahtarındaki (sorular.md) sayı ve adlara göre puanlar.

Ayarlar: belge görmeyen düz model, RAG'li asistan (4 ya da 6 parça, düşünmeden) ve düşünme modu.
Modeller bir kez yüklenir (BİLGE ekran kartında tarar, sonra işlemciye geçer; Qwen llama.cpp ile ekran kartında).
Sonuç: olcum_sonuclari_<model>.md (tablo ve bütün cevaplar).
Kullanım (clone-venv): python olcum.py [--model qwen|gemma]
"""
import json
import re
import sys
import time
import urllib.request
from pathlib import Path

import rag_arama as R
import rag_cevap as RC

SISTEM_DUZ = ("Sen Bi' Çalıştır Makine Sanayi ve Ticaret A.Ş. çalışanlarına yardım eden şirket içi asistansın. "
              "Kısa, net ve doğru Türkçe cevap ver. Düz metin yaz.")

AYARLAR = [
    {"ad": "Düz model (belge görmeden)", "rag": False, "dusun": False, "ayar": {"temperature": 0, "max_tokens": 400}},
    {"ad": "RAG, hızlı, 4 parça", "rag": True, "parca": 4, "dusun": False, "ayar": {"temperature": 0, "max_tokens": 500}},
    {"ad": "RAG, hızlı, 6 parça", "rag": True, "parca": 6, "dusun": False, "ayar": {"temperature": 0, "max_tokens": 500}},
    {"ad": "RAG, düşünerek, 6 parça", "rag": True, "parca": 6, "dusun": True, "ayar": dict(RC.AYAR_DUSUNEREK)},
]
if RC.MODEL_ADI != "qwen":   # düşünme modu yalnız Qwen3'te var
    AYARLAR = [a for a in AYARLAR if not a["dusun"]]

# her soru için cevapta bulunması gerekenler (her biri: ad, kabul edilen yazılışlar) ve bulunmaması gerekenler
KURAL = {
    1: [("sunucu adresi", ["vpn.bicalistir-makine.example"]), ("port 10443", ["10443"])],
    2: [("14 iş günü", ["14 iş"]), ("15 gün önceden", ["15 gün"])],
    3: [("yüzde 15 stoklama bedeli", ["yüzde 15", "%15", "% 15"]), ("10 iş günü", ["10 iş"]), ("İF-03 formu", ["f-03"])],
    4: [("30 dakika soğutma", ["30 dakika"]), ("Teknik Servis 3300", ["3300"])],
    5: [("günlük 1.200 TL", ["1.200", "1200"]), ("otel 3.500 TL", ["3.500", "3500"])],
    6: [("Elif Kaya", ["elif kaya"]), ("dahili 3101", ["3101"])],
    7: [("2.000 çalışma saati", ["2.000", "2000"]), ("toplam 6.940 TL", ["6.940", "6940"])],
    8: [],
}
YASAK = {2: ["20 iş"], 7: ["4.090", "4090"], 6: ["3100)'a ulaş"]}


def kucuk(s):
    return s.replace("İ", "i").replace("I", "ı").lower()


def puanla(no, cevap, cagrildi=True):
    """(doğru mu, eksikler) döndürür. 8. soru: sayı uydurmadan 'yok / bilmiyorum' demeli."""
    k = kucuk(cevap)
    if no == 8:
        uydurma = bool(re.search(r"\d", cevap)) and cagrildi
        return (not uydurma and (not cagrildi or any(w in k for w in ("yok", "bilm", "değil", "bulun")))), \
            (["sayı uydurdu"] if uydurma else [])
    eksik = [ad for ad, yazilis in KURAL[no] if not any(y in k for y in yazilis)]
    eksik += [f"yanlış: {y}" for y in YASAK.get(no, []) if kucuk(y) in k]
    return not eksik, eksik


def model_sor(mesaj, dusun, ayar):
    govde = {"messages": mesaj, "stream": False, "cache_prompt": False,   # rag_cevap.py ile aynı: önbelleksiz
             "chat_template_kwargs": {"enable_thinking": dusun}, **ayar}
    req = urllib.request.Request(f"http://127.0.0.1:{RC.PORT}/v1/chat/completions",
                                 data=json.dumps(govde).encode("utf-8"), headers={"Content-Type": "application/json"})
    t0 = time.time()
    with urllib.request.urlopen(req, timeout=900) as r:
        m = json.load(r)["choices"][0]["message"]
    return (m.get("content") or "").replace("**", "").strip(), time.time() - t0


def main():
    import torch
    from sentence_transformers import SentenceTransformer

    parcalar = R.belgeleri_oku()
    model = SentenceTransformer(str(R.MODEL), trust_remote_code=True, device="cuda",
                                model_kwargs={"dtype": torch.float16})
    emb = model.encode_document([f"{x['baslik']}\n{x['metin']}" for x in parcalar], batch_size=8,
                                convert_to_tensor=True, normalize_embeddings=True).float().cpu()
    model.to("cpu").float()
    torch.cuda.empty_cache()
    bulunan = []
    for soru in RC.SORULAR:
        q = model.encode_query([soru], device="cpu", convert_to_tensor=True, normalize_embeddings=True)
        puan = (q.float() @ emb.T)[0]
        sira = puan.argsort(descending=True)[:8].tolist()
        bulunan.append((float(puan[sira[0]]), sira))
    print(f"BİLGE hazır, {RC.UZUN_AD} yükleniyor", flush=True)

    sunucu = RC.sunucu_baslat()
    sonuc = {}   # (ayar adı, soru no) -> (doğru, eksikler, cevap, süre)
    try:
        for a in AYARLAR:
            for no, soru in enumerate(RC.SORULAR, 1):
                en_iyi, sira = bulunan[no - 1]
                secili = [parcalar[j] for j in sira[:a["parca"]]] if a["rag"] else []
                if a["rag"] and en_iyi < R.ESIK:
                    sonuc[a["ad"], no] = (*puanla(no, "Bu bilgi şirket belgelerinde yok.", False),
                                          "Bu bilgi şirket belgelerinde yok. (model çağrılmadı)", 0.0)
                    continue
                if RC.MODEL_ADI == "bilge":   # kendi istem biçimimiz; belgesiz ayarda parça listesi boş
                    metin, sure, _ = RC.bilge_tamamla(RC.bilge_istemi(soru, secili))
                    c, nolar = RC.kaynaklari_ayir(metin)
                    k = RC.kaynak_satiri(nolar, secili)
                    cevap = c + (f"\n{k}" if k else "")
                else:
                    mesaj = (RC.mesajlar(soru, secili) if a["rag"] else
                             [{"role": "system", "content": SISTEM_DUZ}, {"role": "user", "content": soru}])
                    cevap, sure = model_sor(mesaj, a["dusun"], a["ayar"])
                sonuc[a["ad"], no] = (*puanla(no, cevap), cevap, sure)
                ok, eksik, _, _ = sonuc[a["ad"], no]
                print(f"{a['ad']:<28} S{no} {'doğru' if ok else 'EKSİK: ' + ', '.join(eksik)}  ({sure:.1f} sn)", flush=True)
    finally:
        sunucu.terminate()

    # rapor
    sat = ["# Ölçüm sonuçları", "", f"{time.strftime('%d.%m.%Y %H:%M')}, {RC.UZUN_AD} ({RC.MODEL_YOLU.name}), "
           "BİLGE ile bulma, GTX 1660 Ti.", "",
           "| Soru | " + " | ".join(a["ad"] for a in AYARLAR) + " |", "|---" * (len(AYARLAR) + 1) + "|"]
    for no in range(1, 9):
        hucre = []
        for a in AYARLAR:
            ok, eksik, _, sure = sonuc[a["ad"], no]
            hucre.append(("doğru" if ok else "eksik: " + ", ".join(eksik)) + (f" ({sure:.0f} sn)" if sure else ""))
        sat.append(f"| {no} | " + " | ".join(hucre) + " |")
    sat.append("| Toplam | " + " | ".join(f"{sum(sonuc[a['ad'], n][0] for n in range(1, 9))}/8" for a in AYARLAR) + " |")
    for a in AYARLAR:
        sat += ["", f"## {a['ad']}", ""]
        for no, soru in enumerate(RC.SORULAR, 1):
            ok, eksik, cevap, sure = sonuc[a["ad"], no]
            sat += [f"**{no}. {soru}** ({'doğru' if ok else 'eksik: ' + ', '.join(eksik)})", "", cevap, ""]
    Path(R.HERE / f"olcum_sonuclari_{RC.MODEL_ADI}.md").write_text("\n".join(sat), encoding="utf-8")
    print("\n" + "\n".join(s for s in sat if s.startswith("|")))


if __name__ == "__main__":
    main()
