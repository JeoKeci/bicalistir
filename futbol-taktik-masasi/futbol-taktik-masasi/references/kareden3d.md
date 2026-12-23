# Maç karesinden 3D (v2.0)

Tek bir maç karesi verilir: yayın ekran görüntüsü ya da tribünden çekilmiş fotoğraf. Araç kamerayı saha çizgilerinden hesaplar, oyuncuları metre cinsinden yerlerine koyar ve sahneyi 3D stadyumda kurar. Film karenin kendisiyle açılır, kamera fotoğraftan kopup sahaya iner: donmuş anın etrafında döner, kalecinin gözünden bakar, topun arkasından gider, sonunda aynı kareye geri döner.

## Sıra

`<skill>` bu skill'in klasörü, `<is>` işin çalışma klasörü. Her adım öncekinin bulduğunu kullanır; kamera boşuna yeniden aranmaz.

```bash
# 1. Kamera ve oyuncular bulunur, kontrol görselleri yazılır, komut durur
python <skill>/scripts/kare_videosu.py mac.png -o <is>

# 2. Görsellere bak, düzeltmeleri ve planı yaz; sahne kurulur, kontrol kareleri çıkar
python <skill>/scripts/kare_videosu.py mac.png -o <is> --duzeltme <is>/duzeltme.json --plan <is>/plan.json

# 3. Kareler tamamsa film (sesiyle birlikte) ya da canlı oda
python <skill>/scripts/kare_videosu.py mac.png -o <is> --duzeltme <is>/duzeltme.json --plan <is>/plan.json --render
python <skill>/scripts/kare_videosu.py mac.png -o <is> --duzeltme <is>/duzeltme.json --plan <is>/plan.json --canli
```

Verilen `--duzeltme` ve `--plan` dosyaları `<is>` klasöründe hatırlanır: sonraki komutta yazılmazsa yine kullanılır. İstenmezse `--duzeltme yok` ya da `--plan yok` yazılır.

`--dikey` 9:16 çıktı verir. `--cekim`, `--konusma`, `--taslak`, `--sessiz` aşağıda.

**2. adım atlanmaz.** Araç kamerayı çoğu karede kendisi bulur ama oyuncuların bir bölümünü kaçırır, takımı ya da hakemi karıştırabilir, duruşları hiç yazmaz. Yerleşimin doğru olması ajanın kontrol görsellerine bakmasına bağlıdır.

## Hangi kare olur

- Ceza alanı çizgileri, kale ya da orta yuvarlak seçilebilmeli. Düz çim üstünde yakın plan oyuncu karesi olmaz.
- Büyük kare daha iyidir: 1280 pikselden dar karede uzaktaki oyuncular birkaç piksel kalır.
- Yayın kamerası, kale arkası ve tribün açıları çalışır. Kamera çok alçaksa (yaklaşık 8 metrenin altı) sahanın gerçek bombesi uzaktaki yerleri kaydırır; araç uyarır.
- Telefonla çekilmiş fotoğrafın döndürme bilgisi dikkate alınır; düzeltilmiş kopyası `<is>/kare/<ad>_duz.png` olarak yazılır, pikseller ondan okunur.

**Hak konusu:** kare filmde görünür. Yayın görüntüsünün ve ajans fotoğraflarının sahibi vardır; yayımlanacak videoda kullanıcının kendi çektiği ya da lisansı buna izin veren fotoğraf kullanılır ve künyesi `plan.json` içindeki `kunye` alanına yazılır. Kare gösterilmeden yalnız 3D sahne istenirse çekim listesinden `foto`, `tara`, `acil`, `ser` ve `don` çıkarılır: `--cekim "yorunge:kaleci goz:kaleci top tepe"`.

## 1. Kontrol görselleri

`<is>/kare/` içinde:

| Dosya | Ne için bakılır |
| --- | --- |
| `kontrol.png` | Camgöbeği çizgiler sahadaki çizgilere, mor çerçeve kaleye oturuyor mu? Kale direkleri hesapta kullanılmaz; mor çerçevenin oturması bağımsız sağlamadır. Turuncu `e1, e2…` oyuncu sayılmayan lekeler, sarı `t1, t2…` top adaylarıdır. |
| `parca_*.png` | Her oyuncunun büyütülmüş, numaralı görüntüsü. Sarı ayak çizgisi ayağın yere değdiği yerde mi? Takım, forma numarası, duruş ve yön buradan okunur. Sağ üstteki dört sayı o oyuncunun `yon` değerleridir: üstteki fotoğrafta uzağa, alttaki kameraya, yandakiler sola ve sağa bakarken. |
| `kusbakisi.png` | Yukarıdan yerleşim. Eksik ya da üst üste binen oyuncu burada görülür. Köşedeki pusula `yon` yönleridir. |

**Pikseli `kontrol.png`'nin görüntü koordinatından okuma.** O resim fotoğrafın büyütülmüşüdür; kenarındaki sarı cetvel fotoğrafın kendi pikselini gösterir. En güvenlisi ızgaralı büyütmedir:

```bash
python <skill>/scripts/foto_izgara.py mac.png -o izgara.png --kare <is>/kare/kare.json --id 9,24   # oyuncu numarasıyla
python <skill>/scripts/foto_izgara.py mac.png -o izgara.png 440,440,530,500                        # x0,y0,x1,y1
```

Kamera güveni `yuksek`, `orta` ya da `dusuk` olur. `dusuk` ise komut durur, `duzeltme.json` ile nokta verilir. Komutun yazdığı **TAHMİN** satırı, gözle doğrulanıp düzeltmeye yazılması gerekenleri sayar: ışık, forma renkleri, hangi takımın hücum ettiği.

## 2. `duzeltme.json`: yerler, takımlar, kamera

Sırayla gidilir, yoksa oyuncu numaraları kayar:

1. Düzeltmesiz çalıştır, `kontrol.png`'ye bak.
2. Çizgiler oturmuyorsa **yalnız** `kamera.noktalar` yaz (birbirinden uzak 4–6 nokta), yeniden çalıştır. Skor kutusu ya da logo oyuncu sanıldıysa üstünü `yoksay` ile kapat.
3. Oyuncular: fazlaları `sil`, eksikleri `ekle`, sarı ayak çizgisi ayakta değilse `px` ver.
4. `takimlar`, `isik` ve `top` yaz.
5. Aynı klasöre yeniden çalıştır; TAHMİN satırı ve açıklayamadığın UYARI kalmayana kadar sürdür. Kamera saklanır, bu turlar kısa sürer.

Pikseller fotoğrafın kendi pikselidir. Hepsi isteğe bağlı:

```json
{
  "kamera": {"noktalar": [{"px": [812, 431], "saha": "ceza_on_sol"}, {"px": [640, 300], "xyz": [52.5, 0, -20.16]}]},
  "takimlar": {"degistir": true, "a": {"forma": "#b5322a", "sort": "#232a40", "corap": "#9c2f28"}},
  "oyuncular": [
    {"id": 7, "px": [336.5, 272.5]},
    {"id": 17, "takim": "h"},
    {"id": 18, "sil": true},
    {"ekle": true, "takim": "b", "px": [198, 334]},
    {"ekle": true, "takim": "a", "aday": 1, "px": [544, 391]},
    {"id": 8, "kutu": [320, 236, 352, 275]},
    {"ekle": true, "takim": "kb", "px": [472, 474], "havada": true, "duzlem": {"x": 51.5}},
    {"id": 9, "x": -30.5, "z": -1.2}
  ],
  "top": {"px": [441.5, 419.5], "duzlem": {"x": 48.2}},
  "isik": "gunduz",
  "yoksay": [[60, 30, 330, 80]]
}
```

- **Kamera noktaları:** 4–6 nokta yeter, birkaç piksel kayık olabilir; araç çizgilere kendisi oturtur. Nokta adları: `python kare3d.py --noktalar`. İki kale birden görünüyorsa ya da hiç kale görünmüyorsa saha ters kurulabilir; `"kamera": {"cevir": true}` onu 180° döndürür.
- **Takımlar:** `a` hücum eden, `b` savunan, `ka` ve `kb` kaleciler, `h` hakem. `a` ile `b` ters çıktıysa `"degistir": true`. Forma, şort ve çorap rengini fotoğraftan gözle oku; araç bulduğu renge çimi karıştırabilir.
- **Ayak noktası (`px`):** iki ayağın ortası, yere değdiği yer. Havadaki oyuncuda gövdenin ortası verilir, `havada` ve `duzlem` ile derinliği söylenir (kale çizgisi x = 52,5).
- **Eksik oyuncu:** `ekle` ile ayağın `px`'i verilir. Turuncu bir lekeyse `aday` da yazılır, `px` yine gerekir: leke çoğu kez yalnız gövdedir ya da yanındaki çizgiyle birleşmiştir, ayak yeri altından alınırsa oyuncu metrelerce uzağa düşer. Eklenen oyuncu sıradaki boş numarayı alır (araç 15 kişi bulduysa listedeki sırayla 16, 17…); `id` ile kendin de verebilirsin. Yan yana duran ikisi tek kutuda kaldıysa her birine `kutu` (`[sol, üst, sağ, alt]`) verilir.
- **Top:** `px` topun ortasıdır. Yerdeyse yalnız `px`, havadaysa `yukseklik` (m) ya da `duzlem`. Karede top yoksa `{"sil": true}`.
- Numaralar başka bir çalıştırmadan kalmışsa komut "oyuncu numaraları kaymış" der ve durur; `kontrol.png`'ye bakıp yeniden numarala.
- Dünya ölçüsü: metre, saha merkezi (0, 0), görünen kale x = +52,5. Yön (`yon`): 0 = görünen kaleye bakıyor, 90 = +z tarafına, 180 = öteki kaleye. Fotoğraftaki bakışı elle çevirme; her oyuncunun dört değeri `parca_*.png`'de yazar.

## 3. `plan.json`: olay, kişiler, görünüş

```json
{
  "baslik": "Penaltı anı",
  "kunye": "Fotoğraf: Ad Soyad / Wikimedia Commons, CC BY 4.0",
  "olay": {"tur": "penalti", "vuran": 9, "kaleci": 24, "ayak": "sol", "elPx": [447.5, 461]},
  "takimlar": {"a": {"renk2": "#f2c230", "yazi": "#ffd21f"}, "kb": {"forma": "#17191d", "eldiven": "#ff6a2b"}},
  "oyuncular": [
    {"id": 9, "ad": "Putellas", "no": 11, "yakin": true, "eklem": {"kafa": [431, 326], "omuzR": [418, 336]}, "yerde": "R"},
    {"id": 5, "px": [287, 166], "durus": "kos:0.35", "yon": -20},
    {"id": 17, "px": [849, 320], "durus": "dur", "yon": 90}
  ]
}
```

**Olay** (`olay`), yalnız şut ya da penaltı anıysa verilir:

| Alan | Anlamı |
| --- | --- |
| `tur` | `penalti` ya da `sut` |
| `vuran`, `kaleci` | `kare.json`'daki numara ya da oyuncunun fotoğraftaki yeri: `[419, 356]` |
| `ayak` | `sag` / `sol` |
| `vurusYeri` | `[x, 0.11, z]`; penaltıda penaltı noktasıdır, yazılmaz |
| `sonuc` | `kurtaris` (varsayılan) ya da `gol`. Kare vuruştan önceyse **yazma**: film ayak topa değdiği anda durur, sonuç uydurulmaz |
| `elPx` | kalecinin topa giden elinin pikseli; havadaki topun derinliği bundan bulunur |
| `topX` | topun derinliği elle (m) |

Karenin öncesi ve sonrası temsilidir. Zamanın oynadığı her çekimde ekranda "TEMSİLİ HAREKET" yazar.

**Kişiler** (`oyuncular`): kişi `id` ile gösterilir. Yanına `"px": [x, y]` (gövdesinin üstünde bir piksel) yazılırsa, düzeltme sırasında numaralar kaysa bile doğru kişi bulunur; `eklem` yazılan kişide gerekmez. Alanlar: `ad`, `no`, `durus`, `yon`, `hiz`, `eklem`, `yerde`, `poz`, `taban`, `gorunum`, `yakin`, `kadin`. Yer ve takım burada değil, `duzeltme.json`'da değişir.

![Duruşların görünüşü](duruslar.jpg)

- **Duruş:** `dur`, `bekle`, `hazir`, `egik`, `kaleci`, `baraj`, `eller_basta`, `el_kaldir`, `isaret`, `kollar_acik`; yürüyüş ve koşu: `yuru`, `hafif`, `kos`, `depar`; hareket: `sut`, `pas`, `kafa`, `ucus`, `kayma`. Koşuda adımın yeri de verilebilir: `kos:0.35` (0 = sağ ayak yere değiyor, 0.5 = sol).
- **Yön yazılmazsa oyuncu topa bakar**, `eklem` yazılmışsa yön omuzlardan ve ayaklardan okunur. Koşan ve yürüyen oyuncuda yön yazılır, hareket o yöne sürer; yazılmazsa topa doğru gider ve komut uyarır. `hiz` (m/sn) koşunun hızını değiştirir.
- **Eklem noktaları:** öne çıkan oyuncularda (vuran, kaleci, topa en yakın iki üç kişi) duruş fotoğraftan birebir alınır. Görünen eklemlerin pikselleri yazılır: `kafa`, `omuzR/L`, `dirsekR/L`, `elR/L`, `kalcaR/L`, `dizR/L`, `ayakR/L` (bilek), `burunR/L`. R ve L oyuncunun kendi sağı ve soludur. Görünmeyen eklem yazılmaz. `yerde`: yere basan ayak (`R`, `L`, `RL`, havadaysa `""`). Fotoğrafta boyu yaklaşık 35 pikselden kısa kişide eklem yazma: bir iki piksellik okuma hatası bacağı başka yöne açar, `durus` ve `yon` daha doğru durur.
- **`poz` ve `taban`** nadiren gerekir: eklem açılarını derece olarak verir (`"poz": {"ustkolR": [60, 20]}`, üstüne yazılacağı duruş `"taban": "dur"`). `eklem` varken kullanılmaz.
- **`yakin: true`:** kameranın dibine gireceği oyuncular; ince model ve dikişli forma kullanılır (en çok 3–4 kişi).
- **Görünüş:** `gorunum: {"ten": "ten3", "sac": "sac1", "sacRenk": "#2a1c14"}`. Verilmezse her oyuncuya tohumlu, karışık bir görünüş verilir. Yüz benzetilmez: figürler genel insan modelidir.
- **`kadin: true`** (kökte ya da kişide): kadın gövdesi ve saçları.

**Forma** (`takimlar.<t>`): `forma`, `renk2`, `desen` (`duz`, `yandan`, `cizgili`, `ince`, `parcali`, `enine`, `capraz`, `bant`), `sort`, `corap`, `yazi` (numara rengi), `yaka`, `kolAgzi`, `omuz`, `kisaKol`, `eldiven`, `krampon`. Arma ve marka yoktur. `renk2` yan şerit, yaka ve kol ağzının rengidir; yazılmazsa araç seçer. Düz formada `renk2`'yi formanın rengi (ya da çok yakın bir tonu) yap, şerit kaybolur.

**Yazılar:** `kunye` fotoğrafın üstünde yazar. `ilkYazi` ("TEK FOTOĞRAF") ve `sonYazi` ("HEPSİ BU TEK KAREDEN") değiştirilebilir. `baslik` yalnız sayfanın adıdır, ekrana çıkmaz.

**Ekrana giren bilgi:** kareden ölçülen yer ve mesafe yazılabilir. Oyuncu adı, sonuç, skor ve dakika yalnız birincil kaynakta varsa yazılır; emin olunmayan kişi "Kaleci", "9 numara" diye geçer.

**Işık** fotoğraftan okunur: gündüz karesinde oyuncu gölgelerinden güneşin yeri ve çatı gölgesinin çizgisi, çimin rengi. Yanlış çıkarsa `"isik": "gece|gunduz|aksam"` ve `"gunes": {"azimut": 249, "yukseklik": 43}` ile düzeltilir. Yağmur ve seyirci: `"stadyum": {"yagmur": 0.8, "seyirci": {"doluluk": 0.9}}`.

**Sonra `<is>/work/foto_3d.jpg` dosyasına bak.** Üstte fotoğraf, altta aynı kameradan 3D durur; numaralı halkalar iki resimde aynı pikseldedir. 3D oyuncu halkasının üstünde durmuyorsa yeri, başka yöne bakıyorsa `yon`'u yanlıştır. `kontrol_ozet.jpg` filmin öbür karelerini gösterir (her çalıştırmada yeniden yazılır).

## 4. Çekimler

Verilmezse sıra kendiliğinden seçilir: penaltı ve şutta kaleciyi, topu ve vuranı gösteren sıra; öbür karelerde `foto tara acil ser yorunge goz tepe don` (yörünge topa en yakın oyuncunun çevresinde döner, `goz` kaleciden, kaleci görünmüyorsa topa uzaktan bakan birinden bakar). Elle: `--cekim "foto tara acil ser yorunge:kaleci goz:kaleci top don"`.

| Ad | Ne gösterir |
| --- | --- |
| `foto` | Karenin kendisi |
| `tara` | Kare üstünde bulunan çizgiler ve oyuncular; "KAMERA BULUNDU" |
| `acil` | Kare çerçeveye çekilir, çevresinde 3D stat belirir |
| `ser` | Fotoğraf sahaya yatar: her piksel yerine gider, kamera tepeye çıkar, altından 3D oyuncular çıkar |
| `yorunge:<kim>` | Zaman donmuş, kamera kişinin çevresinde döner |
| `goz:<kim>` | Kişinin gözünden. Kalecide kendi kolları ve eldivenleri de görünür |
| `omuz:<kim>` | Omuz üstünden |
| `top` | Topun arkasından |
| `tepe` | Kuşbakışı, uzaklık ve açı ölçüsüyle |
| `kale` | Kalenin arkasından |
| `yayin` | Yayın kamerası |
| `ofsayt` | Kamera sondan ikinci savunmacının tam hizasına iner; çizgi, kaleye kadar taralı alan, ileride kalanlar ve ölçüm payı |
| `don` | Kamera fotoğrafın çekildiği yere döner, 3D ile kare üst üste biner |

Biçim: `ad:kim@başlangıç>bitiş=süre`. `kim` bir oyuncu numarası, `kaleci`, `vuran` ya da `top`. `@` oyun saniyesidir (fotoğraf anı 0). Örnek: `goz:kaleci@-1>0.1=3` üç saniyede, fotoğraftan bir saniye öncesinden 0,1 sonrasına oynar.

## 5. Ofsayt çizgisi

```bash
python <skill>/scripts/kare_videosu.py mac.png -o <is> --duzeltme <is>/duzeltme.json --plan <is>/plan.json --cekim "foto tara acil ofsayt don"
```

Yayın kamerası pozisyonun hizasında durmaz; burada kamera tam çizginin ucuna geçer. Konuşarak da istenir: "ofsayt çizgisini çek", "ofsayt var mı".

- **Çizgi**, kaleye en yakın ikinci savunmacının (kaleci de sayılır) hizasından geçer; top daha öndeyse topun, ikisi de kendi yarı sahasındaysa orta çizginin. Vücudun kaleye en yakın noktası ölçülür, kol ve el sayılmaz.
- **Önce `<is>/ofsayt_kontrol.png` dosyasına bak.** Çizgi fotoğrafın kendisinin üstündedir. Taralı alanda numarasız bir oyuncu varsa eksiktir; çizgiyi yanlış kişi belirliyorsa takımı ya da yeri yanlıştır. Araç oyuncu kaçırabildiği için bu bakış atlanırsa sonuç metrelerce yanlış çıkabilir.
- **Pay ekranda yazar.** Ayak noktası fotoğrafta birkaç piksel kaysa oyuncu kaç metre kayar, ondan hesaplanır: elle bakılmış oyuncuda 2,5, otomatik bulunanda 6,5 piksel; duruş için 0,15 m eklenir. Fark paydan küçükse araç karar vermez: "KIL PAYI: BU KAREDEN SÖYLENMEZ".
- **Söylenen, "ofsayt pozisyonu"dur; hakem kararı değildir.** Kare pasın ayaktan çıktığı an değilse sonuç anlamsızdır. Korner, taç ve kale vuruşunda ofsayt olmaz.
- **İki kişinin yeri elle doğrulanır:** çizgiyi belirleyen savunmacı ve en öndeki hücumcu; numaralarını komut yazar. `foto_izgara.py --id` ile büyüt, ayak noktasını `duzeltme.json`'a, eklemleri `plan.json`'a yaz. Yapılmazsa pay geniş kalır ve ekranda "Yerler otomatik bulundu" yazar. Topun yeri de doğru olmalı.
- Hücum eden, topa en yakın oyuncunun takımıdır; kaleler kalecilerden anlaşılır. Yanlış çıkarsa `plan.json`: `"ofsayt": {"savunan": "b", "yon": 1}` (`yon`: savunulan kale x = +52,5 ise 1, öbürü -1).
- Maç verisinden kurulan gol tekrarında çizilmez: oradaki yerler temsilidir.

## 6. Sözle yönetilen film

```bash
python <skill>/scripts/kare_videosu.py mac.png -o <is> --duzeltme <is>/duzeltme.json --plan <is>/plan.json --konusma kayit.m4a --isimler "Putellas" --render
```

Kullanıcı kareyi anlatır, kamera söylediğini yapar; film süresi konuşmanın süresidir. Altyazıda komut olan sözcükler renklenir. Söylenebilecekler (tam liste: `python soz_kamera.py`):

| Söz | Olan |
| --- | --- |
| "üç boyuta çevir", "fotoğrafı sahaya ser", "fotoğrafa dön" | Fotoğraf ile 3D arasında geçiş |
| "kalecinin gözünden göster", "9 numaranın gözünden" | Göz kamerası |
| "etrafında dön", "topun arkasından", "yukarıdan göster", "kalenin arkasından", "10 numaranın arkasından", "yayın kamerası" | Kamera |
| "dur", "oynat", "yavaş çekim", "geri sar" | Zaman |
| "9 numarayı işaretle", "kaleciyle top arasını ölç", "isimleri göster", "çizimleri sil" | Çizim |
| "ofsayt çizgisini çek", "ofsayt var mı" | Ofsayt çizgisi (fotoğraf anında) |
| "yağmur yağsın", "yağmuru durdur", "tribünler coşsun" | Sahne |

## 7. Canlı oda: konuş, kamera uçsun

```bash
python <skill>/scripts/canli.py <is>            # maç karesinden sahne
python <skill>/scripts/canli.py <proje>/tekrar3d # maç verisinden kurulan gol
```

Komut oda açık kaldıkça bitmez; ajan arka planda çalıştırır, `Ses modeli hazır` yazınca kullanıcıya haber verir. Tarayıcıda açılır. "Mikrofonla başla"ya basılıp konuşulur; aynı komutlar Enter ile yazılarak da verilir. Fareyle sahnede gezilir (sürükle: çevresinde dön, teker: yaklaş). Tuşlar: boşluk oynat/dur, 1–9 kameralar, 0 ofsayt çizgisi, R geri, Y yağmur, T tribün, G yazıları gizle, H yardım, F tam ekran.

- Ses bu bilgisayardan çıkmaz: konuşma yerel Whisper ile çözülür. `small` modeli gerekir (yoksa `turbo` ile yavaş çalışır); hiç model yoksa oda yazıyla ve tuşlarla çalışır.
- Oturumun sesi ve komutları `<is>/canli/` içine yazılır. `python canli.py <is> --film` aynı konuşmadan aynı gösterinin film projesini `<is>/canli/film` içine kurar; MP4'ü ekrana yazdığı `render_al.py … --render` komutu çıkarır.
- Ekran kartı gerekir. Zorlanan bilgisayarda `--hafif`. Öbür seçenekler: `--port 8123`, `--tarayici yok` (sayfayı kendin aç), `--mikrofon yok` (yalnız yazı ve tuşlar), `--model turbo` (yavaş, daha doğru). Terminalde Ctrl+C kapatır, oturum kaydı kalır.
- Oda ekran kaydı için uygundur: G tuşu yardım yazılarını kapatır.

## 8. Ses

`saha_sesi.py` tribün uğultusunu, vuruşu, fileyi ve gol patlamasını hesaplayarak üretir; hazır kayıt kullanılmaz. Zaman donunca tribün boğuklaşır, yavaş çekimde vuruş uzar. Konuşma verilirse öne alınır, tribün altında kısılır. İstenmezse `--sessiz`.

## 9. Doğruluk ve sınırlar

- **Ölçülen:** kameranın yeri, oyuncuların ve yerdeki topun sahadaki yeri, aralarındaki mesafe, güneşin yönü.
- **Temsili:** karenin öncesi ve sonrası, karede görünmeyen oyuncular (eklenmez), yüzler, tribün, stadın kendisi.
- **Yerleri bilinen 104 yapay karede ölçüldü** (22 Aralık 2026): kamera 100 karede ipucusuz doğru bulundu, kalan 4'ünde (çok az çizgi görünen kareler) araç bulamadığını kendisi bildirdi. Oyuncuların yaklaşık %85'i kendiliğinden bulundu; yer hatasının ortancası 37 cm. Eksik oyuncu bu yüzden her karede aranır.
- Örtüşen, çömelen ve file arkasındaki oyuncular kaçabilir; `ekle` ile tamamlanır.
- `duplicate_media_discovery_risk` uyarısı beklenir ve zararsızdır: fotoğraf sayfada iki kez durur, biri bulanık arka plandır.
- Uzak yarıda bir piksellik ayak hatası metrelere çıkar. Uzaktaki oyuncunun yeri biliniyorsa `x`, `z` ile verilir.
- Saha ölçüsü biliniyorsa `kare_videosu.py … --saha 105x68` biçiminde bir kez verilir ve hatırlanır; verilmezse çizgilerden ölçülmeye çalışılır.
