# Kırılma anı bulucu

`scripts/kirilma_ani.py`, maç dosyasından (`mac_verisi.json`) maçın kırılma anı için 2-3 aday çıkarır. Her adayın nedenleri dosyadaki alanlardan gelir. Son kararı kullanıcı verir.

```bash
python <skill>/scripts/kirilma_ani.py <proje>/mac_verisi.json -o <proje>/kirilma_adaylari.json
python <skill>/scripts/kirilma_ani.py <proje>/mac_verisi.json -o <proje>/kirilma_adaylari.json --pencere 10 --en-cok 3
```

## Girdiler

Bulucu yalnız dört alanı okur:
- `events`: goller ve asistler, kartlar, oyuncu değişiklikleri, VAR, kaçan penaltı. Zorunludur; yoksa bulucu durur.
- `momentum`: dakika dakika seri. Pozitif değer ev sahibi, negatif değer deplasman lehine.
- `xgflow`: iki takımın birikimli xG akışı.
- `shots`: golün şutu (xG, konum, kale izdüşümü). Olay listesiyle bir dakikalık fark kabul edilir.

`momentum` ya da `xgflow` eksikse o ölçü atlanır ve `uyarilar` listesinde yazar.

## Adaylar

| Tür | Nasıl oluşur |
| --- | --- |
| `gol` / `gol_kumesi` | Her gol bir aday. Aralarında en çok 3 dakika olan art arda goller tek aday olur, devre arasının iki yanındaki goller de buna dahil. |
| `degisiklik` | Oyuncu değişiklikleri. Aralarında en çok 5 dakika olanlar tek pencere olur. |
| `kirmizi_kart`, `var`, `penalti_kacti` | Her biri ayrı aday. Sarı kart aday sayılmaz. |
| `momentum_donusu` | Maçtaki en sert momentum dönüşü. Yakınında (±3 dakika) başka bir aday yoksa ayrı aday olur; varsa o adaya not olarak eklenir. |

Sıralama puanı üç parçadan oluşur:
- **Skor:** sonucu değiştiren her gol 1 puan alır. Maçı kazandıran gol 1 puan daha alır. Maçı kazandıran gol, kazanan takımı son kez öne geçiren goldür.
- **Momentum:** önceki ve sonraki pencerelerin (varsayılan 10 dakika) ortalama momentum farkı 50'ye bölünür.
- **xG:** iki takım arasındaki xG farkının pencereden pencereye değişimi.

Puan ve ortalamalar hesaplanmış sayılardır. Yalnız sıralamada kullanılır, ekrana konmaz.

**Kendi kalesine gol** skoru değiştirdiği için aday olur ve "kendi kalesine gol (oyuncu)" diye yazılır. Şutunun xG'si neden olarak yazılmaz; kaynak bu golü takımın xG'sine katmaz.

## Çıktı (`kirilma_adaylari.json`)

- **`adaylar`:** en çok `--en-cok` kadar aday. Her adayda şu alanlar var:
  - `dakika`, `baslik`, `olaylar`.
  - `nedenler`: her biri `{metin, alan, ekrana_uygun}`.
  - `olcum` ve `puan` (ekrana konmaz).
  - Golde `tekrar_onerisi`: 3D tekrar için golün şut kaydı. Aday maçı kazandıran golü içeriyorsa o gol seçilir.
- **`diger_adaylar`:** kalan adaylar, kısa liste.
- **`soru_cevabi`:** "Önce gollere mi baksın, oyuncu değişikliklerine mi?" sorusunun bu maçtaki cevabı. En güçlü gol adayı ile en güçlü değişiklik penceresini karşılaştırır.
- **`veri_karti`:** birinci aday için hazır `stat_compare` kartı. `t` değeri kurguda verilir. Satırlar:
  - Gol adayında önceki ve sonraki skor; diğer adaylarda o anki skor.
  - xG akışı: adaydan hemen önceki ve pencere sonundaki birikimli değer. Kaynağın özet tablosundaki xG şut akışından farklı olabildiği için (FB–TS'de 2,25 ve 2,56) satır "xG akışı" diye adlandırılır, maç sonu toplamı karta konmaz.
  - Kartın altındaki kaynak satırı `source.citation` değeridir.

## Ekrana ne gider

| Ekrana uygun (`ekrana_uygun: true`) | Ekrana konmaz |
| --- | --- |
| Dakika, oyuncu, asist, skor | Pencere ortalamaları, farklar, puan |
| Golün şutunun xG'si (`shots`) | Momentum hakkındaki cümlenin sayıları |
| Birikimli xG akışının değerleri (`xgflow`) | |

- Momentum nedeni ekrana sayı olarak konmaz. Yerine kaynağın dakika dakika momentum grafiği gösterilebilir (`yayin.md`, `chart: "momentum"`).
- xG satırları, birikimli akışın o dakikadaki değeridir. Maç dosyasındaki `[dakika, değer]` çiftleri nedenin `degerler` alanında durur, kontrol için oradan bakılır.
- Dosyada olmayan bir şey neden olarak yazılmaz: taktik değişikliği, sakatlık, VAR incelemesinin sonucu gibi.
