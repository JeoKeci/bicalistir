# Stadyum motoru (`templates/stadyum3d/`)

Maç karesinden 3D (`sahne3d.py`), gol tekrarı (`gol3d.py`) ve canlı oda (`canli.py`) aynı motoru kullanır. Motor değiştirilecekse önce bu sayfa okunur.

## Ölçüler ve yönler

- Metre; y yukarı. Saha merkezi (0, 0, 0), 105 × 68. Hücum edilen kale hep x = +52,5. Kale 7,32 × 2,44; penaltı noktası x = 41,5.
- Motorda açı 0 = +z'ye bakar, bakış = (sin yön, cos yön). `kare.json` ve `plan.json`'da yön 0 = +x, 90 = +z. Çeviri: `yön_motor = 90 − yön_kare`; `sahne3d.py` yapar.
- Her şey zamanın saf fonksiyonudur: aynı saniye hep aynı kareyi verir, kareler karışık sırayla ve ayrı süreçlerde çizilebilir. `Math.random`, `Date.now`, `requestAnimationFrame` kullanılmaz (canlı oda dışında).
- **İki saat vardır:** film saniyesi `t` ve oyun saniyesi `g`. Çekim `g`'yi dondurabilir, yavaşlatabilir, geri sarabilir. Fotoğraf sahnesinde fotoğraf anı g = 0'dır.

## Dosyalar

| Dosya | İş |
| --- | --- |
| `film.js` | Film sayfası: 3D, fotoğraf katmanları, etiketler |
| `kurgu.js` | Stat, oyuncular, top, kamera ve son görüntüyü birleştirir |
| `sahne.js` | Oyuncuların ve topun oyun zamanındaki yeri, hızı, duruşu |
| `oyuncu.js` | İnsan modeli, forma, numara, saç, eldiven |
| `hareket.js` | Pozlar, koşu döngüleri, vuruş, kafa, kaleci uçuşu |
| `pozbul.js` | Fotoğrafta okunan eklem noktalarından 3B duruş |
| `yonetmen.js` | Çekim listesi → kamera; türleri dosyanın başında yazar |
| `stadyum.js` | Çim, tribün, seyirci, kale ve file, pano, gece/gündüz/akşam ışığı, bulut, yağmur |
| `isleme.js` | Hareket bulanıklığı, alan derinliği, parlama, renk |
| `isaret.js` | Saha üstü halka, ölçü çizgisi, açı alanı, top izi, ofsayt perdesi |
| `ofsayt.js` | Ofsayt çizgisinin yeri, kimin ne kadar önde olduğu, ölçüm payı ve çizgiye oturan kamera. Yalnız `S.ofsayt` varsa (fotoğraftan kurulan sahne) çalışır |
| `canli.js` | Canlı oda |
| `varlik/` | Model ve dokular; her dosya 4 MB'ın altında |

`film.js` ile çizilen sahnenin tamamı `sahne.json` (fotoğraf) ya da `tekrar3d_sahne.json` içindeki `sahne` (gol) alanındadır. Kusur ararken önce oraya bakılır.

## Oyuncu hareketleri

Sahne dosyasında her oyuncunun `yol`u (`[[g, x, z], …]`) ve isteğe bağlı `eylem` listesi vardır: `{tur, g, …}`. `g` temas anıdır (sevinçte başlangıç). Türler `hareket.js` içindeki `EYLEM` tablosundadır:

| Tür | Hareket |
| --- | --- |
| `sut`, `pas`, `kafa` | Vuruşlar. Temas anında ayak ya da alın topun yüzeyine oturur |
| `ucus`, `kayma` | Kalecinin uçuşu, savunmacının kayması |
| `sevinc` | Kollar açık koşu; yalnız üst gövde, bacaklar koşmaya devam eder |
| `dizkayma` | Diz üstü kayma. Alan `diz: true`: gövde yerden dizlere göre yüksekliğini alır |
| `yumruk` | Zıplayıp yumruk, sonra sıkılmış kollarla haykırma |

- `yon` ve `tutYon` (eylemde): oyuncu `yon`a döner ve bu kadar saniye korur; kayarken ya da sevinirken topa dönmez.
- `basTop` (oyuncuda): sayı verilirse baş o ana kadar topa bakar, sonra bırakır. `false` hiç bakmaz.
- `basKisi: [g, id]` (oyuncuda): baş o andan sonra bu kişiye bakar; sevinçte takım arkadaşları golcüye döner.
- `kilit: [g, …]` (oyuncuda): yol yumuşatılırken bu anlarda yer tam tutar.

Yol ile bacaklar ayrı hesaplanır, motor ikisini bağlar: basan ayak yerde kalır, vuruştan önceki adımlar destek ayağına denk getirilir, durma ve dönüş hızları sınırlıdır. Kaleci uçarken yolu havalandığı anda donar, yana doğru süzülür.

## Kamera ayarları

Çekimde `kam` alanına yazılır:

| Alan | Ne yapar |
| --- | --- |
| `kes` (m) | Kameraya bundan yakın oyuncular saydamlaşır. Göz kamerasında öbür oyuncular için geçerlidir; bakanın gövdesi hiç çizilmez, kolları görünür |
| `sil: [id, g]` | Bu oyuncu `g` anından sonra çizilmez (topun arkasındaki kamera vuranın içinden geçer) |
| `geri` (m) | Göz kamerası başın bu kadar gerisinde durur |
| `onDon` (0–0,6), çekimin kendisinde | Geçişte dönüşün önden biten payı: göz kamerasından çıkarken önce dönülür, sonra uzaklaşılır |

Göz kamerasında başın dönüş hızı sınırlıdır; top yandan geçerken görüntü savrulmaz.

## Değiştirirken

- `node --check` bu modüllerdeki bazı yazım yanlışlarını kaçırır. Dosyayı `.mjs` uzantısıyla kopyalayıp öyle denetleyin ve sayfayı tarayıcıda bir kez açın.
- Seyircinin içine (1–3 m) ve stadın dışına kamera konmaz; tribün yakından çizilmek için yapılmadı.
- Film karesinde alt kare sayısı en az 16, güçlü alan derinliğinde 48–64 olmalı; az olursa uzaktaki panolar çift görünür.
- Render 2 işçiyle yapılır (`render_ayar.json`). 4 işçi aynı anda sahneyi kuramaz.
- Büyük tek dosya eklenmez: bazı antivirüsler yerel sunucudan gelen 4 MB üstü sıkıştırılmış dosyayı kesiyor.

## Lisanslar

| Parça | Kaynak | Lisans |
| --- | --- | --- |
| three.js 0.187.0 (`templates/tekrar3d/three.*.js`) | npm `three-0.187.0.tgz` | MIT (`three_LICENSE.txt`) |
| İnsan modeli, iskelet, ten, saç, göz, kaş ve kumaş dokuları (`varlik/oyuncu.*`, `ten*`, `sac*`, `goz`, `kas`, `kumas_n`) | MakeHuman topluluğunun temel modeli ve "system assets" paketi | CC0 1.0 |
| Seyirci dokuları (`varlik/seyirci_*`) | Bu modelden, bu motorla üretildi | CC0 1.0 |
| Motorun kodu | Bu skill | Skill'in lisansı |

- three.js: SHA-512 değeri npm'nin yayımladığı değerle aynı; VirusTotal 0/62 (19 Aralık 2026). SHA-256: `three.module.js` 104f5614…ee341, `three.core.js` 613e370f…78578.
- MakeHuman: GitHub dosyalarının git özetleri depodakilerle aynı; paketin VirusTotal sonucu 0/64 (22 Aralık 2026), SHA-256 b542127a…a0107. CC0 künye istemez; kaynak yine de burada yazılır.
- Kramponlarda, formalarda ve panolarda marka yoktur. Panolarda yalnız `ayarlar.json` içindeki `marka` ve skill'in adı yazar.
