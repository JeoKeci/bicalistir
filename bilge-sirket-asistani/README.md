# BİLGE ile internetsiz şirket asistanı

[Ana sayfa](../README.md) | Video: [TÜBİTAK BİLGE'yi Konuşturdum: İnternetsiz Şirket Asistanı](https://youtu.be/rE5WsJOMNdA)

[Bi' Çalıştır](https://www.youtube.com/@bicalistir) kanalındaki BİLGE videosunun kodları ve ölçümleri. TÜBİTAK BİLGEM'in açtığı iki BİLGE modeliyle, internete hiç çıkmayan bir şirket asistanı kurdum. Kod bilmiyorum; hepsini Claude'la kurdum. Asistanın iki yarısı var:

1. **Bulan:** Bilge-embedding-1B. Belgeleri parçalara bölüyor, her parçanın anlam parmak izini çıkarıyor, soruya en çok benzeyen parçaları buluyor.
2. **Yazan:** Bilge-9B-Base. Temel model soruya cevap vermeyi bilmiyordu; ona 18 dakikalık küçük bir ince ayarla (LoRA) "verilen belge parçalarından cevap ver, altına kaynağını yaz" öğrettik. Sıkıştırılmış hali (5 GB) llama.cpp ile 6 GB'lık eski bir ekran kartında çalışıyor.

Şirket, belgeler ve kişiler kurgusaldır ("Bi' Çalıştır Makine Sanayi ve Ticaret A.Ş."). Alan adları `.example`, telefonlar yalnız dahili numara.

## İçindekiler

| Dosya ya da klasör | İçinde |
| --- | --- |
| `Şirket Belgeleri/` | Kurgusal şirketin 6 belgesi: personel el kitabı, iade ve garanti politikası, BÇ-500 bakım talimatı (PDF), bilgi işlem prosedürleri (Word), dahili telefon rehberi ve yedek parça fiyat listesi (Excel). |
| `kaynak/`, `belge_uret.py` | Belgelerin kaynak metinleri ve onları PDF, Word ve Excel'e çeviren betik. |
| `sorular.md` | 8 test sorusu ve cevap anahtarı. 8. soru tuzak: cevabı hiçbir belgede yok. |
| `rag_arama.py` | Yalnız bulan yarı: BİLGE ile belgelerde arama, her soru için en yakın parçalar ve benzerlik puanları. |
| `rag_cevap.py` | Asistanın kendisi: BİLGE bulur, BİLGE asistan cevap yazar. Kıyas için Gemma 3 4B ve Qwen3-4B ile de çalışır. |
| `olcum.py`, `olcum_sonuclari_*.md` | Skor tablosu: aynı 8 soru belgesiz ve belgeli, bütün cevaplarıyla. |
| `fiyat_guncelleme.py` | Fiyat listesinde tek hücre değişince modeli yeniden eğitmeden yeni fiyatı söyleme denemesi. |
| `ince_ayar/` | BİLGE 9B ince ayarı: istem biçimi (`istem.py`), eğitim (`egit.py`), Google Cloud Run işi (`is.sh`, `is.yaml`, `bulut.sh`), GGUF yaması (`gguf_on_ayirici.py`), yerel sınav (`yerel_sinav.py`), kayıp çizimi. |
| `ince_ayar/veri/` | Eğitim özeti, kayıp eğrisi, eğitimden önce ve sonra sınav cevapları, sınav parçaları, bağlantı kontrolü günlüğü. |
| `gorseller/` | Eğitim kaybı çizimi ve 8 soruluk sınavın ekran görüntüsü. |

## Sonuçlar

11 Aralık 2026, GTX 1660 Ti (6 GB) ekran kartlı bir bilgisayar.

| Ne | Sonuç |
| --- | --- |
| BİLGE arama | 8 soruda 8 doğru belge, soru başına yarım saniyeden kısa |
| BİLGE asistan, IQ4_XS (5,04 GB), belgelerle | 8 sorunun 5'i tam doğru, cevap başına 3 ile 6 saniye |
| BİLGE asistan, Q3_K_M (daha küçük) | 8 sorunun 4'ü |
| BİLGE asistan, belge vermeden | 8 sorunun 5'inde "Bu bilgi verilen belgelerde yok." |
| Kıyas: Google Gemma 3 4B, aynı düzenek | 8 sorunun 7'si |
| İnternet | Bağlantı kontrolünde 8 soru boyunca bütün bağlantılar 127.0.0.1 üzerinde, dış adres yok (`ince_ayar/veri/baglanti_kontrolu.txt`) |

Kaçırdıkları: E-12 alarmında teknik servisin dahili numarası, iadede yüzde 15 stoklama bedeli ve 10 iş günü, hidrolik bakımın toplam fiyatı (6.940 TL). Ayrıntı `olcum_sonuclari_bilge_IQ4_XS.md` dosyasında.

**İnce ayar** (`ince_ayar/veri/ozet_170329.json`): Google Cloud Run'da tek RTX PRO 6000 (96 GB) ile 372 adım, 18,2 dakika. Veri [WikiRAG-TR](https://huggingface.co/datasets/Metin/WikiRAG-TR)'den 5.951 örnek: her soruda doğru Vikipedi parçası ve alakasız parçalar; 274 soruda doğru parça yok ve beklenen cevap "Bu bilgi verilen belgelerde yok.". Modelin 9 milyar ağırlığı donuk kaldı; yalnız 47.185.920 parametrelik ek eğitildi (LoRA r=16). Ayrılan örneklerde kayıp 1,13'ten 0,80'e indi. Bizim şirketin belgeleri ve 8 soru eğitime girmedi.

![Eğitim kaybı](gorseller/kayip_egrisi.png)

## Nasıl çalıştırılır

Gerekenler:
- Python 3.12, CUDA'lı PyTorch ve `pypdf`.
- BİLGE arama modelinin kodu `transformers` 4.57.1, `sentence-transformers` 5.0.0 ve `huggingface_hub` 0.36.0 ile çalışıyor. Bunları ayrı bir klasöre kurduk: `pip install --target C:/araclar/bilge-paketler transformers==4.57.1 sentence-transformers==5.0.0 huggingface_hub==0.36.0`. `rag_arama.py` o klasörü yola ekliyor; yolu kendi bilgisayarınıza göre değiştirin.
- [llama.cpp](https://github.com/ggml-org/llama.cpp) (`llama-server`). Yolunu `LLAMA_SERVER` ortam değişkeniyle verin.
- Modeller Hugging Face'ten, lisans sayfası kabul edildikten sonra: [BILGEM-AI/Bilge-embedding-1B](https://huggingface.co/BILGEM-AI/Bilge-embedding-1B) (`C:/araclar/models/bilge-embedding-1b` klasörüne) ve eğitim için [BILGEM-AI/Bilge-9B-base](https://huggingface.co/BILGEM-AI/Bilge-9B-base).

Adımlar:
1. Belgelerde arama: `python rag_arama.py` (ya da `--soru "kendi sorun"`).
2. İnce ayar (isteğe bağlı, bulutta): `ince_ayar/bulut.sh` başındaki açıklamada sıra var: `yukle`, `izin`, `kur`, `calistir`, `bekle`, `indir`. Önce `PROJE`, `KOVA` ve WikiRAG-TR'nin `train.csv` dosyası için `VERI_CSV` ortam değişkenlerini verin, `ince_ayar/is.yaml` içindeki `KOVA_ADINIZ` yerine kendi kovanızın adını yazın. Hugging Face anahtarını buluta `ince_ayar/hf_anahtari_buluta_koy.bat` koyar; anahtar ekrana yazılmaz. İş eğitimden sonra modeli birleştirip GGUF'a çevirir ve sıkıştırır (Q3_K_M, IQ4_XS, Q4_K_M).
3. GGUF yaması: BİLGE'nin ön ayırıcısı (`bilge`) llama.cpp'ye 11 Aralık 2026'da eklendi. Kullandığımız b13171 sürümü onu tanımadığı için `python ince_ayar/gguf_on_ayirici.py giris.gguf cikis.gguf llama-bpe` ile en yakın ayara çevrilmiş bir kopya kullandık. Destekli sürümde gerek yok.
4. Asistan: `BILGE_GGUF=model.gguf python rag_cevap.py --model bilge` (8 soru), `--soru "kendi sorun"` ya da `--canli`.
5. Skor tablosu: `python olcum.py --model bilge`.

Ayarlar: sıcaklık 0, tekrar cezası 1,0 (1,1 cevapları bozdu), bağlam 2048, soru başına 4 parça, benzerlik eşiği yüzde 40 (altındaysa model hiç çağrılmaz, "belgelerde yok" denir).

## Lisanslar

- Kod MIT lisansıyla paylaşılıyor ([LICENSE](../LICENSE)).
- BİLGE modelleri TÜBİTAK BİLGEM'in bilge-community-1.0 lisansıyla: Bilge ile geliştirilmiştir, https://bilge.gov.tr/license. Lisans gereği türetilmiş model adı "Bilge-" ile başlamıyor; bizimki `bicalistir-asistan-9b`. Model dosyalarını bu depoda paylaşmıyoruz.
- Eğitim verisi WikiRAG-TR, Apache-2.0.
- llama.cpp, MIT.
