"""Model paketi: llama2.c modellerini ve kelime parçalayıcılarını tek dosyada toplar (çipteki "modeller" bölümü). 8 Aralık 2026.
Biçim: 16 bayt başlık ("TKRP", sürüm 1, adet), ardından kayıtlar (ad[24], model_ofs, model_uz, tok_ofs, tok_uz, sozluk, 3 boş),
ardından veriler (her parça 4 KB sınırında). İlk kayıt açılışta yüklenen modeldir.
Her model yazılmadan önce denetlenir: başlıktaki yapılandırma ile dosya boyutu tutuyor mu, kelime parçalayıcıda sözlük
kadar parça var mı. Çip de aynı denetimi yapar.
Kullanım:
  python -I paketle.py masal_en=indirilenler/stories260K.bin,indirilenler/tok512.bin evkomut=...,...
Çıktı: modeller.bin + paket.json (SHA-256'larla). Yazma: esptool write_flash 0x200000 modeller.bin
"""
import hashlib
import json
import struct
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
HERE = Path(__file__).resolve().parent
BOLUM_BOYUTU = 0x800000


def denetle_model(veri):
    dim, hidden, layers, heads, kv_heads, vocab, seq = struct.unpack("<7i", veri[:28])
    shared = vocab > 0
    vocab = abs(vocab)
    hs, kv = dim // heads, dim * kv_heads // heads
    n = vocab * dim + layers * dim * 2 + layers * dim * dim * 2 + layers * dim * kv * 2 + layers * dim * hidden * 3 + dim \
        + seq * hs + (0 if shared else vocab * dim)
    if 28 + 4 * n != len(veri):
        raise SystemExit(f"model boyutu yapılandırmayla tutmuyor: {28 + 4 * n} != {len(veri)}")
    return dict(dim=dim, hidden_dim=hidden, n_layers=layers, n_heads=heads, n_kv_heads=kv_heads, vocab_size=vocab,
                seq_len=seq, paylasimli_cikis=shared)


def denetle_tok(veri, vocab):
    o, adet = 4, 0
    while o < len(veri):
        _, l = struct.unpack("<fi", veri[o:o + 8])
        o += 8 + l
        adet += 1
    if adet != vocab or o != len(veri):
        raise SystemExit(f"kelime parçalayıcıda {adet} parça var, model sözlüğü {vocab}")


def hizala(n, a=4096):
    return (n + a - 1) // a * a


def main():
    girdiler = []
    for arg in sys.argv[1:]:
        ad, yollar = arg.split("=", 1)
        model_yolu, tok_yolu = yollar.split(",")
        girdiler.append((ad, Path(model_yolu), Path(tok_yolu)))
    if not girdiler or len(girdiler) > 16:
        raise SystemExit(__doc__)
    ofs = hizala(16 + 56 * len(girdiler))
    kayitlar, parcalar, rapor = [], [], []
    for ad, mp, tp in girdiler:
        m, t = mp.read_bytes(), tp.read_bytes()
        cfg = denetle_model(m)
        denetle_tok(t, cfg["vocab_size"])
        m_ofs = ofs
        ofs = hizala(ofs + len(m))
        t_ofs = ofs
        ofs = hizala(ofs + len(t))
        kayitlar.append(struct.pack("<24s8I", ad.encode()[:23], m_ofs, len(m), t_ofs, len(t), cfg["vocab_size"], 0, 0, 0))
        parcalar += [(m_ofs, m), (t_ofs, t)]
        rapor.append({"ad": ad, "model": str(mp), "model_bayt": len(m), "model_sha256": hashlib.sha256(m).hexdigest(),
                      "tok": str(tp), "tok_bayt": len(t), "tok_sha256": hashlib.sha256(t).hexdigest(), **cfg})
    if ofs > BOLUM_BOYUTU:
        raise SystemExit(f"paket bölüme sığmıyor: {ofs} > {BOLUM_BOYUTU}")
    paket = bytearray(b"\xff" * ofs)
    bas = b"TKRP" + struct.pack("<3I", 1, len(kayitlar), 0) + b"".join(kayitlar)
    paket[:len(bas)] = bas
    for o, v in parcalar:
        paket[o:o + len(v)] = v
    (HERE / "modeller.bin").write_bytes(paket)
    ozet = {"paket_bayt": len(paket), "paket_sha256": hashlib.sha256(paket).hexdigest(), "modeller": rapor}
    (HERE / "paket.json").write_text(json.dumps(ozet, ensure_ascii=False, indent=1), encoding="utf-8")
    for r in rapor:
        print(f'{r["ad"]:12s} {r["model_bayt"]:>9,} bayt  dim {r["dim"]}  katman {r["n_layers"]}  sözlük {r["vocab_size"]}  '
              f'bağlam {r["seq_len"]}  sha {r["model_sha256"][:12]}')
    print(f"modeller.bin {len(paket):,} bayt → esptool write_flash 0x200000 modeller.bin")


main()
