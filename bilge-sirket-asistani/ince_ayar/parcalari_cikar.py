"""BİLGE arama modeliyle sınav sorularının belge parçalarını çıkarır.

Bulutta eğitimden önce ve sonra BİLGE 9B'ye bu parçalarla sorulur (egit.py). Şirketin belgeleri eğitime girmez;
yalnız sınavda kullanılır. Çıktı: ince_ayar/veri/sinav_parcalari.json
Çalıştırma: python -X utf8 ince_ayar/parcalari_cikar.py
"""
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import rag_arama as R    # noqa: E402  belge okuma ve parçalama; transformers 4.57 yolunu ekler, internetsiz
import rag_cevap as RC   # noqa: E402  sekiz soru (7. sorunun tam hali), parça sayısı

EK_SORULAR = ["YP-HF-500 hidrolik filtre kaç lira?"]   # fiyat güncelleme gösterisinin sorusu


def main():
    import torch
    from sentence_transformers import SentenceTransformer

    parcalar = R.belgeleri_oku()
    model = SentenceTransformer(str(R.MODEL), trust_remote_code=True, device="cuda",
                                model_kwargs={"dtype": torch.float16})
    emb = model.encode_document([f"{x['baslik']}\n{x['metin']}" for x in parcalar], batch_size=8,
                                convert_to_tensor=True, normalize_embeddings=True).float()
    sorular = list(RC.SORULAR) + EK_SORULAR
    q = model.encode_query(sorular, convert_to_tensor=True, normalize_embeddings=True).float()
    puan = q @ emb.T
    cikti = []
    for i, soru in enumerate(sorular):
        sira = puan[i].argsort(descending=True)[:RC.PARCA_SAYISI].tolist()
        en_iyi = float(puan[i][sira[0]])
        cikti.append({
            "no": i + 1, "soru": soru, "en_iyi": round(en_iyi, 4), "esik_alti": en_iyi < R.ESIK,
            "parcalar": [{"kaynak": parcalar[j]["kaynak"], "baslik": parcalar[j]["baslik"],
                          "metin": parcalar[j]["metin"], "puan": round(float(puan[i][j]), 4)} for j in sira],
        })
        print(f"{i + 1}. %{en_iyi * 100:.0f} {parcalar[sira[0]]['kaynak']} > {parcalar[sira[0]]['baslik']}")
    yol = HERE / "veri" / "sinav_parcalari.json"
    yol.parent.mkdir(exist_ok=True)
    yol.write_text(json.dumps(cikti, ensure_ascii=False, indent=1), encoding="utf-8")
    print("yazıldı:", yol, f"({len(parcalar)} parça içinden, soru başına {RC.PARCA_SAYISI})")


if __name__ == "__main__":
    main()
