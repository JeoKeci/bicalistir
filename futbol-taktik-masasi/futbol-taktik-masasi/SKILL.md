---
name: futbol-taktik-masasi
description: >-
  Konuşma kaydından (ses/video) veya yazılı futbol analiz metninden zaman damgalı,
  otomatik animasyonlu taktik masası (2D koyu kokpit, krem taktik defteri veya 2.5D
  izometrik saha) üretir. Oyuncuları söylendikçe tek tek sahaya dizer, dizilişler
  arası akıcı geçiş yapar (4-3-3 -> 3-5-2), koşu/kaçış okunu çizip oyuncuyu ok üstünde
  koşturur, boşalan alanları canlı tarayıp rakipleri dışa çeker, maç istatistiklerini
  veri kartlarıyla (istatistik kıyası, şut haritası, oyuncu kartı, büyük sayı) gösterir,
  maç dosyasından kırılma anı adaylarını kaynaklı nedenleriyle bulur, seçilen golü 3D yayın
  tekrarına çevirir ve hem etkileşimli HTML önizleme hem HyperFrames MP4 video çıktısı verir. Maç
  dosyasından tek komutla, yapay zekâ gerektirmeden maç analiz videosu da yapar. Kullanıcı
  konuşmaya göre taktik tahtası, maç analizi animasyonu, maç istatistiği kartları, maçın
  kırılma anı veya futbol analiz videosu istediğinde kullan.
---

# Futbol Taktik Masası

Analistin konuşmasını (ses/video) ya da yazılı analizini, söylenen her şeyin o saniyede tahtada olduğu bir taktik masası videosuna çevirir:
- *"Kalede Ahmet"* denince Ahmet kaleye iner.
- *"3-5-2'ye dönersek"* denince takım rol yakınlığına göre yeni dizilişe kayar.
- *"Mehmet bu alana kaçmalı"* denince ok çizilir, Mehmet okun üstünde koşar.
- *"Burada boşluk oluşur"* denince alan taranır, içindeki rakipler dışarı açılır.
- *"Topla oynama yüzde 58"* denince istatistik kartı açılır, sayılar sayarak dolar.

## En kısa yol: tek komutla maç videosu

Kullanıcı yalnız "şu maçın videosunu yap" diyorsa bu yolu kullan. Senaryo yazma, kod yazma. Aşağıdaki komutları sırayla çalıştır ve çıktıyı kullanıcıya aynen göster. Komut yapay zekâ kullanmaz; maç dosyasından tahtayı, veri kartlarını kurar, kırılma anını bulur, o golün 3D tekrarını kurar ve tek MP4 verir. Komutları `requirements.txt` kurulu sanal ortamın Python'uyla çalıştır.

0. **Kurulumu doğrula.** Eksik varsa paketin kökündeki `README.md` adımlarıyla tamamla. Whisper modeli bu yol için gerekmez.
   ```bash
   python <skill>/scripts/ayarlar.py --kontrol
   ```
1. **Maçı bul.** Ücretsiz BSD anahtarı gerekir. Anahtar yoksa kullanıcıdan https://sports.bzzoiro.com/ adresinden almasını iste. Anahtarı kullanıcı kendisi `BZZOIRO_API_KEY` ortam değişkenine ya da `ayarlar.json` dosyasına (`"bzzoiro_api_key"`) yazsın. Sohbete yapıştırmasını isteme, anahtarı ekrana basma.
   ```bash
   python <skill>/scripts/mac_videosu.py --ara "Fenerbahçe" --lig 11
   ```
   Listeden maçın kimliğini (ID) kullanıcıya seçtir.
2. **Videoyu yap.** 19 Aralık denemesinde 65 saniyelik video 2 dakika 15 saniyede çıktı. Süre bilgisayara göre değişir.
   ```bash
   python <skill>/scripts/mac_videosu.py --mac <ID> -o <proje>
   # anahtar yoksa, elle doldurulmuş dosyayla (şablon: examples/mac_verisi_sablon.json)
   python <skill>/scripts/mac_videosu.py --dosya <mac_verisi.json> -o <proje>
   ```
   - Çıktı `<proje>/mac_videosu.mp4`, sessiz. Önizleme `<proje>/tahta/onizleme.html`.
   - Komut "zorunlu eksik" diye durursa eksikleri kullanıcıya sor, `mac_verisi_dogrula.py <dosya> --doldur alan=değer --kaynak "..."` ile yaz ve 2. adımı tekrarla. Sayı uydurma.
   - 3D tekrar varsayılan olarak maçın kırılma anındaki golü kurar: `kirilma_ani.py` adayları kuralla puanlar, golü olan ilk adayın tekrar önerisi kullanılır ve ekranda "KIRILMA ANI" yazar. Adaylar ve kaynaklı nedenleri `<proje>/kirilma_adaylari.json` dosyasına yazılır, nedenler terminalde de görünür; kullanıcı anlatırken bunları okuyabilir. Hiçbir adayda şut kaydı olan gol yoksa tahtanın vurguladığı gol kurulur. Başka gol için `--tekrar <dakika>`, tekrarsız için `--tekrar yok`.
3. **Sesi ekle.** Kullanıcı videoyu izlerken maçı kendi sesiyle anlatıp kaydeder (telefon ya da mikrofon, wav/mp3/m4a). Sonra:
   ```bash
   python <skill>/scripts/mac_videosu.py -o <proje> --ses <kayıt>
   ```
   Çıktı `<proje>/mac_videosu_sesli.mp4`. Ses videodan uzunsa son kare bekler.

Bu yolda ekrana giren her sayı maç dosyasından gelir. Oyuncu yerleri ve paslar temsilidir, ekranda yazar.

## Ne zaman kullanılır
- Sesli ya da yazılı bir futbol analizi otomatik taktik masası animasyonuna çevrilecekse.
- Kadro sayımı, diziliş kıyası, koşu/boşa kaçış oku, boşluk tarama, pas/üçgen ya da gol canlandırması gerekiyorsa.
- Maç istatistiği, şut haritası ya da oyuncu kartı ekrana gelecekse (kaynağı belli sayılarla).
- Hem 16:9 (uzun analiz, yeşil ekran bindirme) hem 9:16 (Shorts) çıktı gerekebilir.

## Ortam ve ayarlar
- Komutlar `requirements.txt` bağımlılıklarının kurulu olduğu **Python sanal ortamıyla** çalıştırılır (Python 3.11 veya üstü).
- Araç ve model yolları (ffmpeg, ffprobe, yerel Whisper modeli, HyperFrames komutu) sırasıyla şunlardan çözülür:
  1. Komut satırı `--ayar <dosya>`
  2. Ortam değişkenleri (`TAKTIK_AYARLAR`, `TAKTIK_FFMPEG`, `TAKTIK_FFPROBE`, `TAKTIK_WHISPER_MODEL`, `TAKTIK_MODELLER_KLASORU`, `TAKTIK_HF_KOMUT`, `TAKTIK_HF_WORKERS`)
  3. `ayarlar.json` (çalışma klasörü → skill klasörü → üst klasör → `~/.futbol-taktik-masasi/ayarlar.json`)
  4. Sistem `PATH` ve varsayılan HyperFrames komutu (`npx --yes hyperframes@0.9.25`).
- Kurulumun hazır olduğunu tek komutla doğrulayın:
  ```bash
  python <skill>/scripts/ayarlar.py --kontrol
  ```
- Ses ve kareler dışarı gönderilmez. Konuşma çözümü yerel `faster-whisper` modeliyle CPU (`int8`) üstünde çalışır.
- **İki anlatım yolu desteklenir:**
  - **Kendi ses kaydın:** Mikrofon kaydını doğrudan `ses_coz.py` ile çöz.
  - **Dış seslendirme aracı:** Herhangi bir seslendirme/TTS aracından ürettiğin `.wav`/`.mp3` dosyasını aynı şekilde `ses_coz.py`'den geçirip kelime zamanlarını al, derleme ve render'a `--audio` ile bağla. (Klon ses / harici TTS anahtarları bu skill'in parçası değildir.)
- Aşağıda `<skill>` bu klasör, `<proje>` işin çalışma klasörüdür.

## 4 adımlı akış

### Adım 1: sesi kelime zamanlarıyla çöz
```bash
python <skill>/scripts/ses_coz.py <ses_veya_video> -o <proje>/transkript_kelime.json --isimler "Greenwood, Muriqi, Kanté, Trabzonspor"
```
- Model varsayılan olarak `faster-whisper-large-v3-turbo`'dur (CPU `int8`); yoksa `faster-whisper-small` kullanılır (`--model turbo|small|<klasor>` ile seçilebilir).
- `--isimler` ile oyuncu ve takım adları modele ipucu olarak verilir. Adlar Whisper'da en çok bozulan kelimelerdir, her zaman verilmeli.
- Uzun kayıttan kesit almak için `--start 47 --end 78 --save-clip <proje>/kesit.wav` kullanılır. Kelime zamanları kesitin başına göredir; videoda o kesit kullanılır.
- Çıktılar:
  - `.json`: altyazı ve derleyici bunu okur.
  - `.txt`: her kelime `kelime(saniye)` biçiminde; senaryo yazarken saniyeler buradan okunur.
- Otomatik düzeltmeler:
  - Sessizlikten sonraki ilk kelimenin erkene kayan başlangıcı düzeltilir. Ham değer `s_ham` alanında kalır.
  - Sondaki tek harflik uydurma segmentler atılır.
  - `Greenwood` + `'a` gibi ayrı gelen ekler ve `4` + `-4` + `-2` gibi bölünen diziliş/skorlar birleştirilir (`4-4-2`).
- Girdi yalnız yazılı metinse cümle sürelerini ~130 kelime/dk (≈2,15 kelime/sn) ile hesapla.

### Adım 2: senaryoyu yaz (`taktik_senaryo.json`)
Transkripti cümle cümle okuyup olay zaman çizelgesini yaz. Önce şu ikisini oku:
- Şema, koordinat sistemi ve 13 olay tipi: [references/dsl_semasi.md](references/dsl_semasi.md)
- Türkçe kalıp → olay eşlemesi ve mevki koordinatları: [references/turkce_taktik_sozluk.md](references/turkce_taktik_sozluk.md)
- Hazır 12 diziliş: [templates/formations.json](templates/formations.json). Örnekler `examples/` altında. 13 olay tipinin ve beş kartın hepsini tek senaryoda görmek için: `examples/demo_tam_ozellik.json` (diziliş geçişinde `overrides`, rakibin otomatik id'leri `away_lb_1` gibi, `caption_fixes`).

**Zamanlama kuralları**
1. **Oyuncu sayımı (`place_player`):** oyuncu, adının söylendiği kelimenin saniyesinde (`.txt`'teki değer) iner.
2. **Diziliş (`set_formation`):** diziliş adı söylendiği an başlar, `duration` 1,1–1,5 sn olur. Rozet kendiliğinden güncellenir.
3. **Ok üstünde koşu (`run_arrow`):** `follow_arrow: true` verilir. Ok önce çizilir (`arrow_draw_sec` ~0,5), sonra oyuncu okun eğrisi üstünde koşar. Yolun ilk noktası `"auto"` olursa oyuncunun o anki yeri kullanılır.
4. **Boşluk (`highlight_zone`):** *"boşluk oluşuyor / boşalan aralık"* cümlesinde `clear_opponents: true` verilir; alandaki rakipler dışarı açılır.
5. **Temizlik (`clear_overlays`):** yeni faza geçerken eski ok ve taramalar kapatılır. Aynı anda en fazla 3 ok ve 2 taralı alan olur; doğrulayıcı aşınca uyarır.
6. **Tempo:** 8–15 saniyede bir görsel değişim olmalı. 15 saniyeyi aşan boşlukta doğrulayıcı uyarır.
7. **Altyazı:** elle yazılmaz; derlerken `--transkript` verilir (Adım 3). Yanlış yazılmış adlar senaryonun kökünde `"caption_fixes": {"Grimhut": "Greenwood"}` ile düzeltilir.
8. **Not:** `_` ile başlayan alanlar not sayılır (`"_not": "..."`); motor ve doğrulayıcı onları yok sayar.
9. **Veri kartı (`data_card`):** sayı konuşmada söylendiği saniyede açılır, `duration` 4–5 sn olur.
   - Türler: `stat_compare` (iki takım kıyası), `big_number`, `waffle` (100 kutuluk oran), `shot_map`, `player_card`. Alanlar: [references/dsl_semasi.md](references/dsl_semasi.md) §3.13. Örnek: `examples/demo_veri_kartlari.json`.
   - Her kartta `kaynak` olur. Ekrana yalnız birincil kaynakta birebir bulunan sayı konur; kaynağı olmayan sayıyla kart yapılmaz.
   - İki kart üst üste binmez. Kart açıkken tahta kararır; `scrim: false` ile kapatılır.
   - Sayılar Türkçe biçimde çıkar (1,84 · 112,4). `prefix`/`suffix` ile `%` ya da `" km"` eklenir.

Etiketler kendiliğinden yerleşir, koordinatla uğraşılmaz:
- Oyuncu adları, ok ve üçgen yazıları pullara, balonlara ve birbirlerine binmez.
- Vurgu balonu verilen `offset`'te durur; bir oyuncuyu örtecekse en yakın boş yana kayar.
- Kalabalıkta önce otomatik mevki etiketleri (`LCB`, `Stoper`...) gizlenir. O an anlatılan oyuncunun adı hep görünür.

Forma ve odak:
- Forma deseni `teams.home.pattern` (`solid`, `stripes`, `hoops`, `halves`, `sash`) ve ikinci renk `color2` ile verilir. Kulüp logosu ve oyuncu fotoğrafı yoktur; forma rengi, deseni ve numara yeter.
- Otomatik odak varsayılan olarak açıktır: o an ok, pas, bağlantı ya da balonla anlatılan oyuncu öne çıkar, öbürleri kararır. Kapatmak için `meta.auto_focus: false`.

### Adım 3: doğrula ve derle
```bash
python <skill>/scripts/senaryo_dogrula.py <proje>/taktik_senaryo.json
python <skill>/scripts/derle.py <proje>/taktik_senaryo.json -o <proje>/derleme --audio <ses> --transkript <proje>/transkript_kelime.json [--theme dark-cockpit|tactical-notebook|isometric-25d] [--aspect 16:9|9:16] [--chroma]
```
- **HATA** varsa derleme durur; sıfır hataya kadar düzelt.
- **UYARI**ları da oku. Şunları yakalar:
  - yazım hatalı alan adı (`folow_arrow` → `follow_arrow`?) ve geçersiz stil;
  - aynı anda çok ok ya da alan, uzun durgunluk;
  - çakışan altyazı;
  - ses ile `meta.duration` uyuşmazlığı;
  - 12 kişilik diziliş sürçmesi (`4-4-3`) hata verir. Konuşmacı bunu bilerek örnek veriyorsa `allow_invalid_count: true` verilir; o zaman oyuncular kaymaz, yalnız rozet görünür.
- `derle.py` iki çıktı verir:
  1. `<proje>/derleme/onizleme.html`: tarayıcıda sesle senkron önizleme. Oynat, sar ve tema değiştirilebilir. Sahaya tıklayınca `[u, v]` koordinatı panoya kopyalanır.
  2. `<proje>/derleme/hf/`: deterministik HyperFrames projesi.

### Adım 4: kontrol kareleri, sonra render
```bash
python <skill>/scripts/render_al.py <proje>/derleme --snapshots auto
```
- Önce HyperFrames `lint` çalışır, hata varsa durur.
- `auto`, her olayın oturduğu anı seçer: ok çizilmiş, koşu bitmiş, alan taranmış, pas varmış. Elle saniye de verilebilir (`--snapshots 2,8,15`).
- `<proje>/derleme/work/kontrol_ozet.jpg` açılıp bakılır:
  - oyuncu doğru yerde ve doğru saniyede mi;
  - ok ve alan anlatılanla aynı mı;
  - altyazıdaki adlar doğru yazılmış mı.
- Sorun varsa senaryo düzeltilir ve Adım 3'ten tekrarlanır. **Bütün kontroller render'dan önce yapılır.**

Kareler tamamsa final video alınır:
```bash
python <skill>/scripts/render_al.py <proje>/derleme --render --audio <ses> -o <proje>/out/taktik_video.mp4
```
- Görüntü sessiz render edilir, ses sonra eklenir: −14 LUFS, ses kısaysa video kesilmez. `--draft` hızlı taslak verir, yüklemek için değildir.
- **Final render'dan sonra ajan videoyu izlemez ve kontrol turu yapmaz.** Yalnız ses miksi ve teslim kalır; videoyu kullanıcı izler.
- Yükleme, yayına alma ya da paylaşım yalnız kullanıcı o iş için açıkça isterse yapılır.

## Temalar
| Tema | Stil | En iyi kullanım |
| --- | --- | --- |
| `dark-cockpit` | Koyu arduvaz `#0B1114`, limon `#D4FF2A`, buz mavisi `#4DA6FF`, kırmızı `#FF4D4D` | Modern veri + taktik analizi (16:9 ve 9:16) |
| `tactical-notebook` | Kareli krem kâğıt, el çizimi çizgiler, fosforlu tarama | 9:16 Shorts taktik özeti |
| `isometric-25d` | 2.5D eğimli yeşil saha, oyuncu gölgeleri | Pozisyon / gol canlandırma |
| `--chroma` | `#00B140` yeşil ekran zemin | Analistin kendi kamerasının üstüne bindirme |

## Sorun giderme ve kurulum
- Herhangi bir araç veya model eksikse önce `python <skill>/scripts/ayarlar.py --kontrol` çıktısına bak.
- Ayrıntılı kurulum, model indirme ve ajanlara ekleme adımları paketin kökündeki `README.md` dosyasındadır.
- Gömülü ve harici bileşenlerin lisans bilgileri `LISANSLAR.md` dosyasındadır.

## v1.5 · Gerçek maçtan önizleme

examples/mac_verisi_sablon.json kurgusal örnektir. Kendi maçın için kopyadaki bütün örnek değerleri değiştir. Hazır veri dosyasıyla API anahtarı gerekmez. Canlı veri için Bzzoiro hesabındaki anahtarı yalnız kendi bilgisayarında BZZOIRO_API_KEY ortam değişkenine koy. Sohbete veya projeye yazma. Sağlayıcının kullanım koşullarını kontrol et.

```text
python scripts/kaynak_bzzoiro.py --ara Fenerbahçe --lig 11
python scripts/kaynak_bzzoiro.py --event-id MAÇ_ID -o mac_verisi.json
python scripts/mac_verisi_dogrula.py mac_verisi.json --json
python scripts/mac_senaryo_uret.py mac_verisi.json -o taktik_senaryo.json
python scripts/derle.py taktik_senaryo.json -o derleme
```

Eksik alanları doğrula veya atla. Çıktı `derleme/onizleme.html`. Maç saati, durdurma, yavaş tekrar, kamera takibi, şematik çizimler ve grafikler [yayın rehberinde](references/yayin.md).

## v1.6 · Kırılma anı ve 3D tekrar

[Kırılma anı bulucu](references/kirilma_ani.md). `scripts/kirilma_ani.py <proje>/mac_verisi.json -o <proje>/kirilma_adaylari.json` komutu maçın kırılma anı için 2-3 aday çıkarır. Adaylar goller, oyuncu değişiklikleri, kartlar, VAR kayıtları ve momentum dönüşlerinden gelir. Her neden dosyadaki alanıyla (`events`, `momentum`, `xgflow`, `shots`) yazılır. Ortalamalar ve puan yalnız sıralama içindir, ekrana konmaz. Hangi adayın anlatılacağına kullanıcı karar verir.

[3D yayın tekrarı](references/tekrar3d.md). `scripts/tekrar3d.py <proje>/mac_verisi.json --dakika <dk> -o <proje>/tekrar3d` komutu golü 11 saniyelik 3D tekrar sahnesine çevirir (`--kirilma <proje>/kirilma_adaylari.json` ile bulucunun önerdiği gol de seçilebilir). Şut noktası, kale izdüşümü, dakika, asist, xG ve kadro kaynaklıdır. Oyuncu yerleri ve koşular temsilidir; ekranda sürekli "TEMSİLİ CANLANDIRMA" yazar. three.js `templates/tekrar3d/` içinde gelir (MIT).

Türkçe harfler için Inter ve JetBrains Mono `templates/fonts/` içinde gelir (SIL Open Font License 1.1, lisans metinleri aynı klasörde).
