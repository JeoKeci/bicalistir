# Laftan anlayan araba: ESP32-S3'te 1 MB'lık Türkçe yapay zeka

[Ana sayfa](../README.md) | [Videoyu izle](https://youtu.be/RM4p752FSAQ) | [Tarayıcıda dene](https://jeokeci.github.io/bicalistir/esp32-araba/sanal_araba/)

[Bi' Çalıştır](https://www.youtube.com/@bicalistir) kanalındaki ESP32 serisinin araba bölümü. Kod bilmiyorum; hepsini Claude'la kurdum. Araba Türkçe bir cümleyi alıyor, içindeki 1 MB'lık model cümleyi komuta çeviriyor, araba yapıyor. İnternet yok; sensörler engeli görünce beyne sormadan frene basıyor.

Araban yoksa da olur: [sayfayı aç](https://jeokeci.github.io/bicalistir/esp32-araba/sanal_araba/) ya da `sanal_araba/index.html` dosyasını indirip çift tıkla. Aynı model tarayıcının içinde çalışır, yazdığın hiçbir yere gitmez.

## İçindekiler

| Klasör | İçinde |
| --- | --- |
| `beyin/` | Eğittiğimiz model (`arabakomut.bin`) ve kelime parçalayıcısı (`arabakomut_tok.bin`) |
| `cip/` | Kartın yazılımı (ESP-IDF projesi), seri porttan komut gönderen `araba.py` |
| `cip/pc_deneme/` | Aynı karar kodunun bilgisayarda sınaması: sahte araba, sahte sensörler |
| `egitim/` | Cümleleri üreten program, eğitim betiği, eğitim günlüğü; `sinav/` içinde sınavın 100 cümlesi, beklenen komutlar ve beynin verdiği cevaplar |
| `sanal_araba/` | Tarayıcıda açılan araba ve kaynağı |

## Beyin

260 bin parametreli küçük bir dil modeli (64 boyut, 5 katman, 512 parçalık sözlük), dosyası 1.046.300 bayt. Mimari Andrej Karpathy'nin [llama2.c](https://github.com/karpathy/llama2.c) projesinden.

| Cümle | Modelin yazdığı |
| --- | --- |
| elektrikler kesildi galiba, göz gözü görmüyor | `isik yak` |
| kaplumbağa gibisin, akşama kadar varamayacağız | `hiz hizli` |
| ışığı mavi yap, bir metre ilerle, arkanı dön, bir metre daha ilerle | `isik mavi; ileri 1 m; sag 180; ileri 1 m` |
| mutfağa gidip ocak açık mı diye kontrol et | `yapamam` |

- **Eğitim:** 1.174.148 cümle, GTX 1660 Ti ekran kartında 1.495 saniye. Cümleleri `sozler.py` ve `uret.py` üretiyor; ikisini de Claude yazdı.
- **Sınav:** 100 cümle; 40'ını ben söyledim, 60'ını Gemini yazdı. Dosya sınava kadar kilitliydi, eğiten yapay zeka bakmadı. Beyin 96, cümlede kelime arayan sıradan program 74. Eğitimde birebir geçmeyen 83 cümlenin 79'u doğru. Cümleler `egitim/sinav/` içinde; `node sanal_araba/denetle/sinav.mjs` hepsini beyne yeniden sorar, birkaç saniye sürer.
- **Çipte hız:** sınav cümlelerinde ortalama 244 ms.
- **Geçersiz komut çıkamaz:** modelin yazdığı her parça komut kalıbına uyuyor mu diye denetleniyor (`cip/main/kalip.c`).

SHA-256:

```
a700e0014e26e5733b4a6d422a953f3de751d30e3eb291fc18fafae0545a36af  arabakomut.bin
01394baf6fbc8a6f56d5fbbf58f313f7ba0f9c59f9c9f1c0ce7a0c954996535f  arabakomut_tok.bin
```

## Bağlantılar

Kart: ESP32-S3, 16 MB flash, 8 MB PSRAM (N16R8).

| Parça | Bağlantı |
| --- | --- |
| I2C hattı (bütün sensörler) | SDA 3, SCL 14, 3V3, GND |
| İki lazer mesafe sensörü (VL53L0X) | I2C. Sol gözün XSHUT bacağı PCF8574'ün P3'üne: bu tel olmadan ikisi aynı adreste kalır |
| PCF8574 | I2C |
| Denge sensörü (MPU6050 ya da MPU6500) | I2C, 0x68 |
| Akım sensörü (INA219) | I2C, 0x40. Vin+ motor pilinin artısına, Vin- motor sürücünün VCC'sine |
| Motor sürücü (DRV8833) | sağ motor 41 ve 42, sol motor 47 ve 21, EEP 3V3 |
| 12'li ışık halkası (WS2812) | veri 38, 5V |
| Motor pilinin gerilimi | pil artısı → 100K → GPIO 2 → 47K → GND |

Motorların pili ile kartın pili ayrı, GND ortak. En az bir mesafe sensörü şart: hiç yoksa araba ileri gitmez, "mesafe sensörü yok" der. Denge ve akım sensörü takılı değilse araba yine gider, dönüşünü ve yolunu daha kaba tahmin eder.

## Kurmak

1. `cip/main/web.c` içindeki `AG_SIFRE` satırına kendi şifreni yaz.
2. ESP-IDF v5.5.6 ortamında: `cd cip`, `idf.py set-target esp32s3`, `idf.py build`, `idf.py -p COM3 flash`.
3. Telefonu arabanın kendi Wi-Fi ağına bağla, http://192.168.4.1 adresini aç, cümleni yaz.

**Önce tekerler havadayken dene.** Motorlardan biri ters dönüyorsa `cip/main/kart.c` içindeki `YON` değişir. Hız, dönüş ve fren ayarları telefon sayfasındaki ayar bölümünden değişir, kartta saklanır.

## Dürüst sınırlar

- Sohbet etmez, yalnız araba komutlarını bilir. Yapamayacağı şeye "yapamam" der, bazen yanılır.
- Arabada mikrofon yok; cümle telefondan yazı olarak gider.
- Nereye gittiğini teker hızından ve denge sensöründen hesaplar; harita çıkarmaz, oda bilmez.
- Üç dakikalık gezintide 25 engelden döndü, iki kez çarptı. İnce masa ayağını ve sensörün altında kalan alçak şeyleri görmeyebilir. Yanından ayrılma.

## Lisans

Bu deponun lisansı MIT. İçindeki başkalarının işi: llama2.c (MIT, Andrej Karpathy), VL53L0X sürücüsü (MIT, Pololu; ST'nin API'sine dayanır), WS2812 kodu (ESP-IDF örneğinden uyarlandı), three.js (MIT, sayfanın içinde).

Sayfadaki kedi Tekir kanalın maskotu ve bu lisansın dışında: sayfayı olduğu gibi kullanabilirsin, Tekir'i başka bir işte kullanma.
