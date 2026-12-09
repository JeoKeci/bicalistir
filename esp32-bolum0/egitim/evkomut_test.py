"""evkomut_tr ölçümü: komut → JSON, açgözlü çözme (sıcaklık 0). 8 Aralık 2026.
Ölçüler (test_seti/README.md, T2): (a) geçerli JSON yüzdesi, (b) tam doğru yüzdesi; ek olarak alan başına doğruluk.
--kume gelistirme : geliştirme kümesi (997 cümle, eğitimde yok, üreteçle aynı kalıplar). Geliştirme kararları bununla
                    ve zor kümeyle verilir.
--kume zor        : Claude'un elle yazdığı 40 cümle (veri_evkomut/zor_gelistirme.jsonl); üretecin kullanmadığı yapılar
                    (bileşik ad, bağlam cümleciği, yeni fiiller). T2 değil; T2'ye uzaklığı ayrıca kontrol edilir.
--kume t2         : 20 sabit T2 komutu. Her son model için bir kez koşulur; ham çıktılar sonuclar/b0/ altına yazılır.
--kume gemini     : Gemini'nin yazdığı 49 komutluk bağımsız küme (bagimsiz_test/, ek ölçüm). T2 gibi her son model için
                    bir kez; tür başına ve "eğitimde olmayan" alt küme sonucu da yazılır.
Kullanım:
  python -I evkomut_test.py ciktilar/evkomut --kume gelistirme            (klasördeki her adim_*.pt ve son.pt)
  python -I evkomut_test.py ciktilar/evkomut --kume t2 --dosya son.pt
"""
import os
import argparse
import datetime
import json
import sys
from collections import defaultdict
from pathlib import Path

import torch

sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, os.environ.get("LLAMA2C", "llama2.c"))  # karpathy/llama2.c klonu
from model import ModelArgs, Transformer  # noqa: E402
from tokenizer import Tokenizer  # noqa: E402

HERE = Path(__file__).resolve().parent
ap = argparse.ArgumentParser()
ap.add_argument("klasor")
ap.add_argument("--kume", choices=["gelistirme", "zor", "t2", "gemini"], default="gelistirme")
ap.add_argument("--dosya", default=None, help="tek bir kayıt (ör. son.pt); verilmezse klasördeki hepsi")
ap.add_argument("--en_cok", type=int, default=48)
ap.add_argument("--veri", default="veri_evkomut", help="kelime parçalayıcı ve geliştirme kümelerinin klasörü (sürüm 1: veri_evkomut_v1)")
a = ap.parse_args()
dev = "cuda" if torch.cuda.is_available() else "cpu"
tok = Tokenizer(str(HERE / a.veri / "tok512_ev.model"))

if a.kume in ("gelistirme", "zor"):
    ad = "gelistirme.jsonl" if a.kume == "gelistirme" else "zor_gelistirme.jsonl"
    ornekler = [json.loads(s) for s in open(HERE / ("veri_evkomut" if a.kume == "zor" else a.veri) / ad, encoding="utf-8")]
    ornekler = [{"komut": o["komut"], "beklenen": json.loads(o["json"])} for o in ornekler]
elif a.kume == "gemini":
    ornekler = [json.loads(s) for s in open(HERE.parent / "bagimsiz_test" / "evkomut_gemini_donmus.jsonl", encoding="utf-8")]
    ornekler = [{"no": o["no"], "tur": o["tur"], "komut": o["komut"], "beklenen": o["beklenen"]} for o in ornekler]
else:
    t2 = json.loads((HERE.parent / "test_seti" / "T2_komutlar.json").read_text(encoding="utf-8"))
    ornekler = [{"no": c["no"], "komut": c["tr"], "beklenen": c["beklenen"]} for c in t2["komutlar"]]


def gemini_ozet(sonuc):
    """Tür başına sonuç ve eğitim verisinde olmayan komutlar (en yakın eğitim cümlesine uzaklık > 3, denetim_raporu.json)."""
    rapor = json.loads((HERE.parent / "bagimsiz_test" / "denetim_raporu.json").read_text(encoding="utf-8"))
    uzak = {y["no"]: y["egitim"]["uzaklik"] for y in rapor["yakinlik"]}
    tur = defaultdict(lambda: [0, 0])
    for s in sonuc:
        tur[s["tur"]][0] += s["tam_dogru"]
        tur[s["tur"]][1] += 1
    yeni = [s for s in sonuc if uzak[s["no"]] > 3]
    eski = [s for s in sonuc if uzak[s["no"]] <= 3]
    return {"tur_basina_tam_dogru": {k: f"{v[0]}/{v[1]}" for k, v in tur.items()},
            "egitimde_olmayan_tam_dogru": f"{sum(s['tam_dogru'] for s in yeni)}/{len(yeni)}",
            "egitimde_olan_ya_da_cok_yakin_tam_dogru": f"{sum(s['tam_dogru'] for s in eski)}/{len(eski)}"}


@torch.no_grad()
def coz(m, komutlar):
    """Aynı token uzunluğundaki istemler birlikte çözülür (dolgu gerekmez)."""
    gruplar = defaultdict(list)
    for n, k in enumerate(komutlar):
        gruplar[len(tok.encode(f"{k} =>", bos=True, eos=False))].append(n)
    cikti = [None] * len(komutlar)
    for _, idx in gruplar.items():
        ids = torch.tensor([tok.encode(f"{komutlar[n]} =>", bos=True, eos=False) for n in idx], device=dev)
        bas = ids.shape[1]
        bitti = torch.zeros(len(idx), dtype=torch.bool, device=dev)
        for _ in range(a.en_cok):
            nxt = m(ids)[:, -1, :].argmax(-1)
            ids = torch.cat([ids, nxt[:, None]], dim=1)
            bitti |= nxt == tok.bos_id
            if bool(bitti.all()):
                break
            if ids.shape[1] - bas >= 8 and all("}" in tok.decode(r[bas:].tolist()) for r in ids):
                break
        for r, n in zip(ids, idx):
            gen = [t for t in r[bas:].tolist()]
            if tok.bos_id in gen:
                gen = gen[:gen.index(tok.bos_id)]
            metin = tok.decode(gen).strip()
            cikti[n] = metin[:metin.index("}") + 1] if "}" in metin else metin
    return cikti


def olc(cikti):
    gecerli = tam = 0
    alan = defaultdict(int)
    sonuc = []
    for o, c in zip(ornekler, cikti):
        try:
            d = json.loads(c)
            ok_json = isinstance(d, dict)
        except Exception:
            d, ok_json = None, False
        dogru = ok_json and d == o["beklenen"]
        gecerli += ok_json
        tam += dogru
        if ok_json:
            for k in ("oda", "cihaz", "islem", "deger"):
                alan[k] += d.get(k) == o["beklenen"].get(k)
        sonuc.append({**o, "cikti": c, "gecerli_json": ok_json, "tam_dogru": dogru})
    n = len(ornekler)
    ozet = {"n": n, "gecerli_json_yuzde": round(100 * gecerli / n, 1), "tam_dogru_yuzde": round(100 * tam / n, 1),
            "alan_dogruluk_yuzde": {k: round(100 * v / n, 1) for k, v in alan.items()}}
    return ozet, sonuc


klasor = HERE / a.klasor
dosyalar = [klasor / a.dosya] if a.dosya else sorted(klasor.glob("adim_*.pt")) + ([klasor / "son.pt"] if (klasor / "son.pt").exists() else [])
for yol in dosyalar:
    ck = torch.load(yol, map_location=dev)
    m = Transformer(ModelArgs(**ck["model_args"])).to(dev)
    m.load_state_dict(ck["model"])
    m.eval()
    ozet, sonuc = olc(coz(m, [o["komut"] for o in ornekler]))
    print(f"{yol.name:16s} adım {ck['adim']:6d} | {ozet}", flush=True)
    if a.kume in ("t2", "gemini"):
        for s in sonuc:
            print(f'{s["no"]:2d} {"✅" if s["tam_dogru"] else "❌"} {s.get("tur", ""):8s} {s["komut"]}  →  {s["cikti"]}')
        if a.kume == "gemini":
            ozet.update(gemini_ozet(sonuc))
            print(ozet)
        hedef = HERE.parent / "sonuclar" / "b0"
        hedef.mkdir(parents=True, exist_ok=True)
        onek = "T2" if a.kume == "t2" else "EK_gemini"
        ad = f"{onek}_evkomut_pc_{datetime.date.today().isoformat()}_{klasor.name}_{yol.stem}.json"
        (hedef / ad).write_text(json.dumps({
            "aciklama": ("T2 ön kontrolü" if a.kume == "t2" else "Ek ölçüm: Gemini'nin bağımsız kümesi (bagimsiz_test/), ön kontrol")
                        + " bilgisayarda (PyTorch, GTX 1660 Ti). Çipteki ölçüm ayrıca yapılır.",
            "model": str(yol.relative_to(HERE)), "adim": ck["adim"], "ayar": "açgözlü çözme (sıcaklık 0), en çok 48 token",
            "tarih": datetime.datetime.now().isoformat(timespec="seconds"), "ozet": ozet, "ciktilar": sonuc},
            ensure_ascii=False, indent=1), encoding="utf-8")
        print("kaydedildi:", hedef / ad)
    if a.dosya:  # tek kayıt ölçüldüyse ham çıktılar model klasörüne de yazılır (çip ile karşılaştırma için)
        (klasor / f"{a.kume}_{yol.stem}.json").write_text(json.dumps({"model": str(yol.relative_to(HERE)), "adim": ck["adim"],
            "ozet": ozet, "ciktilar": sonuc}, ensure_ascii=False, indent=1), encoding="utf-8")
    if a.kume not in ("t2", "gemini") and yol == dosyalar[-1]:
        yanlis = [s for s in sonuc if not s["tam_dogru"]][:15]
        for s in yanlis:
            print("  ❌", s["komut"], "→", s["cikti"], "| beklenen", json.dumps(s["beklenen"], ensure_ascii=False))
