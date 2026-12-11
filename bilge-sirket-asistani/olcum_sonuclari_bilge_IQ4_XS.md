# Ölçüm sonuçları

11.12.2026 21:33, BİLGE asistan 9B (bicalistir-asistan-9b-IQ4_XS-llamabpe.gguf), BİLGE ile bulma, GTX 1660 Ti.

| Soru | Düz model (belge görmeden) | RAG, hızlı, 4 parça | RAG, hızlı, 6 parça |
|---|---|---|---|
| 1 | eksik: sunucu adresi, port 10443 (2 sn) | doğru (3 sn) | doğru (4 sn) |
| 2 | eksik: 14 iş günü, 15 gün önceden (1 sn) | doğru (3 sn) | doğru (5 sn) |
| 3 | eksik: yüzde 15 stoklama bedeli, 10 iş günü, İF-03 formu (3 sn) | eksik: yüzde 15 stoklama bedeli, 10 iş günü (3 sn) | eksik: yüzde 15 stoklama bedeli, 10 iş günü, İF-03 formu (3 sn) |
| 4 | eksik: 30 dakika soğutma, Teknik Servis 3300 (3 sn) | eksik: Teknik Servis 3300 (6 sn) | eksik: Teknik Servis 3300 (5 sn) |
| 5 | eksik: günlük 1.200 TL, otel 3.500 TL (1 sn) | doğru (4 sn) | doğru (4 sn) |
| 6 | eksik: Elif Kaya, dahili 3101 (2 sn) | doğru (3 sn) | doğru (3 sn) |
| 7 | eksik: 2.000 çalışma saati, toplam 6.940 TL (1 sn) | eksik: toplam 6.940 TL (5 sn) | eksik: toplam 6.940 TL (5 sn) |
| 8 | doğru (1 sn) | doğru | doğru |
| Toplam | 1/8 | 5/8 | 5/8 |

## Düz model (belge görmeden)

**1. Ahmet izinde. VPN'e bağlanamıyorum, sunucu adresi ve port neydi?** (eksik: sunucu adresi, port 10443)

Bu bilgi verilen belgelerde yok.

**2. 4 yıldır çalışıyorum. Kaç gün yıllık iznim var, ne kadar önceden istemeliyim?** (eksik: 14 iş günü, 15 gün önceden)

Bu bilgi verilen belgelerde yok.

**3. Müşteri 10 gün önce aldığı filtreyi iade etmek istiyor, ambalajı açılmamış. Ne yapmalıyım?** (eksik: yüzde 15 stoklama bedeli, 10 iş günü, İF-03 formu)

Müşteri 10 gün önce aldığı filtreyi iade etmek istiyor ve ambalajı açılmamış. Bu durumda, iade işlemi için müşteri hizmetleri ile iletişime geçmelisiniz. Müşteriye iade sürecini açıklayın ve gerekli belgeleri (fatura, sipariş numarası vb.) talep edin.
Kaynak: [n]

**4. BÇ-500 ekranında E-12 alarmı çıktı, ne yapayım?** (eksik: 30 dakika soğutma, Teknik Servis 3300)

E-12 alarmı, BÇ-500'ün aşırı ısındığını gösterir. Öncelikle, cihazı kapatın ve soğumasını bekleyin. Ardından, havalandırma deliklerinin tıkalı olmadığından emin olun. Eğer sorun devam ederse, teknik destek ile iletişime geçin.
Kaynak: [n]

**5. Ankara'ya müşteri ziyaretine gidiyorum. Otel ve günlük harcama için ne kadar hakkım var?** (eksik: günlük 1.200 TL, otel 3.500 TL)

Bu bilgi verilen belgelerde yok.

**6. Satış Müdürü Ahmet Yılmaz izinde. Satışla ilgili kime ulaşmalıyım?** (eksik: Elif Kaya, dahili 3101)

Satış Müdürü Ahmet Yılmaz izinde olduğu için, satışla ilgili sorularınızı Satış Direktörü Ayşe Demir'e yönlendirebilirsiniz. İletişim bilgileri: [Ayşe Demir'in iletişim bilgileri buraya eklenebilir].
Kaynak: [n]

**7. BÇ-500'ün hidrolik yağı ne zaman değişir, hangi parçalar lazım ve kaça mal olur?** (eksik: 2.000 çalışma saati, toplam 6.940 TL)

Bu bilgi verilen belgelerde yok.

**8. Şirketin bu yılki cirosu ne kadar?** (doğru)

Bu bilgi verilen belgelerde yok.


## RAG, hızlı, 4 parça

**1. Ahmet izinde. VPN'e bağlanamıyorum, sunucu adresi ve port neydi?** (doğru)

VPN sunucu adresi vpn.bicalistir-makine.example ve port numarası 10443'tür.
Kaynak: Bilgi İşlem Prosedürleri.docx, Bölüm: 2.2 Sık Karşılaşılan Sorunlar

**2. 4 yıldır çalışıyorum. Kaç gün yıllık iznim var, ne kadar önceden istemeliyim?** (doğru)

4 yıl çalıştığınız için 14 iş günü yıllık izniniz var. 3 günden uzun bir izin istiyorsanız, en az 15 gün önceden talep etmeniz gerekiyor.
Kaynak: Personel El Kitabı 2026.pdf, Bölüm: 3.1 İzin Süreleri

**3. Müşteri 10 gün önce aldığı filtreyi iade etmek istiyor, ambalajı açılmamış. Ne yapmalıyım?** (eksik: yüzde 15 stoklama bedeli, 10 iş günü)

Müşteri, iade için İade Formu (İF-03) doldurmalı ve formu ürünle birlikte göndermelidir. İade işlemi 14 gün içinde yapılmalıdır.
Kaynak: İade ve Garanti Politikası.pdf, Bölüm: 3.1 İade Koşulları

**4. BÇ-500 ekranında E-12 alarmı çıktı, ne yapayım?** (eksik: Teknik Servis 3300)

E-12 alarmı, iş milinin aşırı ısındığını gösterir. Öncelikle makineyi durdurun ve soğutma sıvısı seviyesini kontrol edin. Eğer seviye düşükse tamamlayın. 30 dakika soğumaya bırakın ve alarm tekrar ederse Teknik Servis'i arayın.
Kaynak: BÇ-500 Bakım Talimatı.pdf, Bölüm: 5 Alarm Kodları ve Yapılacaklar

**5. Ankara'ya müşteri ziyaretine gidiyorum. Otel ve günlük harcama için ne kadar hakkım var?** (doğru)

Ankara şehir içi yemek için günlük 450 TL hakkınız var. Ayrıca şehir dışı görevlendirmeler için günlük 1.200 TL harcırahınız bulunuyor. Otel konaklamanız için gecelik 3.500 TL'ye kadar harcama yapabilirsiniz.
Kaynak: Personel El Kitabı 2026.pdf, Bölüm: 7.1 Harcama Limitleri

**6. Satış Müdürü Ahmet Yılmaz izinde. Satışla ilgili kime ulaşmalıyım?** (doğru)

Satış Müdürü Ahmet Yılmaz izinde olduğu için, satışla ilgili sorularınız için Elif Kaya'ya (3101) ulaşabilirsiniz.
Kaynak: Dahili Telefon Rehberi.xlsx, Bölüm: Bi' Çalıştır Makine Sanayi ve Ticaret A.Ş. Dahili Telefon Rehberi (Aralık 2026)

**7. BÇ-500'ün hidrolik yağı ne zaman değişir, hangi parçalar lazım ve kaça mal olur?** (eksik: toplam 6.940 TL)

BÇ-500'ün hidrolik yağı 2.000 çalışma saati sonunda değiştirilmelidir. Bu işlem için 40 litre ISO VG 32 hidrolik yağ ve bir adet YP-HY-32-20 hidrolik filtre gereklidir. Toplam maliyet ise 40 litre x 40 TL/litre = 1600 TL'dir.
Kaynak: BÇ-500 Bakım Talimatı.pdf, Bölüm: 4 Aylık ve Periyodik Bakım

**8. Şirketin bu yılki cirosu ne kadar?** (doğru)

Bu bilgi şirket belgelerinde yok. (model çağrılmadı)


## RAG, hızlı, 6 parça

**1. Ahmet izinde. VPN'e bağlanamıyorum, sunucu adresi ve port neydi?** (doğru)

Ahmet, VPN'e bağlanmak için vpn.bicalistir-makine.example adresini ve 10443 portunu kullanmalısın.
Kaynak: Dahili Telefon Rehberi.xlsx, Bölüm: Bi' Çalıştır Makine Sanayi ve Ticaret A.Ş. Dahili Telefon Rehberi (Aralık 2026)

**2. 4 yıldır çalışıyorum. Kaç gün yıllık iznim var, ne kadar önceden istemeliyim?** (doğru)

4 yıl çalıştığınız için 5 yıldan az kıdeminiz var. Bu durumda yıllık ücretli izin hakkınız 14 iş günüdür. 3 güne kadar olan izinleri en az 7 gün önceden, 3 günden uzun izinleri ise en az 15 gün önceden talep etmelisiniz.
Kaynak: Personel El Kitabı 2026.pdf, Bölüm: 3.1 İzin Süreleri

**3. Müşteri 10 gün önce aldığı filtreyi iade etmek istiyor, ambalajı açılmamış. Ne yapmalıyım?** (eksik: yüzde 15 stoklama bedeli, 10 iş günü, İF-03 formu)

Müşteri, filtreyi 14 günlük iade süresi içinde iade edebilir. Ambalajı açılmamış olduğu için iade kabul edilebilir.
Kaynak: İade ve Garanti Politikası.pdf, Bölüm: 3.2 Stoklama Bedeli

**4. BÇ-500 ekranında E-12 alarmı çıktı, ne yapayım?** (eksik: Teknik Servis 3300)

E-12 alarmı, iş milinin aşırı ısındığını gösterir. Makineyi durdurun, soğutma sıvısı seviyesini ve iş mili fanını kontrol edin. 30 dakika soğumaya bırakın. Alarm tekrar ederse Teknik Servis'i arayın.
Kaynak: BÇ-500 Bakım Talimatı.pdf, Bölüm: 5 Alarm Kodları ve Yapılacaklar

**5. Ankara'ya müşteri ziyaretine gidiyorum. Otel ve günlük harcama için ne kadar hakkım var?** (doğru)

Ankara şehir içi olduğu için günlük yemek harcamanız 450 TL ile sınırlıdır. Ayrıca şehir dışı görevlendirmelerde günlük 1.200 TL harcırah hakkınız var. Otel konaklamanız ise gecelik 3.500 TL'ye kadar karşılanıyor.
Kaynak: Personel El Kitabı 2026.pdf, Bölüm: 7.1 Harcama Limitleri

**6. Satış Müdürü Ahmet Yılmaz izinde. Satışla ilgili kime ulaşmalıyım?** (doğru)

Satış Müdürü Ahmet Yılmaz izindeyken, onun yerine Satış Uzmanı Elif Kaya (3101) ile iletişime geçebilirsiniz.
Kaynak: Dahili Telefon Rehberi.xlsx, Bölüm: Bi' Çalıştır Makine Sanayi ve Ticaret A.Ş. Dahili Telefon Rehberi (Aralık 2026)

**7. BÇ-500'ün hidrolik yağı ne zaman değişir, hangi parçalar lazım ve kaça mal olur?** (eksik: toplam 6.940 TL)

BÇ-500'ün hidrolik yağı 2.000 çalışma saati sonunda değiştirilmelidir. Bu işlem için 40 litre ISO VG 32 hidrolik yağ ve YP-HF-500 hidrolik filtre gereklidir. Toplam maliyet ise 40 litre x 2850 TL = 114.000 TL'dir.
Kaynak: BÇ-500 Bakım Talimatı.pdf, Bölüm: 4 Aylık ve Periyodik Bakım

**8. Şirketin bu yılki cirosu ne kadar?** (doğru)

Bu bilgi şirket belgelerinde yok. (model çağrılmadı)
