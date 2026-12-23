---
name: futbol-taktik-masasi
description: >-
  Futbol analizini videoya çevirir. (1) Verilen tek bir maç karesini (yayın ekran görüntüsü,
  tribünden fotoğraf) 3D sahneye dönüştürür: kamerayı ve oyuncuların sahadaki yerini hesaplar,
  donmuş anın etrafında döner, kalecinin gözünden ve topun arkasından gösterir, ofsayt
  çizgisini ölçüm payıyla çeker. (2) 3D sahne canlı odada konuşarak yönetilir: "kalecinin
  gözünden göster" denince kamera uçar.
  (3) Konuşma kaydından ya da yazılı analizden zaman damgalı animasyonlu taktik tahtası üretir:
  kadro, diziliş geçişi, koşu oku, boşluk, veri kartları. (4) Maç dosyasından tek komutla maç
  videosu yapar: istatistikler, kırılma anı ve golün 3D tekrarı, golün gerçek saatindeki ışıkla.
  Çıktı MP4 ve etkileşimli HTML. Kullanıcı taktik tahtası, maç analizi animasyonu, maç karesini
  3D yapma ("bunu üç boyuta çevir", "odayı aç"), ofsayt çizgisi, golün 3D tekrarı, kalecinin gözünden görüntü, maç istatistiği
  kartı ya da futbol analiz videosu istediğinde kullan.
---

# Futbol Taktik Masası

Dört iş yapar:

| İstek | Yol |
| --- | --- |
| "Bunu üç boyuta çevir", "şu maç karesini 3D yap" | [Maç karesinden 3D](#maç-karesinden-3d) |
| "Bunun videosunu çıkar" (fotoğraftan sahne kurulduysa) | Odada konuşulduysa [oturumun filmi](#canlı-oda-konuş-kamera-uçsun), konuşulmadıysa [aynı komuta `--render`](#maç-karesinden-3d) |
| "Odayı aç", "sahnenin içinde konuşarak gezeyim" | [Canlı oda](#canlı-oda-konuş-kamera-uçsun) |
| "Şu maçın videosunu yap" | [Tek komutla maç videosu](#en-kısa-yol-tek-komutla-maç-videosu) |
| "Bu konuşmayı taktik tahtasına çevir" | [4 adımlı akış](#4-adımlı-akış) |

Taktik tahtasında söylenen her şey o saniyede sahadadır:
- *"Kalede Ahmet"* denince Ahmet kaleye iner.
- *"3-5-2'ye dönersek"* denince takım rol yakınlığına göre yeni dizilişe kayar.
- *"Mehmet bu alana kaçmalı"* denince ok çizilir, Mehmet okun üstünde koşar.
- *"Burada boşluk oluşur"* denince alan taranır, içindeki rakipler dışarı açılır.
- *"Topla oynama yüzde 58"* denince istatistik kartı açılır, sayılar sayarak dolar.

## Maç karesinden 3D

Kullanıcı bir maç karesi verir; film karenin kendisiyle açılır, kamera fotoğraftan kopup sahaya iner. Ayrıntı, dosya biçimleri ve çekim listesi: [references/kareden3d.md](references/kareden3d.md). İşe başlamadan o sayfa okunur.

1. **Kamerayı ve oyuncuları bul.** Yarım dakika ile birkaç dakika sürer. Fotoğrafın dosya yolu gerekir; resim yalnız sohbete yapıştırıldıysa kullanıcıdan bir klasöre kaydedip yolunu vermesini iste. `<is>` klasörünü fotoğrafın yanında aç; "odayı aç" ve "videosunu çıkar" isteklerinde aynı klasörü kullan.
   ```bash
   python <skill>/scripts/kare_videosu.py mac.png -o <is>
   ```
2. **Görsellere bak ve düzelt. Bu adım atlanmaz**, yerleşimin doğruluğu buna bağlıdır.
   - `<is>/kare/kontrol.png`: çizgiler sahaya, mor çerçeve kaleye oturuyor mu?
   - `<is>/kare/parca_*.png`: her oyuncunun takımı, ayak noktası, duruşu, baktığı yön (sağ üstteki dört sayı yön değerleridir).
   - Pikselleri `foto_izgara.py` ile oku; `kontrol.png` büyütülmüş bir resimdir, kendi koordinatı fotoğrafınki değildir.
   - Eksik oyuncu, yanlış takım, ayak yeri → `<is>/duzeltme.json`. Olay, adlar, duruş ve yön, forma ayrıntısı → `<is>/plan.json`.
   - Vuran, kaleci ve topa yakın birkaç kişide eklem noktalarını da oku (`foto_izgara.py` ile piksel ızgaralı büyütme); duruşları fotoğraftakiyle aynı olur.
3. **Sahneyi kur, kontrol karelerine bak.**
   ```bash
   python <skill>/scripts/kare_videosu.py mac.png -o <is> --duzeltme <is>/duzeltme.json --plan <is>/plan.json
   ```
   Düzeltme ve plan hatırlanır: sonraki komutta yazılmazsa yine bunlar kullanılır. Önce `<is>/work/foto_3d.jpg`: üstte fotoğraf, altta aynı kameradan 3D. Oyuncular numaralı halkaların üstünde durmalı, aynı yöne bakmalı. Sonra `<is>/work/kontrol_ozet.jpg`.
4. **Film:** aynı komuta `--render`; çıktı `<is>/kare3d.mp4`. Tribün, vuruş ve file sesi hesapla üretilir. `--dikey` Short verir, `--konusma kayit.m4a` kamerayı kullanıcının sözüyle yönetir.

- **Ofsayt sorulursa** çekim listesine `ofsayt` girer: kamera sondan ikinci savunmacının tam hizasına iner, çizgiyi ve payını gösterir. Önce o savunmacının ve en öndeki hücumcunun ayak noktası büyütülüp düzeltilir ([kareden3d.md, bölüm 5](references/kareden3d.md)). Araç hakem kararı vermez.
- **Yer ve mesafe ölçülür; karenin öncesi ve sonrası temsilidir**, ekranda yazar. Kare vuruştan önceyse film ayağın topa değdiği anda durur; sonuç uydurulmaz.
- Oyuncu adı, sonuç ve skor yalnız birincil kaynakta varsa yazılır.
- Kare filmde görünür. Yayımlanacak videoda kullanıcının kendi fotoğrafı ya da lisansı izin veren bir fotoğraf kullanılır, künyesi yazılır. Kare gösterilmeden yalnız 3D için çekim listesinden `foto tara acil ser don` çıkarılır.

## Canlı oda: konuş, kamera uçsun

```bash
python <skill>/scripts/canli.py <is>              # maç karesinden kurulan sahne
python <skill>/scripts/canli.py <proje>/tekrar3d  # maç verisinden kurulan gol (`--tekrar hepsi` verildiyse klasör tekrar3d_01_<dakika>)
```

Tarayıcıda açılır, "Mikrofonla başla"ya basılır ve konuşulur: "etrafında dön", "dur", "kalecinin gözünden göster", "geri sar", "yavaş çekimde oynat", "topun arkasından bak", "yağmur yağsın", "9 numarayı işaretle", "kaleciyle top arasını ölç", "ofsayt çizgisini çek". Aynı komutlar Enter ile yazılır; fareyle gezilir. Tam liste: `python <skill>/scripts/soz_kamera.py`.

- **Komut oda açık kaldıkça bitmez, arka planda çalıştır.** Çıktıda `Canlı oda: http://127.0.0.1:8123/` ve `Ses modeli hazır` görününce kullanıcıya sayfadaki "Mikrofonla başla"ya basmasını, tarayıcı sorarsa mikrofona izin vermesini söyle. Kullanıcı bitti demeden kapatma.
- Ses bu bilgisayardan çıkmaz. Ekran kartı gerekir.
- **Mikrofon yerel konuşma modeli ister** (`faster-whisper-small`, 484 MB). Model yoksa oda açılır ama komutlar yalnız yazılır. Oda ilk kez açılmadan modele bakılır; eksikse kullanıcıya söylenip indirilir.
- **Oturumun filmi iki komuttur.** Oturumun sesi saklanır: `canli.py <is> --film` aynı konuşmadan film projesini `<is>/canli/film` içine kurar. MP4 için ardından ekrana yazdığı `render_al.py … --render` komutunu da çalıştır.

## En kısa yol: tek komutla maç videosu

Kullanıcı yalnız "şu maçın videosunu yap" diyorsa bu yolu kullan. Senaryo yazma, kod yazma. Aşağıdaki komutları sırayla çalıştır ve çıktıyı kullanıcıya aynen göster. Komut yapay zeka kullanmaz; maç dosyasından tahtayı, veri kartlarını kurar, kırılma anını bulur, o golün 3D tekrarını kurar ve tek MP4 verir. 

0. **Kurulumu doğrula.** Eksik varsa [paketin README'sindeki](https://github.com/JeoKeci/bicalistir/tree/main/futbol-taktik-masasi) adımlarla tamamla. Whisper modeli bu yol için gerekmez.
   ```bash
   python <skill>/scripts/ayarlar.py --kontrol
   ```
1. **Maçı bul.** Ücretsiz BSD anahtarı gerekir. Anahtar yoksa kullanıcıdan https://sports.bzzoiro.com/ adresinden almasını iste. Anahtarı kullanıcı kendisi `BZZOIRO_API_KEY` ortam değişkenine ya da `ayarlar.json` dosyasına (`"bzzoiro_api_key"`) yazsın. Sohbete yapıştırmasını isteme, anahtarı ekrana basma.
   ```bash
   python <skill>/scripts/mac_videosu.py --ara "Fenerbahçe" --lig 11
   ```
   Listeden maçın kimliğini (ID) kullanıcıya seçtir.
2. **Videoyu yap.** Birkaç dakika sürer; 3D tekrar en uzun bölümdür. Ekran kartı zayıfsa `--motor eski` basit figürlü, hızlı tekrarı kullanır.
   ```bash
   python <skill>/scripts/mac_videosu.py --mac <ID> -o <proje>
   # anahtar yoksa, elle doldurulmuş dosyayla (şablon: examples/mac_verisi_sablon.json)
   python <skill>/scripts/mac_videosu.py --dosya <mac_verisi.json> -o <proje>
   ```
   - Çıktı `<proje>/mac_videosu.mp4`. İçinde yalnız tribün, vuruş ve file sesi vardır (hesapla üretilir; istenmezse `--saha-sesi yok`), anlatım yoktur. Önizleme `<proje>/tahta/onizleme.html`.
   - 3D golün ışığı ve havası golün gerçek saatinden ve maç dosyasındaki havadan gelir; elle seçmek için `--isik gece|aksam|gunduz` ve `--hava acik|parcali|bulutlu|yagmurlu`.
   - Komut "zorunlu eksik" diye durursa eksikleri kullanıcıya sor, `mac_verisi_dogrula.py <dosya> --doldur alan=değer --kaynak "..."` ile yaz ve 2. adımı tekrarla. Sayı uydurma.
   - 3D tekrar varsayılan olarak maçın kırılma anındaki golü kurar: `kirilma_ani.py` adayları kuralla puanlar, golü olan ilk adayın tekrar önerisi kullanılır ve ekranda "KIRILMA ANI" yazar. Adaylar ve kaynaklı nedenleri `<proje>/kirilma_adaylari.json` dosyasına yazılır, nedenler terminalde de görünür; kullanıcı anlatırken bunları okuyabilir. Hiçbir adayda şut kaydı olan gol yoksa tahtanın vurguladığı gol kurulur. Maçın bütün golleri için `--tekrar hepsi` (kırılma anı tam uzunlukta, öbürleri 10–12 saniye; render gol başına birkaç dakika). Başka gol için `--tekrar <dakika>` (uzatmada `90+5` gibi; aynı dakikada iki gol varsa `--tekrar-oyuncu <ad>` da), tekrarsız için `--tekrar yok`. İstenen gol kurulamazsa komut nedenini yazıp durur.
   - Şut haritası, oran kartı ve büyük sayı kazanan takımı gösterir (beraberlikte daha çok şut atanı). Öbür takım istenirse `--odak-takim home` ya da `--odak-takim away`.
   - Sağ üstte kanal adı istenirse `--marka "Kanal adı"` ya da `ayarlar.json` içinde `"marka"`. Verilmezse yer boş kalır.
3. **Sesi ekle.** Kullanıcı videoyu izlerken maçı kendi sesiyle anlatıp kaydeder (telefon ya da mikrofon, wav/mp3/m4a). Sonra:
   ```bash
   python <skill>/scripts/mac_videosu.py -o <proje> --ses <kayıt>
   ```
   Çıktı `<proje>/mac_videosu_sesli.mp4`. Kullanıcı konuşurken tribün kısılır. Ses videodan uzunsa son kare bekler.

Bu yolda ekrana giren her sayı maç dosyasından gelir. Oyuncu yerleri ve koşular temsilidir, ekranda yazar.

## Ne zaman kullanılır
- Sesli ya da yazılı bir futbol analizi otomatik taktik masası animasyonuna çevrilecekse.
- Kadro sayımı, diziliş kıyası, koşu/boşa kaçış oku, boşluk tarama, pas/üçgen ya da gol canlandırması gerekiyorsa.
- Bir maç karesi 3D sahneye çevrilecekse ya da bir gol 3D tekrarla gösterilecekse.
- Maç istatistiği, şut haritası ya da oyuncu kartı ekrana gelecekse (kaynağı belli sayılarla).
- Hem 16:9 (uzun analiz, yeşil ekran bindirme) hem 9:16 (Shorts) çıktı gerekebilir.

## Ortam ve ayarlar
- **Python:** komutlardaki `python`, kurulumda açılan sanal ortamın Python'udur (3.11 veya üstü; `requirements.txt` orada kurulu). Tam yolu `~/.futbol-taktik-masasi/python.txt` dosyasında tek satırdır: önce onu oku, her komutta o yolu kullan. Dosya yoksa kurulum bitmemiştir; [paketin README'sindeki](https://github.com/JeoKeci/bicalistir/tree/main/futbol-taktik-masasi) Adım 0–6 yapılır.
- Araç ve model yolları (ffmpeg, ffprobe, yerel Whisper modeli, HyperFrames komutu) sırasıyla şunlardan çözülür:
  1. Ortam değişkenleri (`TAKTIK_FFMPEG`, `TAKTIK_FFPROBE`, `TAKTIK_WHISPER_MODEL`, `TAKTIK_MODELLER_KLASORU`, `TAKTIK_HF_KOMUT`, `TAKTIK_HF_WORKERS`)
  2. `ayarlar.json`: `TAKTIK_AYARLAR` ile gösterilen dosya; yoksa çalışma klasörü → skill klasörü → üst klasör → `~/.futbol-taktik-masasi/ayarlar.json`
  3. Sistem `PATH` ve varsayılan HyperFrames komutu (`npx --yes hyperframes@0.9.25`).
- Kurulumun hazır olduğunu tek komutla doğrula:
  ```bash
  python <skill>/scripts/ayarlar.py --kontrol
  ```
- 3D bölümler ekran kartı ister. Betikler ses, fotoğraf ya da kare göndermez; konuşma çözümü yerel `faster-whisper` modeliyle CPU'da çalışır.
- **İki anlatım yolu desteklenir:**
  - **Kendi ses kaydın:** Mikrofon kaydını doğrudan `ses_coz.py` ile çöz.
  - **Dış seslendirme aracı:** Herhangi bir seslendirme/TTS aracından ürettiğin `.wav`/`.mp3` dosyasını aynı şekilde `ses_coz.py`'den geçirip kelime zamanlarını al, derleme ve render'a `--audio` ile bağla. (Klon ses / harici TTS anahtarları bu skill'in parçası değildir.)
- Aşağıda `<skill>` bu klasör, `<proje>` işin çalışma klasörüdür.

## 3D gol tekrarı ve kırılma anı

- **[Kırılma anı bulucu](references/kirilma_ani.md):** `scripts/kirilma_ani.py <proje>/mac_verisi.json -o <proje>/kirilma_adaylari.json` maçın kırılma anı için 2–3 aday çıkarır. Adaylar goller, oyuncu değişiklikleri, kartlar, VAR kayıtları ve momentum dönüşlerinden gelir; her neden dosyadaki alanıyla yazılır. Ortalamalar ve puan yalnız sıralama içindir, ekrana konmaz. Hangi adayın anlatılacağına kullanıcı karar verir.
- **[3D tekrar](references/tekrar3d.md):** `scripts/tekrar3d.py <proje>/mac_verisi.json --kirilma <proje>/kirilma_adaylari.json -o <proje>/tekrar3d` seçilen golü 3D filme çevirir: yayın kamerası, donmuş anın etrafında dönüş, topun arkası, kalenin arkası, kalecinin gözü, sevinç. Şut noktası, kale izdüşümü, dakika, asist, xG ve kadro kaynaklıdır; oyuncu yerleri ve koşular temsilidir, ekranda sürekli "TEMSİLİ CANLANDIRMA" yazar.
- Maç dosyasında golün pas zinciri (`events[].sequence`) varsa top kaynağın gösterdiği yerden çıkar. Penaltı, korner, direkt serbest vuruş ve kendi kalesine gol kendi dizilişiyle kurulur.
- Kontrol karelerinin saniyelerini `tekrar3d.py` sonunda yazar; o komut aynen kullanılır.
- Uzatma dakikası: `--tekrar 90+5` ve `tekrar3d.py --dakika 90+5`.
- Golcünün sevinci dakikaya göre değişir; elle seçmek için `tekrar3d.py --sevinc diz|ucak|zipla`. Kısa biçim: `--kisa 0`.
- Motorun dosyaları, ölçüleri, lisansları: [references/stadyum_motoru.md](references/stadyum_motoru.md).

## Maç yayını ve kartlar

- [Maç saati, tekrar, kamera ve taktik araçları](references/yayin.md): gerçek veriden otomatik skor ve değişiklikler, kaynakta varsa dakika bazlı momentum ve birikimli xG, doğrulanmış hedefi olan vuruşta durdurma ve ağır çekim. Maçın tamamında oyuncu takibi yoksa yerleşim ve pas yolu temsili diye belirtilir.
- **Odak takım:** kartlar kazanan takımı gösterir. `mac_senaryo_uret.py --odak-takim home|away` ile değişir. Öne çıkan oyuncu oyuna sonradan girenlerden de seçilebilir.
- **Kendi kalesine gol:** şut haritasında, şut ve xG toplamlarında sayılmaz (kaynak da saymaz); büyük sayı kartında "kendi kalesine: 1" diye yazar.
- **xG:** birikimli grafik ile kartlar aynı sayıyı, kaynağın takım toplamını yazar. Şutların tek tek toplamı bundan farklı çıkabilir; doğrulayıcı bunu uyarı olarak söyler.
- **Kanal adı** sabit değil; `--marka` ya da `ayarlar.json` içindeki `"marka"`.
- **Eski dosyalar:** v1.5–v1.7 ile çekilmiş `mac_verisi.json` çalışır ama pas zinciri, saat ya da hava taşımayabilir. Hepsini almak için maç `kaynak_bzzoiro.py` ile yeniden çekilir.

## 4 adımlı akış

### Adım 0 (isteğe bağlı): gerçek maç verisinden otomatik başla (`mac_verisi.json`)
Kullanıcı belirli bir maçın gerçek kadrosu, istatistikleri, xG'si ve şut haritasıyla video istiyorsa önce tek kaynak dosyası `mac_verisi.json` hazırlanır. Şema: [references/mac_verisi_semasi.md](references/mac_verisi_semasi.md), elle doldurma şablonu: `examples/mac_verisi_sablon.json`.

1. **Veriyi çek veya şablonu kopyala:**
   ```bash
   # Bzzoiro Sports Data v2 (ücretsiz token: BZZOIRO_API_KEY; Trendyol Süper Lig = --lig 11)
   python <skill>/scripts/kaynak_bzzoiro.py --ara "Fenerbahçe" --lig 11
   python <skill>/scripts/kaynak_bzzoiro.py --event-id <ID> -o <proje>/mac_verisi.json
   ```
   - `kaynak_bzzoiro.py`, ortalama oyuncu pozisyonu boş gelirse önce `/heatmaps/` dokunma noktalarının ortalamasını hesaplar; o da yoksa `avg_pos: null` bırakır. Doğrulanmış diziliş ve kadro bulunmadığında ilgili takım tahtaya yerleştirilmez.
   - Bzzoiro'nun şut `x` koordinatı hedef kaleye uzaklık olduğu için otomatik `u = 100 - x` dönüşümü uygulanır.
2. **Doğrula ve boş/eksik verileri kullanıcıya sor (KRİTİK KURAL):**
   ```bash
   python <skill>/scripts/mac_verisi_dogrula.py <proje>/mac_verisi.json --json
   ```
   - **`eksik_alanlar` boş değilse ASLA sayı uydurma ve kayıtsız sıfırı gerçekmiş gibi ekrana basma.**
   - Sohbet ortamında (Claude/Antigravity) `eksik_alanlar` listesindeki soruları kullanıcıya tek bir kısa listede sor. Kullanıcı elle değer ve kaynak verirse şu komutla işle:
     ```bash
     python <skill>/scripts/mac_verisi_dogrula.py <proje>/mac_verisi.json --doldur team_stats.possession=54-46 --kaynak "TFF / Maç özeti, 13.12.2026"
     ```
   - Terminalden doğrudan çalıştıran kullanıcı için etkileşimli mod: `python <skill>/scripts/mac_verisi_dogrula.py <proje>/mac_verisi.json --tamamla`.
   - Kullanıcı bir eksik için "geç" derse o alan `null` kalır ve ilgili kart/satır senaryodan temizce çıkarılır.
3. **Tahta ve veri kartlarını otomatik kur:**
   ```bash
   python <skill>/scripts/mac_senaryo_uret.py <proje>/mac_verisi.json -o <proje>/taktik_senaryo.json --theme isometric-25d --aspect 16:9
   ```
   - Veri uygunsa 22 oyuncu, forma deseni, diziliş (varsa ortalama pozisyon kayması), istatistik kıyası, şut haritası, oran kutusu, oyuncu kartı ve büyük sayı kartı tek komutta `taktik_senaryo.json` olarak çıkar; her kartın altında birincil kaynak satırı otomatik yazar. Ardından Adım 3–4'e geçilir (ya da konuşma kaydı varsa Adım 1–2 ile zamanlanır).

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
- Hazır 14 diziliş: [templates/formations.json](templates/formations.json). Örnekler `examples/` altında. 13 olay tipinin ve beş kartın hepsini tek senaryoda görmek için: `examples/demo_tam_ozellik.json` (diziliş geçişinde `overrides`, rakibin otomatik id'leri `away_lb_1` gibi, `caption_fixes`).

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
- Gömülü ve harici bileşenlerin lisans bilgileri `LISANSLAR.md` dosyasında, 3D varlıkların kaynağı `templates/stadyum3d/VARLIK_LISANSI.md` dosyasındadır.
- `examples/mac_verisi_sablon.json` kurgusal örnektir; gerçek maç için kopyasındaki bütün değerler değiştirilir. Bzzoiro anahtarı yalnız kullanıcının bilgisayarında durur, sohbete ya da projeye yazılmaz.
