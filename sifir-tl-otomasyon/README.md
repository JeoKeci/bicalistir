# 0 TL 7/24 Otomatik Haber & Dikey Video Sistemi

[Ana sayfa](../README.md) | Video: ["Sırrımı Paylaşıyorum" Diyip Sunucu Satıyorlar! Aynı Yapay Zekâ Otomasyonunu 0 TL'ye Kurdum](https://youtu.be/_AWXvvezVw0)

> **Sıfır kiralık sunucu (VPS), sıfır aylık ses klonlama aboneliği, sıfır satış ortaklığı (affiliate) linki.**

Bu depo, resmi duyuru sayfalarını ve RSS/Atom akışlarını **bilgisayarınız kapalıyken bile 7/24 ücretsiz** takip eden, yeni gelişme çıktığında **Telegram** üzerinden anında bildirim gönderen ve kendi bilgisayarınızda **0 TL** maliyetle dikey (`9:16`) video üreten açık kaynak başlangıç şablonudur.

---

## Mimari (3 Ücretsiz Parça)

1. **7/24 Gözcü, GitHub Actions (`0 TL`):**
   - Deponun kökündeki `.github/workflows/kontrol.yml` her saat bir kez çalışır (saat başından 17 dakika sonra; GitHub saat başlarında zamanlanmış işleri geciktirebiliyor).
   - `takip.py` hiçbir harici kütüphane istemez (yalnız Python standart kütüphanesi).
   - **Açık (public) depoda** GitHub'ın standart çalıştırıcıları ücretsiz.
   - **Özel (private) depoda** ücretsiz planın aylık 12 dolarlık dahil kullanımı var (Linux'ta dakikası 0,006 dolar, yani yaklaşık 2.000 dakika). GitHub her çalıştırmayı tam dakikaya yuvarladığı için saatte bir çalışma ayda yaklaşık 720 dakika sayılır.
   - Kaynak: [GitHub Actions faturalandırma](https://docs.github.com/en/billing/concepts/product-billing/github-actions), [çalıştırıcı fiyatları](https://docs.github.com/en/billing/reference/actions-runner-pricing).
2. **Anlık Haberci, Telegram Botu (`0 TL`):**
   - `@BotFather` ile ücretsiz bot oluşturursunuz.
   - Anahtarlar kodun içine yazılmaz; **GitHub Secrets** üzerinden güvenle okunur.
3. **Yerel Üretim Atölyesi, Kendi Bilgisayarınız (`0 TL`):**
   - **Ses:** Kendi sesinizi klonlamak için yerel açık kaynak modeller (örn. Chatterbox Multilingual V3 / VoxCPM2) veya ekran kartınız yoksa ücretsiz `edge-tts` / kendi mikrofon kaydınız. (`edge-tts`, Microsoft Edge'in sesli okuma servisini kullanan resmî olmayan bir istemci; internet ister.)
   - **Video:** `video_uret.py` (Pillow + FFmpeg) canlı ses dalgalı, animasyonlu ve altyazılı `1080×1920` MP4 videosunu saniyeler içinde üretir.

---

## Kurulum (5 Dakika)

### 1. Depoyu kendi GitHub hesabınıza alın (Fork / Clone)
Bu depoyu **Fork** edin (ya da kendi yeni deponuza kopyalayın). Gözcünün dosyaları bu klasörde (`sifir-tl-otomasyon/`), iş akışı ise deponun kökünde (`.github/workflows/kontrol.yml`). Yalnızca bu klasörü yeni bir deponun köküne kopyalarsanız, `kontrol.yml` içindeki `sifir-tl-otomasyon/` yollarını silin.

### 2. Telegram Botu açın (Ücretsiz)
1. Telegram'da `@BotFather` yazıp `/newbot` komutuyla botunuzu oluşturun ve **Bot Token** değerini alın.
2. Botunuza bir mesaj atın, ardından `@userinfobot` üzerinden kendi **Chat ID** numaranızı öğrenin.
3. GitHub deponuzda **Settings → Secrets and variables → Actions → New repository secret** yolundan iki gizli anahtar ekleyin:
   - `TELEGRAM_BOT_TOKEN`
   - `TELEGRAM_CHAT_ID`

### 3. Takip etmek istediğiniz kaynakları düzenleyin
Bu klasördeki `sources.json` dosyasına istediğiniz RSS/Atom akışını veya resmi duyuru sayfasını ekleyin:

```json
{
  "kaynaklar": [
    {
      "ad": "Anthropic Duyuruları",
      "tur": "anthropic_news",
      "url": "https://www.anthropic.com/news",
      "maks": 10
    },
    {
      "ad": "Claude Code Sürümleri",
      "tur": "rss",
      "url": "https://github.com/anthropics/claude-code/releases.atom",
      "maks": 5
    }
  ]
}
```

### 4. GitHub Actions'ı etkinleştirin
GitHub deponuzda **Actions** sekmesine girin, `0 TL Saatlik Kaynak Gözcüsü` iş akışını seçip **Run workflow** ile ilk testi yapın. Bundan sonra bilgisayarınız kapalıyken de saatte bir çalışır.

- **İlk çalıştırma** mevcut yazıları bildirim göndermeden "görüldü" sayar; Telegram'a yalnız bundan sonra çıkan yeni yazılar gelir.
- **60 gün kuralı:** Açık depolarda 60 gün boyunca hiçbir etkinlik olmazsa GitHub zamanlanmış iş akışlarını kendiliğinden kapatır ([GitHub belgesi](https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows)). Yeni yazı yakalandığında iş akışı `gorulenler.json` dosyasını güncellediği için bu genelde olmaz. Kapanırsa **Actions** sekmesinden yeniden etkinleştirin.

### 5. Kendi bilgisayarınızda 0 TL video üretin
Ön koşul: Python 3.10+, `pip install pillow`, ve sisteminizde kurulu **FFmpeg**. Komutları bu klasörün içinden çalıştırın (`cd sifir-tl-otomasyon`).

```bash
# Yerel klonladığınız (veya kendi kaydettiğiniz) sesle dikey video üretme:
python video_uret.py --haber ornek_haber.json --wav ses.wav --cikti out/duyuru.mp4
```

Ekran kartınız yoksa ve ücretsiz hazır Türkçe nöral ses kullanmak isterseniz (`pip install edge-tts`):

```bash
python video_uret.py --haber ornek_haber.json --motor edge --cikti out/duyuru.mp4
```

---

## Güvenlik ve Dürüstlük Notları
- **Açık port / root VPS yok:** İnternete açık kontrol paneli ya da sınırsız yetkili başıboş ajan kurmaz.
- **Sırlar güvende:** Token ve Chat ID hiçbir zaman kodun veya `gorulenler.json` dosyasının içine yazılmaz.
- **YouTube gerçekçiliği:** Tamamen otomatik, insan dokunuşu olmayan şablonik videolar YouTube'un *özgün olmayan içerik* (eski adıyla "tekrar eden içerik") kuralına takılabilir; bu tür içerik para kazanmaya uygun sayılmıyor ([YouTube kanal para kazanma politikaları](https://support.google.com/youtube/answer/1311392?hl=tr)). Bu sistemi "tek tıkla pasif gelir makinesi" olarak değil, haberi ilk yakalayıp ham kurgu yükünü dakikalara indiren bir **ön hazırlık asistanı** olarak kullanın; son yorumu ve kontrolü mutlaka siz yapın.

---

Lisans: MIT, ayrıntılar deponun kökündeki [LICENSE](../LICENSE) dosyasında. Hazırlayan: **Bi' Çalıştır (`@bicalistir`)**
