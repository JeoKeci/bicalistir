"""GGUF dosyasındaki tokenizer.ggml.pre değerini değiştirip yeni bir kopya yazar; tensörlere dokunmaz.

Neden: BİLGE'nin ön ayırıcısı ('bilge') llama.cpp'ye 11 Aralık'ta eklendi (#34408). Destekli Windows sürümü çıkana
kadar bu bilgisayardaki b13171 'bilge'yi tanımaz ve dosyayı açmaz. En yakın tanıdığı ayar 'llama-bpe': aynı düzenli
ifade, yalnız başında İngilizce kısaltmalar var ('s, 't, 're, 've, 'm, 'll, 'd). Fark yalnız kesme işaretinden sonra
bu harflerle başlayan eklerde ("İstanbul'da" gibi) çıkar. Destekli sürüm gelince özgün dosya kullanılır.
Kullanım: python gguf_on_ayirici.py giris.gguf cikis.gguf llama-bpe
"""
import shutil
import struct
import sys

SABIT = {0: 1, 1: 1, 2: 2, 3: 2, 4: 4, 5: 4, 6: 4, 7: 1, 10: 8, 11: 8, 12: 8}   # GGUF sabit boyutlu türler


def oku_str(f):
    n = struct.unpack("<Q", f.read(8))[0]
    return f.read(n)


def atla(f, tur):
    if tur in SABIT:
        f.seek(SABIT[tur], 1)
    elif tur == 8:
        oku_str(f)
    elif tur == 9:
        eleman, n = struct.unpack("<IQ", f.read(12))
        if eleman == 8:
            for _ in range(n):
                oku_str(f)
        elif eleman in SABIT:
            f.seek(SABIT[eleman] * n, 1)
        else:
            raise ValueError(f"desteklenmeyen dizi türü {eleman}")
    else:
        raise ValueError(f"bilinmeyen tür {tur}")


def main(giris, cikis, yeni):
    with open(giris, "rb") as f:
        if f.read(4) != b"GGUF":
            raise SystemExit("GGUF değil")
        surum, n_tensor, n_kv = struct.unpack("<IQQ", f.read(20))
        kvlar, hizalama, eski = [], 32, None
        for _ in range(n_kv):
            bas = f.tell()
            anahtar = oku_str(f).decode("utf-8")
            tur = struct.unpack("<I", f.read(4))[0]
            deger = f.tell()
            if anahtar == "general.alignment":
                hizalama = struct.unpack("<I", f.read(4))[0]
                f.seek(deger)
            if anahtar == "tokenizer.ggml.pre":
                eski = oku_str(f).decode("utf-8")
                f.seek(deger)
            atla(f, tur)
            son = f.tell()
            if anahtar == "tokenizer.ggml.pre":
                k, y = anahtar.encode("utf-8"), yeni.encode("utf-8")
                kvlar.append(struct.pack("<Q", len(k)) + k + struct.pack("<IQ", 8, len(y)) + y)
            else:
                f.seek(bas)
                kvlar.append(f.read(son - bas))
        if eski is None:
            raise SystemExit("tokenizer.ggml.pre yok")
        t_bas = f.tell()
        for _ in range(n_tensor):
            oku_str(f)
            boyut = struct.unpack("<I", f.read(4))[0]
            f.seek(8 * boyut + 4 + 8, 1)
        t_son = f.tell()
        f.seek(t_bas)
        tensorler = f.read(t_son - t_bas)
        veri = (t_son + hizalama - 1) // hizalama * hizalama
        with open(cikis, "wb") as g:
            g.write(b"GGUF" + struct.pack("<IQQ", surum, n_tensor, n_kv))
            for ham in kvlar:
                g.write(ham)
            g.write(tensorler)
            g.write(b"\0" * ((-g.tell()) % hizalama))
            f.seek(veri)
            shutil.copyfileobj(f, g, 64 * 1024 * 1024)
    print(f"tokenizer.ggml.pre: {eski} -> {yeni}; yazıldı: {cikis}")


if __name__ == "__main__":
    main(*sys.argv[1:4])
