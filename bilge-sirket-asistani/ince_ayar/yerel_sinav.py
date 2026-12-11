"""Yerel sınav: ince ayarlı BİLGE asistan (GGUF, llama.cpp, bu bilgisayarın ekran kartı) bulut sınavıyla aynı 9 soruyu
BİLGE'nin bulduğu parçalarla cevaplar. Belgesiz hali de sorulabilir. Sonuç: ince_ayar/veri/yerel_sinav_<dosya>.json
Kullanım (clone-venv): BILGE_GGUF=yol.gguf python -X utf8 ince_ayar/yerel_sinav.py [--belgesiz]
"""
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
if "--model" not in sys.argv:
    sys.argv += ["--model", "bilge"]
import rag_cevap as RC   # noqa: E402


def main():
    sorular = json.loads((HERE / "veri" / "sinav_parcalari.json").read_text(encoding="utf-8"))
    print(f"model: {RC.MODEL_YOLU.name}\nsunucu: {RC.LLAMA}", flush=True)
    sunucu = RC.sunucu_baslat()
    sonuc = []
    try:
        for s in sorular:
            kayit = {"no": s["no"], "soru": s["soru"], "esik_alti": s["esik_alti"]}
            metin, sure, n = RC.bilge_tamamla(RC.bilge_istemi(s["soru"], s["parcalar"]))
            cevap, nolar = RC.kaynaklari_ayir(metin)
            kayit["belgeli"] = {"ham": metin, "cevap": cevap, "kaynak": RC.kaynak_satiri(nolar, s["parcalar"]),
                                "sn": round(sure, 1), "parca": n}
            print(f"\n=== {s['no']}. {s['soru']}" + ("  (eşik altı: uygulamada model çağrılmaz)" if s["esik_alti"] else ""))
            print(f"{cevap}\n{kayit['belgeli']['kaynak']}\n({sure:.1f} sn, {n} kelime parçası)", flush=True)
            if "--belgesiz" in sys.argv:
                metin, sure, n = RC.bilge_tamamla(RC.bilge_istemi(s["soru"], []))
                kayit["belgesiz"] = {"ham": metin, "sn": round(sure, 1)}
                print(f"  belgesiz: {metin.strip()[:200]}", flush=True)
            sonuc.append(kayit)
    finally:
        sunucu.terminate()
    yol = HERE / "veri" / f"yerel_sinav_{RC.MODEL_YOLU.stem}.json"
    yol.write_text(json.dumps(sonuc, ensure_ascii=False, indent=1), encoding="utf-8")
    print("\nyazıldı:", yol)


if __name__ == "__main__":
    main()
