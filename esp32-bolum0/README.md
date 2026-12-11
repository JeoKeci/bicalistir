# ESP32-S3'te internetsiz Türkçe yapay zekâ ve Wi-Fi radarı (Bölüm 0)

[Ana sayfa](../README.md) | Video: [Kendi Yapay Zekâmı 1.138 TL'lik Çipe Kurdum (İnternet Yok)](https://youtu.be/-JLFMyyaNu8)

[Bi' Çalıştır](https://www.youtube.com/@bicalistir) kanalındaki **Yerel Yapay Zekâ Merdiveni**'nin ilk basamağı. Kod bilmiyorum; hepsini Claude'la kurdum. Bu klasörde videodaki iki deneyin kodları, eğittiğimiz üç model ve ölçümlerin ham çıktıları var:

1. **Kendi Türkçe yapay zekâm:** 1 MB'lık üç dil modeli kartın içinde, internetsiz çalışıyor. Biri Türkçe masal yazıyor, biri Tekir adlı kedinin masallarını, biri de Türkçe ev komutunu JSON'a çevirip karttaki ışığı yakıyor.
2. **Kamerasız Wi-Fi radarı:** ESPectre yüklü kart, evdeki Wi-Fi sinyalindeki değişimden hareketi algılıyor.

## İçindekiler

| Klasör | İçinde |
| --- | --- |
| `cip/` | Kartın yazılımı (ESP-IDF projesi) ve bilgisayar tarafı betikler: `sohbet.py` (karta yaz, cevabı gör), `seri_komut.py`, ölçüm betikleri, model paketleyici `paketle.py`. Bu yazılım Wi-Fi'ı ve Bluetooth'u hiç açmaz. |
| `modeller/` | Eğittiğimiz üç model ve iki kelime parçalayıcı. |
| `egitim/` | Veri çekme, hazırlama, eğitim, karta aktarma, örnek üretme ve ölçüm betikleri; 60 Tekir masalı ve ev komutu veri üreteci. |
| `radar/` | ESPectre yüklü karta Wi-Fi bilgisini veren betik, canlı radar ekranı ve ham Wi-Fi verisi (CSI) şelalesi. |
| `test_seti/` | Merdivenin her basamağında aynı kalan, 8 Aralık 2026'da dondurulmuş test seti (T1–T5). |
| `bagimsiz_test/` | Başka bir yapay zekânın (Gemini) yazdığı 49 komutluk bağımsız ev komutu kümesi ve denetimi. |
| `sonuclar/b0/` | Bu bölümün ham ölçüm çıktıları. |

## Modeller

Üçü de aynı yapıda: 64 boyut, 5 katman, 8 dikkat başı (4 KV), 512 parçalık sözlük, 512 parça bağlam. Her biri 260.032 parametre, dosyası 1.056.540 bayt.

| Dosya | Ne yapar | Nasıl eğitildi |
| --- | --- | --- |
| `masal_tr.bin` | Kısa Türkçe masal yazar | [TinyStories_Turkish](https://huggingface.co/datasets/esat-krky/TinyStories_Turkish)'ten 200.000 masalla sıfırdan, 20.000 adım; GTX 1660 Ti'de yaklaşık 3 saat |
| `tekir.bin` | Kahramanı Tekir olan masallar yazar | `masal_tr`'nin üstüne Claude'a yazdırılan 54 Tekir masalıyla ek eğitim; karttaki model 50. adım |
| `evkomut.bin` | Türkçe ev komutunu JSON'a çevirir (oda, cihaz, işlem, renk) | `evkomut_uret.py`'nin ürettiği komutlarla sıfırdan, 4.000 adım |

Kelime parçalayıcılar: `tok512_tr` (iki masal modeli) ve `tok512_ev` (ev komutu). SHA-256:

```
8fd8902ebd2e9e07ca9b43d58ca582eff61a2ead4a6a95fa3e49daf0c6b2e1c3  tekir.bin
6f3eacfc9984d7549c5633955a83ad2ca7b318501c6f594c07e684010ecc9252  masal_tr.bin
8ad3d951a057a615482091624bf75dc901220640a4d96d0235acb22f60ae4866  evkomut.bin
46ffb10ee67a0651f9683e48b596d6aa4564cc40b57e969d1fa8eb09a3c406ea  tok512_tr.bin
3a6e67ae35af56b7ab0786153289bf2ed559cec7ced0e6818e6293861d795e22  tok512_ev.bin
```

## Ölçümler (8–9 Aralık 2026, bu kart ve bu bilgisayar)

- **Çipte hız:** saniyede ~38 kelime parçası.
- **Türkçe masal puanı:** 3/5. Ben ve Claude ayrı ayrı puanladık; Claude hangi modelin yazdığını bilmeden. (`sonuclar/b0/T1_*`)
- **Ev komutu:** 20 sabit komutta 20/20, çipte komut başına ortalama 373 ms. Gemini'nin yazdığı 49 komutta 35/49; eğitim verisinde olmayan 37 komutta 24/37. (`T2_*`, `EK_gemini_*`)
- **Needle 2** (45 milyon parametre, 13,7 MB), aynı 20 komut: Türkçe 1/20, İngilizce 12/20. Komut başına ortalama ~44 sn (Türkçe), ~30 sn (İngilizce). (`T2_needle2_cip_*`)
- **Wi-Fi radarı** (ESPectre 3.2.2): saniyede ~100 ölçüm, ölçüm başına 56 alt kanal. Dış internet ~2 dakika kesikken de çalıştı.

**Dürüst sınırlar:** 1 MB'lık model bazen anlamsız masallar yazıyor. Ev komutu modeli, eğitimde görmediği söyleyişlerde zorlanıyor. Radar hareketi görüyor, varlığı değil: kıpırdamadan duran birini görmüyor ve hareketin nerede olduğunu bilmiyor.

## 1. Karttaki Türkçe yapay zekâ

**Donanım:** ESP32-S3, 16 MB flash ve 8 MB PSRAM (N16R8 modül). Bizim kartta WS2812 RGB ışık GPIO 48'de; sizinkinde başka bir bacaktaysa `cip/main/led.c`'yi değiştirin. Konsol, kartın USB-UART girişinden 115200 hızında.

ESP-IDF v5.5.6 ortamında (port adı sizde farklı olabilir):

```
cd cip
idf.py set-target esp32s3
idf.py build
idf.py -p COM3 flash
python -I paketle.py tekir=../modeller/tekir.bin,../modeller/tok512_tr.bin masal_tr=../modeller/masal_tr.bin,../modeller/tok512_tr.bin evkomut=../modeller/evkomut.bin,../modeller/tok512_ev.bin
python -m esptool --chip esp32s3 -p COM3 -b 460800 write_flash 0x200000 modeller.bin
python -I sohbet.py --port COM3
```

Paketteki ilk model açılışta yüklenir. İsterseniz Karpathy'nin İngilizce masal modelini de ekleyebilirsiniz: [stories260K](https://huggingface.co/karpathy/tinyllamas/tree/main/stories260K)'dan `stories260K.bin` ile `tok512.bin`'i indirip komuta `masal_en=indirilenler/stories260K.bin,indirilenler/tok512.bin` ekleyin.

Karta yazılanlar: düz satır, seçili modele göre masalın başlangıcı ya da ev komutu olur. `/liste` paketteki modelleri gösterir, `/model evkomut` model değiştirir, `/olc` hız ölçer, `/tohum <n>` örnekleme tohumunu ayarlar, `/led <renk|kapat>` ışığı yönetir, `/yardim` hepsini listeler.

## 2. Kendi modelini eğit

Python, PyTorch, NumPy ve SentencePiece gerekir. Eğitim kodu [karpathy/llama2.c](https://github.com/karpathy/llama2.c)'nin `model.py`, `tokenizer.py` ve `export.py` dosyalarını kullanır: depoyu klonlayın ve `LLAMA2C` ortam değişkeniyle yerini gösterin. Komutlar `egitim/` içinden çalıştırılır.

```
python -I veri_cek.py      # TinyStories_Turkish'i indirir (TINYSTORIES_TR, varsayılan veri/TinyStories_Turkish)
python -I hazirla.py       # kelime parçalayıcı + eğitim dosyaları (Tekir masalları dahil)
python -I egit.py --adim 20000 --deger_her 1000 --cikti ciktilar/tr260k
python -I ornek.py ciktilar/tr260k
```

Tekir ek eğitimi ve ev komutu modelinin gerçek ayarları `egit.py`'nin başında yazıyor. Ev komutu verisi `evkomut_uret.py` ile üretilir. Üreteç, test setindeki 20 komutu ve onlara çok benzeyen cümleleri eğitimden çıkarır. Bir modeli karta götürmek için: `aktar.py` (eğitim kaydı → `.bin`), sonra yukarıdaki `paketle.py`.

## 3. Wi-Fi radarı

1. Karta [ESPectre](https://github.com/francescopace/espectre)'yi kendi deposundaki talimatlarla yükleyin (biz native 3.2.2 sürümünü kullandık).
2. Kartı kendi USB girişinden (USB-OTG yazan) bağlayın. `python improv_wifi.py COM4` ağ adınızı ve şifrenizi gizli sorar; bunlar ekrana ve dosyaya yazılmaz, yalnız kablodan karta gider. Kartın yerel IP adresi `radar/cihaz.json`'a yazılır.
3. `python radar_canli.py`: canlı radar ekranı. Kayıtlar `radar/kayitlar/` altına gider. Tuşlar: `V` ekran kaydı, `Boşluk` işaret, `K` yeniden ayar, `Esc` çıkış.
4. `python csi_selale.py`: 56 alt kanalın ham sinyal şelalesi. Bu akış açıkken ESPectre'nin hareket algılaması durur ve kapanınca kart yeniden ayar yapar. Radar çekiminden sonra açın.

Radar betikleri yalnız Python'un standart kitaplığını kullanır. `improv_wifi.py`'nin ise pyserial'e ihtiyacı var. Ekran kaydı (`V` tuşu) Windows'ta ffmpeg'in gdigrab girişiyle yapılır; ffmpeg PATH'te değilse yerini `FFMPEG` ortam değişkeniyle verin.

## Lisanslar ve kaynaklar

- Bu klasördeki kod, deponun [MIT lisansıyla](../LICENSE) paylaşılıyor.
- `cip/main/llama2.c` ve `llama2.h`, Andrej Karpathy'nin [llama2.c](https://github.com/karpathy/llama2.c)'sindeki `run.c`'den uyarlandı (MIT, `cip/LICENSE-llama2c`).
- Eğitim verisi: [esat-krky/TinyStories_Turkish](https://huggingface.co/datasets/esat-krky/TinyStories_Turkish) (CDLA-Sharing-1.0). Modeller bu veriyle eğitildi; verinin koşulları için bağlantıya bakın.
- [ESPectre](https://github.com/francescopace/espectre) (GPL-3.0): kodu bu depoda yok, radar betikleri ona yerel ağdan bağlanıyor.
- Needle 2: Cactus Compute (Apache-2.0) ve [andrisgauracs/needle-2-esp32](https://github.com/andrisgauracs/needle-2-esp32) (Apache-2.0). Bu depoda yalnız bizim ölçüm sonucumuz var.
- Wi-Fi'la yer bulma: Geng, Huang, De la Torre, ["DensePose From WiFi"](https://arxiv.org/abs/2301.00250), Carnegie Mellon University.

Kart internetsiz, ben kodsuz. Bi' çalıştır bakalım.
