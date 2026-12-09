# Görev (Gemini 4 Neon için): bağımsız Türkçe ev komutu test kümesi

- **Tarih:** 8 Aralık 2026.
- **Kullanıcının isteği:** "gemini 4 neon a test seti falan hazırlatabiliriz".
- **Görevi yazan:** Claude.

## Neden

- Bölüm 0'daki `evkomut` modeli Türkçe ev komutunu JSON'a çevirip karttaki LED'i yakıyor.
- Modelin eğitim verisini, geliştirme kümelerini ve resmî T2 testini Claude yazdı. Model Claude'un cümle kurma alışkanlıklarını öğrenmiş olabilir.
- Bu küme, modeli ve projenin dosyalarını hiç görmemiş başka bir yazarın cümleleriyle ölçmek için.
- Bu bir **ek ölçümdür**. Resmî T2 testi (`test_seti/`) değişmez.

## Kurallar

1. **Bu dosya dışında projedeki hiçbir dosyayı açma.** Ölçümün bağımsızlığı buna bağlı. Sonradan her cümlenin eğitim verisine ve diğer test kümelerine uzaklığı ölçülecek.
2. Modeli çalıştırma, test koşma. Yalnız cümleleri ve beklenen JSON'u yaz.
3. Çıktıyı yalnız şu dosyaya yaz: `bagimsiz_test/evkomut_gemini.jsonl`.

## Şema (modelin bildiği her şey bu)

- `oda`: `salon`, `mutfak`, `yatak_odasi`, `cocuk_odasi`, `banyo`, `tum_ev` (`tum_ev` = evin tamamı).
- `cihaz`: `isik`, `klima`, `perde`.
- `islem`: `ac`, `kapat`, `renk`.
- `deger`: yalnız `renk` işleminde: `kirmizi`, `yesil`, `mavi`, `mor`, `beyaz`.
- `renk` yalnız `isik` ile kullanılır. Klima ve perde yalnız `ac` ya da `kapat` alır.

## İstenen

50 komut. Her komut tek bir işlem ister. Beş tür, her türden 10 komut:

| `tur` | Ne |
| --- | --- |
| `dogrudan` | Düz emir cümlesi. |
| `kibar` | Rica ya da soru biçimi. |
| `gunluk` | Günlük konuşma dili; dolgu sözcükler, rahat söyleyiş. |
| `dolayli` | İsteği durumu anlatarak söyler, ama oda ve işlem tek anlamlıdır. |
| `yazim` | Telefonda hızlı yazılmış gibi: Türkçe karakter yok, küçük harf, ufak yazım hataları. Yine de anlaşılır. |

**Dağılım:**
- Her oda en az 5 kez geçer (`tum_ev` dahil).
- `isik` en az 25, `klima` en az 10, `perde` en az 10 komutta.
- `renk` en az 10 komutta; beş rengin her biri en az 2 kez.

**Yasak:**
- Şemada olmayan oda, cihaz, renk ya da ayar. Örnek: çalışma odası, televizyon, turuncu, derece ayarı, ışığı kısmak.
- Tek cümlede birden fazla istek.
- Belirsiz oda ("burası", "şurası") ya da iki anlama gelebilen cümle.
- Durum sorusu (ör. bir şeyin açık olup olmadığını sormak).

## Çıktı biçimi

Her satır bir JSON nesnesi (JSONL):

```
{"no": 1, "tur": "kibar", "komut": "...", "beklenen": {"oda": "salon", "cihaz": "isik", "islem": "ac"}}
```

- `beklenen` içindeki anahtar sırası: `oda`, `cihaz`, `islem`, `deger`.
- `deger` yalnız `renk` komutlarında bulunur.
- `komut` Türkçe ve tek satırdır.

## Sonra ne olacak (Claude ve kullanıcı)

1. Claude biçimi ve şemayı mekanik olarak denetler; modeli çalıştırmaz.
2. Kullanıcı ve Claude etiketleri okur. Belirsiz bulunan cümle, model hiç koşmadan çıkarılır ve nedeni yazılır.
3. Küme dondurulur; SHA-256 değeri bu klasörün README'sine yazılır.
4. Her cümlenin eğitim verisindeki, T2'deki ve zor kümedeki en yakın cümleye uzaklığı raporlanır. Birebir ya da çok yakın olanlar ayrıca sayılır.
5. Son `evkomut` modeli bilgisayarda ve kartta **bir kez** koşulur. Sonuç `sonuclar/b0/` altına "ek ölçüm" olarak yazılır.
6. Bu sonuca bakıp modeli yeniden eğitirsek, bu küme geliştirme kümesine döner; son ölçüm için Gemini'den yeni bir küme istenir.
