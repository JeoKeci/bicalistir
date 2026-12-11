"""BİLGE 9B temel modeline, verilen belge parçalarından cevap verip kaynağını yazmayı öğreten küçük ince ayar (LoRA).

Bulutta çalışır (Cloud Run, RTX PRO 6000 96 GB; is.sh çağırır). Adımlar:
  1. Veri: WikiRAG-TR (Apache-2.0). Her soruda doğru Vikipedi girişi ve alakasız girişler; 274 soruda doğru giriş yok.
  2. Eğitimden önce sınav: bizim 8 şirket sorusu (+ fiyat sorusu), BİLGE'nin bulduğu parçalarla. Belgesiz hali de sorulur.
  3. LoRA eğitimi: yalnız cevap kısmından öğrenir; modelin kendi ağırlıkları donuk.
  4. Eğitimden sonra aynı sınav.
  5. Ek katman (adaptör) kaydedilir, sonra modele birleştirilip tam model olarak yazılır (GGUF'a çevrilmek için).

Bizim şirketin belgeleri ve sorular eğitime girmez. Built with Bilge (https://bilge.gov.tr/license).
"""
import argparse
import csv
import json
import math
import random
import shutil
import sys
import time
from pathlib import Path

import torch
import torch.nn.functional as F

sys.path.insert(0, str(Path(__file__).resolve().parent))
from istem import BITIR, YOK, cevap_metni, istem  # noqa: E402

T0 = time.time()


def log(*a):
    print(f"[{time.strftime('%H:%M:%S')} +{(time.time() - T0) / 60:5.1f} dk]", *a, flush=True)


def yaz_json(yol, veri):
    Path(yol).write_text(json.dumps(veri, ensure_ascii=False, indent=1), encoding="utf-8")


# ---------------------------------------------------------------- veri
def veri_oku(yol):
    satirlar = list(csv.DictReader(open(yol, encoding="utf-8")))
    ornekler, atlanan, uyumsuz = [], 0, 0
    for s in satirlar:
        baglam = s["context"]
        noktalar = json.loads(s["ctx_split_points"])
        if noktalar and abs(noktalar[-1] - len(baglam)) > 1:   # noktalar ayırıcı satır sonunu da kapsar (son+1)
            uyumsuz += 1
        parcalar, bas = [], 0
        for son in noktalar:
            parcalar.append(baglam[bas:son].strip())
            bas = son
        negatif = s["is_negative_response"].strip().lower() in ("1", "true")
        if negatif:
            hedef = YOK
        else:
            k = int(float(s["correct_intro_idx"]))
            if not (0 <= k < len(parcalar)) or not parcalar[k]:
                atlanan += 1
                continue
            hedef = cevap_metni(s["answer"], k + 1)
        ornekler.append({"soru": s["question"].strip(), "parcalar": parcalar, "hedef": hedef, "negatif": negatif})
    return ornekler, atlanan, uyumsuz


def kodla(tok, ornek, en_uzun):
    a = tok(istem(ornek["soru"], ornek["parcalar"]), add_special_tokens=False)["input_ids"]
    b = tok(ornek["hedef"] + BITIR, add_special_tokens=False)["input_ids"]
    if len(a) + len(b) > en_uzun:
        return None
    return {"ids": a + b, "etiket": [-100] * len(a) + b}


def yiginlar(kodlu, boy, tohum):
    """Benzer uzunluktakileri aynı küçük yığına koyar (az dolgu), yığınların sırasını karıştırır."""
    sirali = sorted(kodlu, key=lambda x: len(x["ids"]))
    parcalar = [sirali[i:i + boy] for i in range(0, len(sirali), boy)]
    random.Random(tohum).shuffle(parcalar)
    return parcalar


def tensorle(yigin, pad):
    n = max(len(x["ids"]) for x in yigin)
    ids = torch.full((len(yigin), n), pad, dtype=torch.long)
    etiket = torch.full((len(yigin), n), -100, dtype=torch.long)
    maske = torch.zeros((len(yigin), n), dtype=torch.long)
    for i, x in enumerate(yigin):
        L = len(x["ids"])
        ids[i, :L] = torch.tensor(x["ids"])
        etiket[i, :L] = torch.tensor(x["etiket"])
        maske[i, :L] = 1
    return ids.cuda(), etiket.cuda(), maske.cuda()


def kayip_hesapla(model, ids, etiket, maske):
    """Yalnız cevap kelime parçalarında kayıp. Sözlük 144 bin; bütün diziye çıkış katmanı uygulamak yerine yalnız
    cevap konumlarındaki gizli durumlara uygulanır (bellek tasarrufu)."""
    taban = model.get_base_model() if hasattr(model, "get_base_model") else model
    with torch.autocast("cuda", dtype=torch.bfloat16):
        gizli = taban.model(input_ids=ids, attention_mask=maske).last_hidden_state
    gizli, hedef = gizli[:, :-1], etiket[:, 1:]
    sec = hedef != -100
    logit = taban.lm_head(gizli[sec]).float()
    return F.cross_entropy(logit, hedef[sec]), int(sec.sum())


# ---------------------------------------------------------------- sınav
def parca_metni(p):
    return f"Belge: {p['kaynak']}, Bölüm: {p['baslik']}\n{p['metin']}"


@torch.no_grad()
def uret(model, tok, metin, en_cok, ceza=1.0):
    # ceza 1.0 = tekrar cezası yok. Hugging Face'in tekrar cezası istemdeki her kelime parçasına uygulanır; belgeden aynen
    # aktarılması gereken kodları ve <|im_end|>'i cezalandırır (ilk koşuda 1.1 ile cevaplar bozuldu, model durmadı).
    girdi = tok(metin, add_special_tokens=False, return_tensors="pt").to("cuda")
    t0 = time.time()
    cikti = model.generate(**girdi, max_new_tokens=en_cok, do_sample=False, repetition_penalty=ceza,
                           eos_token_id=[tok.convert_tokens_to_ids(BITIR)], pad_token_id=tok.pad_token_id,
                           use_cache=True)
    yeni = cikti[0, girdi["input_ids"].shape[1]:]
    return tok.decode(yeni, skip_special_tokens=False), len(yeni), time.time() - t0


def sinav(model, tok, sorular, asama):
    model.eval()
    sonuc = []
    for s in sorular:
        kayit = {"no": s["no"], "soru": s["soru"], "esik_alti": s.get("esik_alti", False)}
        metin, n, sure = uret(model, tok, istem(s["soru"], [parca_metni(p) for p in s["parcalar"]]), 300)
        kayit["belgeli"] = {"cikti": metin, "parca_sayisi": n, "sn": round(sure, 1)}
        metin, n, sure = uret(model, tok, istem(s["soru"], []), 160)
        kayit["belgesiz_sohbet"] = {"cikti": metin, "parca_sayisi": n, "sn": round(sure, 1)}
        if asama == "once":   # temel model düz metni devam ettirir: soruyu düz metin olarak da ver
            metin, n, sure = uret(model, tok, f"Soru: {s['soru']}\nCevap:", 120)
            kayit["duz_metin"] = {"cikti": metin, "parca_sayisi": n, "sn": round(sure, 1)}
        sonuc.append(kayit)
        log(f"sınav ({asama}) {s['no']}: {kayit['belgeli']['cikti'][:160]!r}")
    return sonuc


# ---------------------------------------------------------------- ana akış
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--taban", required=True, help="BİLGE 9B temel modelinin yerel klasörü")
    ap.add_argument("--veri", required=True, help="WikiRAG-TR train.csv")
    ap.add_argument("--sinav", required=True, help="sinav_parcalari.json (BİLGE'nin bulduğu parçalar)")
    ap.add_argument("--cikti", required=True, help="küçük çıktılar (sınav, kayıp, adaptör)")
    ap.add_argument("--birlesik", required=True, help="birleştirilmiş tam modelin yazılacağı klasör")
    ap.add_argument("--adaptor", default="", help="önceden eğitilmiş adaptör: verilirse eğitim atlanır")
    ap.add_argument("--sadece-sinav", action="store_true", help="adaptörle yalnız önce/sonra sınavı; birleştirme yok")
    ap.add_argument("--r", type=int, default=16)
    ap.add_argument("--alfa", type=int, default=32)
    ap.add_argument("--oran", type=float, default=2e-4)
    ap.add_argument("--yigin", type=int, default=8, help="küçük yığın (örnek)")
    ap.add_argument("--biriktir", type=int, default=2, help="adım başına küçük yığın; etkin yığın = yigin x biriktir")
    ap.add_argument("--en-uzun", type=int, default=2048)
    ap.add_argument("--ayrilan", type=int, default=48, help="eğitime girmeyen, kayıp ölçümü için ayrılan örnek")
    ap.add_argument("--adim-siniri", type=int, default=0)
    ap.add_argument("--tohum", type=int, default=7)
    a = ap.parse_args()

    from peft import LoraConfig, PeftModel, get_peft_model
    from transformers import AutoModelForCausalLM, AutoTokenizer

    cikti = Path(a.cikti)
    cikti.mkdir(parents=True, exist_ok=True)
    torch.manual_seed(a.tohum)
    random.seed(a.tohum)
    ozet = {"ayarlar": vars(a)}

    tok = AutoTokenizer.from_pretrained(a.taban)
    log("sözlük:", len(tok), "pad:", tok.pad_token, tok.pad_token_id, "bitiş:", BITIR, tok.convert_tokens_to_ids(BITIR))

    ornekler, atlanan, uyumsuz = veri_oku(a.veri)
    random.Random(a.tohum).shuffle(ornekler)
    ayrilan, egitim = ornekler[:a.ayrilan], ornekler[a.ayrilan:]
    kodlu = [k for k in (kodla(tok, o, a.en_uzun) for o in egitim) if k]
    kodlu_ayrilan = [k for k in (kodla(tok, o, a.en_uzun) for o in ayrilan) if k]
    toplam_parca = sum(len(k["ids"]) for k in kodlu)
    cevap_parca = sum(sum(1 for e in k["etiket"] if e != -100) for k in kodlu)
    log(f"veri: {len(ornekler)} örnek (atlanan {atlanan}, bölme uyumsuz {uyumsuz}), eğitim {len(kodlu)}, "
        f"ayrılan {len(kodlu_ayrilan)}; {toplam_parca} kelime parçası, {cevap_parca} cevap parçası")
    ozet["veri"] = {"toplam": len(ornekler), "egitim": len(kodlu), "ayrilan": len(kodlu_ayrilan),
                    "negatif": sum(o["negatif"] for o in ornekler), "kelime_parcasi": toplam_parca,
                    "cevap_parcasi": cevap_parca}
    sorular = json.loads(Path(a.sinav).read_text(encoding="utf-8"))

    t = time.time()
    model = AutoModelForCausalLM.from_pretrained(a.taban, dtype=torch.bfloat16, device_map={"": 0})
    log(f"model yüklendi: {sum(p.numel() for p in model.parameters()) / 1e9:.2f} milyar parametre, "
        f"{time.time() - t:.0f} sn, ekran kartı belleği {torch.cuda.memory_allocated() / 2**30:.1f} GiB")
    agirlik = Path(a.taban) / "model.safetensors"
    if agirlik.exists():   # bellekteki dosya sisteminde yer aç (Cloud Run'da disk bellekten sayılır)
        agirlik.unlink()
        log("indirilen ağırlık dosyası silindi (model ekran kartında)")

    once = sinav(model, tok, sorular, "once")
    yaz_json(cikti / "sinav_once.json", once)

    if a.adaptor:
        model = PeftModel.from_pretrained(model, a.adaptor)
        log("hazır adaptör yüklendi, eğitim atlandı:", a.adaptor)
    else:
        ayar = LoraConfig(r=a.r, lora_alpha=a.alfa, lora_dropout=0.05, task_type="CAUSAL_LM",
                          target_modules=["q_proj", "k_proj", "v_proj", "o_proj", "gate_proj", "up_proj", "down_proj"])
        model = get_peft_model(model, ayar)
        egitilen = sum(p.numel() for p in model.parameters() if p.requires_grad)
        log(f"ek katman: {egitilen / 1e6:.1f} milyon parametre eğitilecek")
        ozet["ek_parametre"] = egitilen
        taban = model.get_base_model()
        taban.config.use_cache = False
        taban.gradient_checkpointing_enable(gradient_checkpointing_kwargs={"use_reentrant": False})

        parti = yiginlar(kodlu, a.yigin, a.tohum)
        adim_sayisi = math.ceil(len(parti) / a.biriktir)
        if a.adim_siniri:
            adim_sayisi = min(adim_sayisi, a.adim_siniri)
        isinma = max(1, int(adim_sayisi * 0.03))
        params = [p for p in model.parameters() if p.requires_grad]
        opt = torch.optim.AdamW(params, lr=a.oran, weight_decay=0.0, betas=(0.9, 0.999))

        def oran(adim):
            if adim < isinma:
                return (adim + 1) / isinma
            ilerleme = (adim - isinma) / max(1, adim_sayisi - isinma)
            return 0.1 + 0.9 * 0.5 * (1 + math.cos(math.pi * ilerleme))

        sched = torch.optim.lr_scheduler.LambdaLR(opt, oran)

        @torch.no_grad()
        def ayrilan_kayip():
            model.eval()
            top, n = 0.0, 0
            for y in yiginlar(kodlu_ayrilan, a.yigin, 0):
                kayip, m = kayip_hesapla(model, *tensorle(y, tok.pad_token_id))
                top += float(kayip) * m
                n += m
            model.train()
            return top / max(1, n)

        egri = {"adim": [], "kayip": [], "oran": [], "ayrilan_adim": [], "ayrilan_kayip": []}
        k0 = ayrilan_kayip()
        egri["ayrilan_adim"].append(0)
        egri["ayrilan_kayip"].append(round(k0, 4))
        log(f"eğitim: {adim_sayisi} adım, etkin yığın {a.yigin * a.biriktir}, ısınma {isinma}; "
            f"ayrılan örneklerde başlangıç kaybı {k0:.3f}")
        model.train()
        t_egitim, parca_sayac, kayip_top, kayip_n = time.time(), 0, 0.0, 0
        for adim in range(adim_sayisi):
            for y in parti[adim * a.biriktir:(adim + 1) * a.biriktir]:
                ids, etiket, maske = tensorle(y, tok.pad_token_id)
                kayip, _ = kayip_hesapla(model, ids, etiket, maske)
                (kayip / a.biriktir).backward()
                parca_sayac += int(maske.sum())
                kayip_top += float(kayip)
                kayip_n += 1
            torch.nn.utils.clip_grad_norm_(params, 1.0)
            opt.step()
            sched.step()
            opt.zero_grad(set_to_none=True)
            if adim % 5 == 0 or adim == adim_sayisi - 1:
                ort = kayip_top / max(1, kayip_n)
                egri["adim"].append(adim + 1)
                egri["kayip"].append(round(ort, 4))
                egri["oran"].append(sched.get_last_lr()[0])
                gecen = time.time() - t_egitim
                kalan = gecen / (adim + 1) * (adim_sayisi - adim - 1)
                log(f"adım {adim + 1}/{adim_sayisi} kayıp {ort:.3f} oran {sched.get_last_lr()[0]:.2e} "
                    f"{parca_sayac / gecen:.0f} parça/sn, kalan ~{kalan / 60:.1f} dk, "
                    f"en çok bellek {torch.cuda.max_memory_allocated() / 2**30:.1f} GiB")
                kayip_top, kayip_n = 0.0, 0
            if (adim + 1) % 100 == 0 and adim + 1 < adim_sayisi:
                k = ayrilan_kayip()
                egri["ayrilan_adim"].append(adim + 1)
                egri["ayrilan_kayip"].append(round(k, 4))
                log(f"ayrılan örneklerde kayıp {k:.3f}")
        k = ayrilan_kayip()
        egri["ayrilan_adim"].append(adim_sayisi)
        egri["ayrilan_kayip"].append(round(k, 4))
        ozet["egitim"] = {"adim": adim_sayisi, "sure_dk": round((time.time() - t_egitim) / 60, 1),
                          "ayrilan_kayip_bas": round(k0, 4), "ayrilan_kayip_son": round(k, 4),
                          "en_cok_bellek_gib": round(torch.cuda.max_memory_allocated() / 2**30, 1)}
        log(f"eğitim bitti: {ozet['egitim']}")
        yaz_json(cikti / "kayip_egrisi.json", egri)
        taban.gradient_checkpointing_disable()
        taban.config.use_cache = True
        model.save_pretrained(cikti / "adaptor")
        log("adaptör kaydedildi")

    sonra = sinav(model, tok, sorular, "sonra")
    yaz_json(cikti / "sinav_sonra.json", sonra)
    if a.sadece_sinav:
        log("yalnız sınav istendi; birleştirme atlandı")
        return
    ornek_cikti = []
    for o in ayrilan[:4]:
        metin, _, _ = uret(model, tok, istem(o["soru"], o["parcalar"]), 200)
        ornek_cikti.append({"soru": o["soru"], "beklenen": o["hedef"], "cikti": metin})
    yaz_json(cikti / "ayrilan_ornekler.json", ornek_cikti)

    t = time.time()
    model = model.merge_and_unload()
    model.config.use_cache = True
    birlesik = Path(a.birlesik)
    if birlesik.exists():
        shutil.rmtree(birlesik)
    model.save_pretrained(birlesik, max_shard_size="5GB")
    tok.save_pretrained(birlesik)
    for dosya in ("generation_config.json",):
        if (Path(a.taban) / dosya).exists() and not (birlesik / dosya).exists():
            shutil.copy(Path(a.taban) / dosya, birlesik / dosya)
    ozet["birlestirme_sn"] = round(time.time() - t)
    ozet["toplam_dk"] = round((time.time() - T0) / 60, 1)
    yaz_json(cikti / "ozet.json", ozet)
    log(f"birleştirilmiş model yazıldı: {birlesik} ({ozet['birlestirme_sn']} sn)")


if __name__ == "__main__":
    main()
