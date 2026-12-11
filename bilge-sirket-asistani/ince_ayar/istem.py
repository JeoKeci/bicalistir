"""BİLGE asistanın istem biçimi. Eğitimde (bulutta, egit.py) ve yerelde (rag_cevap.py) aynı biçim kullanılır.

BİLGE 9B temel modelinin sözlüğünde <|im_start|> ve <|im_end|> özel kelime parçaları var (<|im_start|> aynı zamanda
başlangıç parçası). Biz bunları ChatML düzeninde kullanıyoruz: sistem, kullanıcı ve asistan bölümleri.
Parçalar numaralı verilir; model cevabın sonuna "Kaynak: [n]" yazar, program bu numarayı belge ve bölüm adına çevirir.
"""
import re

SISTEM = ("Sen şirket içi bir asistansın. Yalnızca verilen belge parçalarına dayanarak doğru ve düzgün Türkçe cevap ver. "
          "Cevabın sonunda, ayrı bir satırda, kullandığın parçanın numarasını 'Kaynak: [n]' diye yaz. "
          "Parçalarda cevap yoksa yalnızca 'Bu bilgi verilen belgelerde yok.' yaz.")
YOK = "Bu bilgi verilen belgelerde yok."
BASLA, BITIR = "<|im_start|>", "<|im_end|>"
KAYNAK = re.compile(r"Kaynak:\s*((?:\[\d+\][,\s]*(?:ve\s*)?)+)\s*$")


def istem(soru, parcalar, sistem=SISTEM):
    """parcalar: metin listesi. Dönen metin asistan bölümünün başında biter; model cevabı buradan yazar."""
    govde = "\n\n".join(f"[{i}] {p.strip()}" for i, p in enumerate(parcalar, 1))
    return (f"{BASLA}system\n{sistem}{BITIR}\n"
            f"{BASLA}user\nBelge parçaları:\n\n{govde}\n\nSoru: {soru.strip()}{BITIR}\n"
            f"{BASLA}assistant\n")


def cevap_metni(cevap, kaynak_no=None):
    """Eğitim hedefi: cevap ve (varsa) kaynak satırı. Sonuna <|im_end|> ayrıca eklenir."""
    cevap = cevap.strip()
    return cevap if kaynak_no is None else f"{cevap}\nKaynak: [{kaynak_no}]"


def kaynaklari_ayir(metin):
    """Model çıktısından cevap ve kaynak numaralarını ayırır: ("cevap", [2, 3])."""
    metin = metin.replace(BITIR, "").strip()
    m = KAYNAK.search(metin)
    if not m:
        return metin, []
    return metin[:m.start()].rstrip(), [int(x) for x in re.findall(r"\[(\d+)\]", m.group(1))]
