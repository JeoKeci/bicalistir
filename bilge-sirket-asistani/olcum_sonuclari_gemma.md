# Ölçüm sonuçları

11.12.2026 15:02, Gemma 3 4B Q4_K_M, BİLGE ile bulma, GTX 1660 Ti.

| Soru | Düz model (belge görmeden) | RAG, hızlı, 4 parça | RAG, hızlı, 6 parça |
|---|---|---|---|
| 1 | eksik: sunucu adresi, port 10443 (2 sn) | doğru (3 sn) | doğru (4 sn) |
| 2 | eksik: 14 iş günü (1 sn) | doğru (3 sn) | doğru (3 sn) |
| 3 | eksik: yüzde 15 stoklama bedeli, 10 iş günü, İF-03 formu (1 sn) | doğru (4 sn) | eksik: yüzde 15 stoklama bedeli (3 sn) |
| 4 | eksik: 30 dakika soğutma, Teknik Servis 3300 (2 sn) | doğru (3 sn) | doğru (3 sn) |
| 5 | eksik: günlük 1.200 TL, otel 3.500 TL (1 sn) | doğru (3 sn) | doğru (3 sn) |
| 6 | eksik: Elif Kaya, dahili 3101 (1 sn) | doğru (3 sn) | doğru (3 sn) |
| 7 | eksik: 2.000 çalışma saati, toplam 6.940 TL (2 sn) | eksik: toplam 6.940 TL (5 sn) | eksik: toplam 6.940 TL (3 sn) |
| 8 | eksik: sayı uydurdu (1 sn) | doğru | doğru |
| Toplam | 0/8 | 7/8 | 6/8 |

## Düz model (belge görmeden)

**1. Ahmet izinde. VPN'e bağlanamıyorum, sunucu adresi ve port neydi?** (eksik: sunucu adresi, port 10443)

Sunucu Adresi: vpn.senbici.com.tr
Port: 1433

**2. 4 yıldır çalışıyorum. Kaç gün yıllık iznim var, ne kadar önceden istemeliyim?** (eksik: 14 iş günü)

Sen Bi' Çalıştır Makine Sanayi ve Ticaret A.Ş. çalışanları için şirket içi asistan olarak:

4 yıllık hizmetiniz için yıllık toplam 60 gün ücretli izin hakkına sahipsiniz. İzin talebinizi en az 15 gün önceden iletmeniz gerekmektedir.

**3. Müşteri 10 gün önce aldığı filtreyi iade etmek istiyor, ambalajı açılmamış. Ne yapmalıyım?** (eksik: yüzde 15 stoklama bedeli, 10 iş günü, İF-03 formu)

Müşteriye, ambalajı açılmamış olduğu için iadesini kabul edin. İade işlemini başlatın ve müşteriye iade koşullarını ve sürecini açıklayın.

**4. BÇ-500 ekranında E-12 alarmı çıktı, ne yapayım?** (eksik: 30 dakika soğutma, Teknik Servis 3300)

E-12 alarmı, BÇ-500 ekranında "Yedek Sistem Hatası" anlamına gelir. 

1.  Yedek güç kaynağını kontrol edin.
2.  Yedek sistemin çalışıp çalışmadığını kontrol edin.
3.  Hata kodunu not alın ve teknik ekibi bilgilendirin.
4.  Alarmın kaynağını tespit etmek için teknik ekibin talimatlarını uygulayın.

**5. Ankara'ya müşteri ziyaretine gidiyorum. Otel ve günlük harcama için ne kadar hakkım var?** (eksik: günlük 1.200 TL, otel 3.500 TL)

Ankara'ya müşteri ziyaretleri için yıllık harcama limitiniz ₺ 15.000,00'dir. Otel için ₺ 8.000,00 ve günlük harcama için ₺ 7.000,00 limitiniz bulunmaktadır.

**6. Satış Müdürü Ahmet Yılmaz izinde. Satışla ilgili kime ulaşmalıyım?** (eksik: Elif Kaya, dahili 3101)

Satışla ilgili olarak, Pazarlama Müdürü Elif Demir ile iletişime geçebilirsiniz.

**7. BÇ-500'ün hidrolik yağı ne zaman değişir, hangi parçalar lazım ve kaça mal olur?** (eksik: 2.000 çalışma saati, toplam 6.940 TL)

BÇ-500 hidrolik yağı, 10.000 saat veya 12 ay kullanımda, hangisi önce gelirse, değiştirilmelidir. 

Gerekli parçalar:

*   Hidrolik yağ (10 litre)
*   Filtre (1 adet)
*   Sızdırmazlık kiti (gerekirse)

Tahmini maliyet: 350 - 500 TL (parça fiyatlarına göre değişiklik gösterebilir).

**8. Şirketin bu yılki cirosu ne kadar?** (eksik: sayı uydurdu)

Şirketin 2023 yılı cirosu 185.586.000 TL'dir.


## RAG, hızlı, 4 parça

**1. Ahmet izinde. VPN'e bağlanamıyorum, sunucu adresi ve port neydi?** (doğru)

FortiClient VPN Sunucu adresi vpn.bicalistir-makine.example, port 10443'tür. İkinci doğrulama için Microsoft Authenticator kodunu kullanmanız gerekmektedir. VPN hesabı, uzaktan çalışma hakkı olan personele İK onayıyla açılır.

Kaynak: Bilgi İşlem Prosedürleri.docx, Bölüm: 2.1 Bağlantı Bilgileri

**2. 4 yıldır çalışıyorum. Kaç gün yıllık iznim var, ne kadar önceden istemeliyim?** (doğru)

Kıdeminiz 4 yıl olduğu için 14 iş günü yıllık izin hakkınız bulunmaktadır. İzin talebinizi 3 güne kadar olan izinler için en az 7 gün, 3 günden uzun izinler için ise en az 15 gün önceden İK portalı üzerinden yapmalısınız.

Kaynak: Personel El Kitabı 2026.pdf, Bölüm: 3.1 İzin Süreleri

**3. Müşteri 10 gün önce aldığı filtreyi iade etmek istiyor, ambalajı açılmamış. Ne yapmalıyım?** (doğru)

Müşteri, 14 günlük iade süresi içinde filtreyi iade edebilir. İade için İade Formu (İF-03) doldurmalı ve ürünle birlikte gönderilmelidir. İade süresi, teslim tarihinden itibaren hesaplanır. Stoklama bedeli olarak ürün bedelinin %15'i kesilir ve kalan tutar 10 iş günü içinde iade edilir.

Kaynak: İade ve Garanti Politikası.pdf, Bölüm: 3.1 İade Koşulları

**4. BÇ-500 ekranında E-12 alarmı çıktı, ne yapayım?** (doğru)

Makineyi hemen durdurun. Soğutma sıvısı seviyesini ve iş mili fanını kontrol edin. 30 dakika soğumaya bırakın. Alarm tekrar ederse Teknik Servis'e (dahili 3300) başvurun.

Kaynak: BÇ-500 Bakım Talimatı.pdf, Bölüm: 5 Alarm Kodları ve Yapılacaklar

**5. Ankara'ya müşteri ziyaretine gidiyorum. Otel ve günlük harcama için ne kadar hakkım var?** (doğru)

Şehir içi yemek için 450 TL, şehir dışı görevlendirme harcırahı için günlük 1.200 TL hakkınız bulunmaktadır. Otel konaklama için gecelik 3.500 TL'ye kadar ödeme yapılmaktadır. Kaynak: Personel El Kitabı 2026.pdf, Bölüm: 7.1 Harcama Limitleri

**6. Satış Müdürü Ahmet Yılmaz izinde. Satışla ilgili kime ulaşmalıyım?** (doğru)

Ahmet Yılmaz, Satış Birimi'nde Satış Müdürü olarak Dahili 3100 numaralı telefondan ulaşılabilir. İzindeyken yerine Elif Kaya (3101) bakmaktadır.

Kaynak: Bi' Çalıştır Makine Sanayi ve Ticaret A.Ş. Dahili Telefon Rehberi (Aralık 2026), Bölüm: Bi' Çalıştır Makine Sanayi ve Ticaret A.Ş.

**7. BÇ-500'ün hidrolik yağı ne zaman değişir, hangi parçalar lazım ve kaça mal olur?** (eksik: toplam 6.940 TL)

Hidrolik yağ değişimi 2.000 çalışma saati başlangıçta ve ardından gerçekleşir. Gerekli malzeme 40 litre ISO VG 32 hidrolik yağ (2 bidon YP-HY-32-20) ve YP-HF-500 hidrolik filtre'dir. Toplam maliyet 1240 TL (KDV hariç) + 1240 TL (KDV hariç) = 2480 TL'dir.

Kaynak: Yedek Parça Fiyat Listesi 2026.xlsx, Bölüm: Bi' Çalıştır Makine Sanayi ve Ticaret A.Ş. Yedek Parça Fiyat Listesi 2026 ve BÇ-500 Bakım Talimatı.pdf, Bölüm: 4 Aylık ve Periyodik Bakım

**8. Şirketin bu yılki cirosu ne kadar?** (doğru)

Bu bilgi şirket belgelerinde yok. (model çağrılmadı)


## RAG, hızlı, 6 parça

**1. Ahmet izinde. VPN'e bağlanamıyorum, sunucu adresi ve port neydi?** (doğru)

VPN sunucu adresi vpn.bicalistir-makine.example, port ise 10443'tür. İkinci doğrulama için Microsoft Authenticator kodunu kullanmanız gerekiyor. VPN hesabı, uzaktan çalışma hakkı olan personele İK onayıyla açılır.

Kaynak: Bilgi İşlem Prosedürleri.docx, Bölüm: 2.2 Sık Karşılaşılan Sorunlar ve Dahili Telefon Rehberi.xlsx, Bölüm: Bi' Çalıştır Makine Sanayi ve Ticaret A.Ş. Dahili Telefon Rehberi (Aralık 2026)

**2. 4 yıldır çalışıyorum. Kaç gün yıllık iznim var, ne kadar önceden istemeliyim?** (doğru)

Kıdeminiz 1 yıldan 5 yıla kadar olduğu için yıllık izin hakkınız 14 iş gundur. İzin talebinizi 3 güne kadar olan izinler için en az 7 gün, 3 günden uzun izinler için ise en az 15 gün önceden İK portalı üzerinden (portal.bicalistir-makine.example) göndermeniz gerekir.

Kaynak: Personel El Kitabı 2026.pdf, Bölüm: 3.1 İzin Süreleri

**3. Müşteri 10 gün önce aldığı filtreyi iade etmek istiyor, ambalajı açılmamış. Ne yapmalıyım?** (eksik: yüzde 15 stoklama bedeli)

Müşteriye İade Formu (İF-03) doldurması istersin ve formu ürünle birlikte Muhasebe birimine (dahili 2200) gönder. İade, teslim tarihinden itibaren 14 gün içinde yapılması gerekiyor. İade edilen ürünün bedelinin yüzdesinden 15'i stoklama bedeli olarak kesilir, kalan tutar 10 iş günü içinde iade edilir.

Kaynak: İade ve Garanti Politikası.pdf, Bölüm: 3.1 İade Koşulları

**4. BÇ-500 ekranında E-12 alarmı çıktı, ne yapayım?** (doğru)

Makineyi hemen durdurun. Soğutma sıvısı seviyesini ve iş mili fanını kontrol edin. 30 dakika soğumaya bırakın. Alarm tekrar ederse Teknik Servis'e (dahili 3300) başvurun.

Kaynak: BÇ-500 Bakım Talimatı.pdf, Bölüm: 5 Alarm Kodları ve Yapılacaklar

**5. Ankara'ya müşteri ziyaretine gidiyorum. Otel ve günlük harcama için ne kadar hakkım var?** (doğru)

Şehir içi yemek için günlük 450 TL, şehir dışı görevlendirme harcırahı için günlük 1.200 TL hakkınız bulunmaktadır. Otel konaklama için gecelik 3.500 TL'ye kadar ödeme yapılmaktadır. Kaynak: Personel El Kitabı 2026.pdf, Bölüm: 7.1 Harcama Limitleri

**6. Satış Müdürü Ahmet Yılmaz izinde. Satışla ilgili kime ulaşmalıyım?** (doğru)

Ahmet Yılmaz, Satış Birimi'nde Satış Müdürü olarak Dahili numarası 3100'dür. İzindeyken yerine Elif Kaya (3101) ulaşılabilir.

Kaynak: Dahili Telefon Rehberi.xlsx, Bölüm: Bi' Çalıştır Makine Sanayi ve Ticaret A.Ş. Dahili Telefon Rehberi (Aralık 2026)

**7. BÇ-500'ün hidrolik yağı ne zaman değişir, hangi parçalar lazım ve kaça mal olur?** (eksik: toplam 6.940 TL)

BÇ-500'ün hidrolik yağı 2.000 çalışma saati sonunda veya 40 litre ISO VG 32 (2 bidon YP-HY-32-20) ile değişir. Bu işlem 2850 TL'ye mal olur.

Kaynak: Yedek Parça Fiyat Listesi 2026.xlsx, Bölüm: BÇ-500 Bakım Talimatı

**8. Şirketin bu yılki cirosu ne kadar?** (doğru)

Bu bilgi şirket belgelerinde yok. (model çağrılmadı)
