# Maç saatini videoya bağlama

Maç dosyasından otomatik senaryo üretmek için `mac_senaryo_uret.py` kullanılır. Eski elle yazılmış senaryolar `broadcast` olmadan da çalışır. `derle.py`, yayın kullanılan projelerde `templates/broadcast.js` kodunu derleme sırasında motora ekler. Yalnız motor dosyasını kopyalamak yetmez.

## Kaynak

- Gerçek maçın skoru ve kaynak satırı zorunlu. Eksik tarih ve numara gösterilmez. Mevki ve diziliş güvenilir biçimde belirlenemiyorsa tahtayı atla. Eksik formasyon veya kadro düzenlendikten sonra her oyuncunun benzersiz ve geçerli bir `slot` değeri olduğuna bak.
- `shots[].pos` hücum sağa doğru olacak şekilde normalize edilir. `goal_y` kale çizgisindeki yatay hedefi aynı 0–100 saha sisteminde verir. Hedef yoksa yalnız nokta gösterilir. Hedefi bilinen gol veya kurtarış için şematik vuruş ve tekrar eklenir. Kayıtsız şut xG’si kare ile işaretlenir, kısmi toplam takım toplamı sayılmaz.
- `momentum` doğrudan kaynaktan gelen `[{"m":1,"v":11}, ...]` biçimindeki seridir. Pozitif ev sahibi, negatif deplasman. `xgflow` alanında her takım için artan dakika ve azalmayan kümülatif xG çiftleri gerekir. Örnek biçim `{"home":[[0,0],[8,0.05]],"away":[[0,0]]}`. Eksikse grafik atlanır. Kaynakta yayımlanmayan toplam hesaplanıp sunulmaz. xG grafiğinin altında `team_stats.xg` yazar, yani kartlardaki sayının aynısı; o alan boşsa akışın son değeri yazar.
- Olaylarda `minute` ve varsa `added` ayrı tam sayılar. Golün takımı skoru alan taraftır. `substitution` için `out` çıkanın kadrodaki tam adı, `player` girenin adı, `number` girenin numarası. Aynı sahne kimliği değişiklikten sonra yeni oyuncuyu izler. `card` için `detail` alanı `yellow` veya `red`. VAR ve kaçan penaltı işaretleri `var` ve `penalty_missed`. Liste eksikse ara skor gizlenir.
- Gerçek takip verisi bulunmadığında koşular, pas yolları, savunma çizgisi ve pul konumları temsilidir. Bunları açıkça etiketle. Isı haritası ortalaması tüm oyuncuların şut anındaki konumunu göstermez.

## Senaryo

`scripts/yayin.py` içindeki `make_feed(data)` maç olayları, skor, kaynak ve grafikleri bir araya getirir. `broadcast` nesnesi üç ayrı liste taşır. Aşağıdaki değerler örnek zamanlardır.

- `cues` video saniyesinden maç dakikasına geçer. Örnek `{"t":4,"minute":90,"added":4,"before":true,"compact":true,"names":["fb_3"],"tag":"TEMSİLİ","text":"İkinci seçenek nerede?"}`. Sonraki işarete kadar geçerli. `before` ilgili dakikadaki olaylardan önceki anı, `final` maç sonunu, `sweep` sonraki işarete kadar akan saati seçer. `chart` değeri `momentum` veya `xg`. `duration` grafiğin çizim süresini belirler. Kapatmak için yeni işaret ekle. `hidePlayers`, `hideBall`, `hideFx` yalnız görüntülemeyi etkiler.
- `clips` saha zamanını değiştirir. Örnek `{"t":15.6,"until":19.6,"at":15.6,"rate":0}` sahayı dondurur. Ardından `{"t":19.6,"until":22,"at":15.6,"rate":0.5}` yarı hızda oynatır. Daha eski bir `at` ve `rate:1` normal hızda tekrardır. Aralıklar çakışamaz. Altyazı, ses, yayın grafiği ve taktik araçları video zamanında kalır.
- `tools` için örnek `{"t":16,"until":19,"kind":"lane","refs":["fb_3",[95,48]],"at":[80,26],"label":"PAS KORİDORU"}`. Referanslar pul kimlikleri veya [u,v] konumlarıdır. `at` etiket yeridir. Her aracı kontrol karesinde incele.

| Araç | Referanslar |
|---|---|
| line | Savunma hattında sıralı oyuncular |
| offside | Çizgi için doğrulanmış konum. Otomatik ofsayt kararı vermez |
| lane / alternative | Başlangıç ve hedef. İkinci tür kesikli alternatif ok çizer |
| shadow / vision | Başlangıç ve bakış yönü, isteğe bağlı width |
| compact | En az üç oyuncunun çevrelediği alan |
| gap | İki hat arasına ölçü çizgisi. Metre tahmini yapmaz |
| count | Dikdörtgenin karşılıklı köşeleri. show_count yalnız dayanağı bulunan sayımlar veya açıkça belirtilen örnekler için açılır |

`camera_focus` için `follow` bir oyuncu kimliği veya `ball` olabilir. Yakınlaştırma için `zoom` 1'in üzerinde olmalı. Sabit kadraja dönmek için takip içermeyen yeni bir kamera olayı kullan.

## Görünürlük ve Türkçe yazılar

Gol, şut ve tekrar boyunca oyuncuları sahada tut. Anlatılan oyuncuları `names` dizisinde vurgula. `hidePlayers` yalnız tam ekran veri kartı veya grafik gibi bilinçli geçişlerde kullanılmalı. Şutörün temsili pulunu topun başlangıç noktasının hemen arkasına al; oyuna sonradan giren golcüde de böyledir. Olaylarda `until` her zaman `t` değerinden büyük olur, küçükse olay hiç görünmez (doğrulayıcı uyarır).

Proje derlemesinde yerel Inter ve JetBrains Mono dosyaları `hf/assets` içine kopyalanır. Taşınabilir kopyada aynı dosyalar `templates/fonts` altında bulunabilir. Türkçe ve yabancı oyuncu adlarını dinamik metinlerle birlikte render öncesi provada denetle.
