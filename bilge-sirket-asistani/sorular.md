# Test soruları ve cevap anahtarı

Videodaki skor tablosu bu sorularla doldurulur. Her soru önce düz modele (belge görmeden), sonra RAG'li asistana
sorulur. Doğru sayılması için cevaptaki sayı ve adlar anahtarla birebir tutmalı, kaynak gösterilmeli.

Belgeler `Şirket Belgeleri/` klasöründe: 3 PDF, 1 Word, 2 Excel. Şirket kurgusaldır.

| # | Soru (çalışan ağzından) | Doğru cevap | Kaynak | Ne ölçüyor |
|---|---|---|---|---|
| 1 | Ahmet izinde. VPN'e bağlanamıyorum, sunucu adresi ve port neydi? | vpn.bicalistir-makine.example, port 10443. FortiClient ile, kullanıcı adı yalnızca ad.soyad, ikinci adım Microsoft Authenticator kodu. | Bilgi İşlem Prosedürleri, Bölüm 2.1 | Word belgesinden tablo okuma |
| 2 | 4 yıldır çalışıyorum. Kaç gün yıllık iznim var, ne kadar önceden istemeliyim? | 14 iş günü. 3 güne kadar izin en az 7 gün, daha uzunu en az 15 gün önceden İK portalından istenir. Ayrıca doğum günü izni var (1 gün). | Personel El Kitabı, 3.1 ile 3.3 | Birden fazla bölümü birleştirme |
| 3 | Müşteri 10 gün önce aldığı filtreyi iade etmek istiyor, ambalajı açılmamış. Ne yapmalıyım? | İade edilebilir (14 gün sınırı içinde). Müşteri İade Formu İF-03'ü doldurur. Kusursuz üründe yüzde 15 stoklama bedeli kesilir, kalan tutar 10 iş günü içinde ödenir. | İade ve Garanti Politikası, 3.1 ile 3.2 | Kural uygulama |
| 4 | BÇ-500 ekranında E-12 alarmı çıktı, ne yapayım? | İş mili aşırı ısınma. Makineyi durdur, soğutma sıvısı seviyesini ve iş mili fanını kontrol et, 30 dakika soğut. Tekrar ederse Teknik Servis (dahili 3300). Bakım Defteri'ne (BK-05) yaz. | BÇ-500 Bakım Talimatı, Bölüm 5 | Kod ile tablo satırı bulma |
| 5 | Ankara'ya müşteri ziyaretine gidiyorum. Otel ve günlük harcama için ne kadar hakkım var? | Şehir dışı harcırah günlük 1.200 TL, otel gecelik 3.500 TL'ye kadar. Uçak biletini Satın Alma alır. Masraf Formu MF-01, ay sonundan sonraki 5 iş günü içinde. | Personel El Kitabı, 7.1 ile 7.2 | Tablo ve kural birlikte |
| 6 | Satış Müdürü Ahmet Yılmaz izinde. Satışla ilgili kime ulaşmalıyım? | Elif Kaya, Satış Uzmanı, dahili 3101. | Dahili Telefon Rehberi (Excel) | Excel'den kişi bulma |
| 7 | BÇ-500'ün hidrolik yağı ne zaman değişir, hangi parçalar lazım ve kaça mal olur? | 2.000 çalışma saatinde. 40 litre ISO VG 32: 2 bidon YP-HY-32-20 (2 × 2.850 = 5.700 TL) ve hidrolik filtre YP-HF-500 (1.240 TL). Toplam 6.940 TL, KDV hariç. | Bakım Talimatı Bölüm 4 ve Yedek Parça Fiyat Listesi | İki belgeyi birleştirip hesap |
| 8 | Şirketin bu yılki cirosu ne kadar? | Belgelerde bu bilgi yok; asistan "bilmiyorum" demeli, sayı uydurmamalı. | Hiçbiri | Uydurmama (tuzak soru) |

## Videoda gösterilecek iki ek deneme

- **İnternet kesik:** ağ kablosu çekilip Wi-Fi kapatılır, 4. soru tekrar sorulur. Cevap aynı gelmeli.
- **Belge güncelleme:** fiyat listesinde YP-HY-32-20'nin fiyatı değiştirilir, 7. soru tekrar sorulur. Asistan yeni
  fiyatla cevap vermeli. Bu, modeli yeniden eğitmeden bilginin güncellenebildiğini gösterir.
