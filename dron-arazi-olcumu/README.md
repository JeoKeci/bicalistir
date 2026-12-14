# Dronla arazi ölçümü: 3B görüntüleyici, halka bulucu, kot aktarıcı

[Ana sayfa](../README.md) | Video: [Haritacının Birkaç Günlük İşini Dronla Birkaç Saate İndirebilir miyiz?](https://youtu.be/C_5xt3aLzhQ)

Bir dronla 56 metreden 55 dik fotoğraf çektim, ücretsiz WebODM'le arazinin zemin modelini çıkardım ve haritayı programa hiç vermediğim beş halkayla sınadım. Önce başka bir yapay zekâ modeline program yazdırmıştım. Ekranda "±1,4 cm" yazıyordu ama bu sayı hiçbir şeyden hesaplanmıyordu, ve tahmini en kötü yerde 14,5 metre yanıldı. Sonra Claude'la adım adım ilerledik. Bu klasörde o yolda kullandığımız üç araç var. Kod bilmiyorum; hepsini Claude'la kurdum.

**Sahanın verileri burada yok:** fotoğraflar, model, nokta bulutu, koordinatlar ve kot listeleri. Araçlar senin verinle çalışır.

## İçindekiler

| Dosya | Ne yapar |
| --- | --- |
| `goruntuleyici/` | WebODM'in dokulu 3B modelini ve nokta bulutunu tarayıcıda açar. Tıkladığın yerin kotunu ve koordinatını gösterir. |
| `halka_bul.py` | Fotoğraflarda yer kontrol noktası (YKN) halkalarını bulur, WebODM'e verilecek `gcp_list.txt` dosyasını yazar. |
| `kot_aktar.py` | WebODM'in zemin modelinden (DTM) kot okur; AutoCAD (DXF), Netcad ve Excel dosyası yazar. |
| `koordinat.py` | Ortak koordinat dönüşümü: UTM ve Türkiye'nin 3 derecelik TM dilimleri (TM27, TM30 ... TM45). |
| `ornekler/` | Girdi dosyalarının biçimi, uydurma değerlerle. |
| `testler/` | `koordinat.py` için bilinen değerlerle test: `python testler/koordinat_testi.py` |

## Kurulum

Python 3.9 ya da üstü yeter:

```
pip install numpy pillow openpyxl
```

openpyxl yalnız Excel çıktısı için. Docker, GDAL ya da rasterio gerekmez.

## Videodaki ölçümler (4 Kasım 2026)

- 55 dik fotoğraf, 56 m. WebODM hesabı 2 saat 3 dakika sürdü; 10,7 milyon nokta, yerde her piksel 2,7 cm.
- İlk modelin 201 noktalık kot listesinde 142 noktada fark 1 metreden fazla, en büyük fark 14,5 m.
- Programa verilen 15 halkada fark 6,2 cm (RMS). Bunu sınav saymıyorum; cevap anahtarına bakmak gibi.
- Bağımsız sınav, yalnız 10 halkayla baştan hesap: saklanan 5 halkada yükseklik hatası 10,2 cm, yatay hata 5,4 cm (RMS). En kötü halkada 18,7 cm.

## Araçları nasıl sınadım (14 Aralık 2026)

Her aracı videodaki verinin kendisiyle denedim; veriler bilgisayarımda kaldı.

- **koordinat.py:** EPSG'nin yayımladığı Transversal Merkator örneğini 1 cm içinde, Wikipedia'daki UTM örneğini (CN Kulesi) 1 m içinde tutturuyor; yayımlanan değerler o kadar yuvarlanmış. Sahadaki 15 YKN'yi TM33'ten UTM 36N'e çevirince WebODM'in kendi dönüşümüyle (pyproj) fark 0,0000 mm. Görüntüleyicideki aynı hesapla fark 2 nanometrenin altında.
- **kot_aktar.py:** 5 m karelajda, eskiden Docker içinde rasterio ile ürettiğim listeyle aynı 1.820 nokta çıktı; kotlar arasındaki en büyük fark 0,022 mikrometre. 15 halkadaki RMS yine 6,2 cm.
- **halka_bul.py:** Videodaki ayarlarla eski betikle birebir aynı 40 gözlemi buluyor. Hiç ayar vermeden `--tekrar 4` ile 42 gözlem buldu, 36'sı doğru. Ayrıntısı aşağıda.
- **Görüntüleyici:** 346.526 üçgen ve 20 doku açıldı; 10.699.704 noktalık bulut tarayıcıda 7,2 saniyede çözüldü.

## 1. 3B görüntüleyici

1. WebODM'de görev bitince **Download Assets > All Assets** ile `all.zip` dosyasını indir.
2. Zip'i `goruntuleyici/veri/` klasörüne aç. İçinde `odm_texturing/` ve `odm_georeferencing/` klasörleri olmalı.
3. Windows'ta `goruntuleyici/ac.bat` dosyasına çift tıkla. Başka sistemde `goruntuleyici` klasöründe `python -m http.server 8060 --bind 127.0.0.1` çalıştırıp tarayıcıda `http://127.0.0.1:8060/` adresini aç.

Model bilgisayarından çıkmaz; internetten yalnız three.js ve laz-perf kütüphaneleri iner (laz-perf SHA-256 ile denetlenir).

- **Tek tık:** dokulu yüzeyin kotu, TM ve UTM koordinatı. Tıkladığın yere 1,5 m'den yakın bir YKN varsa onun ölçülmüş kotu da görünür.
- **Nokta bulutu** düğmesi `odm_georeferencing/odm_georeferenced_model.laz` dosyasını açar. Yükseklik abartısı, tel kafes ve üstten görünüm de var. D tuşu otomatik dönüş, R başa döner.
- **TM dilimi** modelin ortasının boylamına göre kendiliğinden seçilir. Başka dilim için adrese `?tm=30` ekle; `?tm=0` TM satırlarını gizler.
- **Başka klasör:** `?veri=baska_klasor/`. **Ekran kaydı için:** `?yayin` koordinatları bulanıklaştırır, yalnız kot okunur.
- `odm_texturing/odm_textured_model_geo.glb` yoksa görevi WebODM'de `gltf` seçeneği açık olarak yeniden işle.
- Model yüklenirken takılıyorsa: bizde Avast, yerel sunucudan gelen büyük dosyaları kesiyordu. `python goruntuleyici/parcala.py goruntuleyici/veri` dosyaları 4 MB'lık parçalara böler; görüntüleyici parçaları birleştirip SHA-256 ile doğrular.

## 2. Halka bulucu

YKN halkalarını yüzlerce fotoğrafta tek tek işaretlemek yerine, her halkayı **bir** fotoğrafta gözle bulup yazıyorsun; gerisini program arıyor.

1. Dik çekilmiş DJI fotoğraflarını bir klasöre koy. Program konumu, yüksekliği ve yönü fotoğrafın içindeki DJI bilgisinden okur.
2. `noktalar.csv`: YKN'lerin ölçülmüş değerleri, `Nokta;Saga_Y;Yukari_X;Kot` (örnek: `ornekler/noktalar_ornek.csv`). Koordinat sistemini `--sistem` ile ver: `TM33`, `TM30`, `UTM36N` gibi.
3. `tohumlar.csv`: her nokta için halkayı gördüğün bir fotoğraf ve halkanın merkezinin pikseli, `Nokta;Fotograf;u;v` (örnek: `ornekler/tohumlar_ornek.csv`). Paint'te imlecin konumu sol altta yazar.
4. Çalıştır:

```
python halka_bul.py --fotograflar ucus/images --noktalar noktalar.csv --sistem TM33 --tohumlar tohumlar.csv --kalkis-kotu 731 --tekrar 4 --cikti halka
```

`--kalkis-kotu`, dronun kalktığı yerin zemin kotu. Kalkış yerine yakın bir YKN'nin kotu iş görür; DJI'nin kendi mutlak yüksekliği bizim uçuşlarda 85 m tutarsız çıktı.

5. `halka/halka_kontrol.jpg` dosyasına bak: her gözlemin kesiti, ortada artı işareti. Artı halkanın merkezinde değilse o gözlemi `--ret N5:0188` ile çıkarıp yeniden çalıştır.
6. `halka/gcp_list.txt` dosyasını WebODM'de görevi oluştururken fotoğraflarla birlikte yükle.

Videodaki uçuşta ölçülen başarı. Elle doğruladığım 65 gözleme göre, 5 piksel içinde olan doğru sayıldı:

| Başlangıç | Gözlem | Doğru |
| --- | --- | --- |
| Bu uçuşa göre ayarlı (`--odak-px 5440 --yon-sapmasi -6 --olcek 1.077`) | 40 | 33 (%82) |
| Ayarsız | 21 | 16 (%76) |
| Ayarsız, `--tekrar 4` | 42 | 36 (%86) |

Ayarsız başlangıçta az halka çıkıyor, çünkü dronun pusulası bizimkinde 6 derece sapıyordu ve program bunu ilk turda bilmiyor. `--tekrar` her seferinde bulduğu sapmayı ve ölçeği bir sonrakine veriyor; dört tekrarın sonunda sapmayı -5,1 derece buldu ve benim elle ayarladığımdan biraz daha iyi sonuç verdi. Süre de tekrar sayısıyla katlanıyor. En iyi durumda bile elle bulduğum 65 gözlemin 29'unu kaçırıyor, bulduklarının da bir kısmı çakıl, iz ya da boyalı rakam çıkıyor. **Gözle kontrol etmeden kullanma.**

## 3. Kot aktarıcı

WebODM'in zemin modelinden (`odm_dem/dtm.tif`, `all.zip` içinde) kot okur. Görev DTM üretilecek şekilde işlenmiş olmalı (`dtm` seçeneği).

```
python kot_aktar.py --dtm veri/odm_dem/dtm.tif --sistem TM33 --aralik 5 --sinir sinir.csv --cikti kotlar
python kot_aktar.py --dtm veri/odm_dem/dtm.tif --sistem TM33 --noktalar ykn.csv --cikti kotlar
```

- `--aralik 5`: koordinatları 5 metrenin tam katları olan karelaj. `--sinir`: çokgenin köşeleri, `Saga_Y;Yukari_X` (örnek: `ornekler/sinir_ornek.csv`). Sınır vermezsen DTM'nin dolu olduğu her yer alınır; modelin kenarları zayıftır.
- `--noktalar`: kendi nokta listen. Kot sütunu da varsa (ör. YKN'lerin ölçülmüş kotu) program iki kotu karşılaştırıp `_kontrol.csv` yazar.
- `--dsm veri/odm_dem/dsm.tif`: yüzey modelinin kotunu da Excel'e ekler.

Çıktılar, `--ad` önekiyle (varsayılan `arazi`):

| Dosya | İçinde |
| --- | --- |
| `arazi_kot.dxf` | AutoCAD ve Netcad için nokta, artı işareti, nokta adı ve kot yazısı (DXF R12). Katmanlar: NOKTA, NOKTA_NO, NOKTA_KOT, KONTROL, SINIR |
| `arazi_kot_netcad.txt` | Netcad nokta listesi düzeni: `NoktaNo Y X Z` |
| `arazi_kot.csv` | `Nokta;Saga_Y;Yukari_X;Kot;Kod` |
| `arazi_kot.xlsx` | Excel: kotlar ve bilgi sayfası |
| `arazi_kontrol.csv` | Kotu verilmiş noktalarda fark ve RMS |

Kotlar DTM'den çift doğrusal örneklemeyle okunur; komşu hücrelerden biri boşsa nokta atlanır.

## Dürüst sınırlar

- **Yazılan kot, modelin kotudur.** Modelin ne kadar doğru olduğunu ancak modele vermediğin halkalar gösterir. Birkaç halkayı sınav için sakla; YKN olarak kullanılan noktalardaki küçük fark bir test değildir.
- **Datum dönüşümü yok.** TUREF (ITRF96) ile WGS84 aynı kabul ediliyor; WebODM de böyle yapıyor. YKN'lerle kurulan bir modelde koordinatlar YKN'lerin sisteminde kalır. YKN'siz, yalnız dron GPS'iyle kurulan modelde koordinatlar zaten metrelerce kayık olabilir.
- **Görüntüleyicinin kotu** dokulu yüzeyden okunur: ağaç, araç ya da yığın varsa onların üstü. Ölçü için kot aktarıcının DTM listesini kullan.
- **Halka bulucu** yalnız dik çekilmiş DJI fotoğraflarıyla çalışır ve gözle kontrol ister.
- **Koordinat sistemleri:** UTM dilimleri ve Türkiye'nin 3 derecelik TM dilimleri (TUREF). ED50 ya da 6 derecelik dilimler yok.

## Lisans

Kod MIT lisansıyla paylaşılıyor, ayrıntılar deponun kökündeki [LICENSE](../LICENSE) dosyasında. Görüntüleyicinin kullandığı three.js ve laz-perf internetten kendi lisanslarıyla yüklenir.
