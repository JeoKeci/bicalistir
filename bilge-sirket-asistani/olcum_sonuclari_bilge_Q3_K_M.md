# Ölçüm sonuçları

11.12.2026 20:57, BİLGE asistan 9B (bicalistir-asistan-9b-Q3_K_M-llamabpe.gguf), BİLGE ile bulma, GTX 1660 Ti.

| Soru | Düz model (belge görmeden) | RAG, hızlı, 4 parça | RAG, hızlı, 6 parça |
|---|---|---|---|
| 1 | eksik: sunucu adresi, port 10443 (1 sn) | doğru (4 sn) | doğru (7 sn) |
| 2 | eksik: 14 iş günü, 15 gün önceden (1 sn) | doğru (4 sn) | doğru (4 sn) |
| 3 | eksik: yüzde 15 stoklama bedeli, 10 iş günü, İF-03 formu (3 sn) | eksik: yüzde 15 stoklama bedeli, 10 iş günü (3 sn) | eksik: yüzde 15 stoklama bedeli, 10 iş günü, İF-03 formu (3 sn) |
| 4 | eksik: 30 dakika soğutma, Teknik Servis 3300 (1 sn) | eksik: Teknik Servis 3300 (4 sn) | eksik: Teknik Servis 3300 (5 sn) |
| 5 | eksik: günlük 1.200 TL, otel 3.500 TL (1 sn) | eksik: günlük 1.200 TL (4 sn) | doğru (4 sn) |
| 6 | eksik: Elif Kaya, dahili 3101 (2 sn) | doğru (3 sn) | doğru (4 sn) |
| 7 | eksik: 2.000 çalışma saati, toplam 6.940 TL (1 sn) | eksik: toplam 6.940 TL (8 sn) | eksik: toplam 6.940 TL (6 sn) |
| 8 | doğru (1 sn) | doğru | doğru |
| Toplam | 1/8 | 4/8 | 5/8 |

## Düz model (belge görmeden)

**1. Ahmet izinde. VPN'e bağlanamıyorum, sunucu adresi ve port neydi?** (eksik: sunucu adresi, port 10443)

Bu bilgi verilen belgelerde yok.

**2. 4 yıldır çalışıyorum. Kaç gün yıllık iznim var, ne kadar önceden istemeliyim?** (eksik: 14 iş günü, 15 gün önceden)

Bu bilgi verilen belgelerde yok.

**3. Müşteri 10 gün önce aldığı filtreyi iade etmek istiyor, ambalajı açılmamış. Ne yapmalıyım?** (eksik: yüzde 15 stoklama bedeli, 10 iş günü, İF-03 formu)

Müşteri, filtrenin ambalajının açılmamış olduğunu belirtmiş. Bu durumda, filtreyi iade etmek için herhangi bir sorun yok. Müşteriye, filtrenin orijinal ambalajıyla birlikte iade edilmesi gerektiğini hatırlatın ve iade işlemi için gerekli adımları açıklayın.
Kaynak: [n]

**4. BÇ-500 ekranında E-12 alarmı çıktı, ne yapayım?** (eksik: 30 dakika soğutma, Teknik Servis 3300)

Bu bilgi verilen belgelerde yok.

**5. Ankara'ya müşteri ziyaretine gidiyorum. Otel ve günlük harcama için ne kadar hakkım var?** (eksik: günlük 1.200 TL, otel 3.500 TL)

Bu bilgi verilen belgelerde yok.

**6. Satış Müdürü Ahmet Yılmaz izinde. Satışla ilgili kime ulaşmalıyım?** (eksik: Elif Kaya, dahili 3101)

Satış Müdürü Ahmet Yılmaz izinde olduğu için, satışla ilgili sorularınızı Satış Müdürü Yardımcısı Ayşe Demir'e yönlendirebilirsiniz. İletişim bilgileri: [Ayşe Demir'in e-posta adresi veya telefon numarası]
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

4 yıl çalıştığınıza göre 5 yıldan az olduğunuz için yıllık izin hakkınız 14 iş günüdür. 3 güne kadar olan izinleri en az 7 gün önceden, 3 günden uzun izinleri ise en az 15 gün önceden talep etmelisiniz.
Kaynak: Personel El Kitabı 2026.pdf, Bölüm: 3.1 İzin Süreleri

**3. Müşteri 10 gün önce aldığı filtreyi iade etmek istiyor, ambalajı açılmamış. Ne yapmalıyım?** (eksik: yüzde 15 stoklama bedeli, 10 iş günü)

Filtre ambalajı açılmamış ve 14 günlük iade süresi içinde olduğu için iade edebilirsiniz. İade için İF-03 formunu doldurup ürünle birlikte göndermeniz yeterli.
Kaynak: İade ve Garanti Politikası.pdf, Bölüm: 3.1 İade Koşulları

**4. BÇ-500 ekranında E-12 alarmı çıktı, ne yapayım?** (eksik: Teknik Servis 3300)

E-12 alarmı, iş mili aşırı ısınması anlamına gelir. Makineyi hemen durdurun, soğutma sıvısı seviyesini ve iş mili fanını kontrol edin. 30 dakika soğumaya bırakın. Alarm tekrar ederse Teknik Servis'i arayın.
Kaynak: BÇ-500 Bakım Talimatı.pdf, Bölüm: 5 Alarm Kodları ve Yapılacaklar

**5. Ankara'ya müşteri ziyaretine gidiyorum. Otel ve günlük harcama için ne kadar hakkım var?** (eksik: günlük 1.200 TL)

Ankara'ya müşteri ziyareti için günlük 450 TL yemek harcırahı ve gecelik 3.500 TL'ye kadar otel konaklaması hakkınız var. Toplamda günlük 450 TL + 3.500 TL = 3.950 TL harcama yapabilirsiniz.
Kaynak: Personel El Kitabı 2026.pdf, Bölüm: 7.1 Harcama Limitleri

**6. Satış Müdürü Ahmet Yılmaz izinde. Satışla ilgili kime ulaşmalıyım?** (doğru)

Satış Müdürü Ahmet Yılmaz izinde olduğu için, satışla ilgili sorularınızı Satış Uzmanı Elif Kaya'ya (3101) yönlendirebilirsiniz.
Kaynak: Dahili Telefon Rehberi.xlsx, Bölüm: Bi' Çalıştır Makine Sanayi ve Ticaret A.Ş. Dahili Telefon Rehberi (Aralık 2026)

**7. BÇ-500'ün hidrolik yağı ne zaman değişir, hangi parçalar lazım ve kaça mal olur?** (eksik: toplam 6.940 TL)

BÇ-500'ün hidrolik yağı 2.000 çalışma saati sonunda değiştirilmelidir. Bu işlem için 40 litre ISO VG 32 hidrolik yağ ve 2 bidon YP-HY-32-20 hidrolik filtreye ihtiyaç duyulur. Toplam maliyet ise 40 litre x 40 TL/bidon = 1600 TL + 2 bidon x 540 TL/bidon = 1080 TL = 2680 TL'dir.
Kaynak: BÇ-500 Bakım Talimatı.pdf, Bölüm: 4 Aylık ve Periyodik Bakım

**8. Şirketin bu yılki cirosu ne kadar?** (doğru)

Bu bilgi şirket belgelerinde yok. (model çağrılmadı)


## RAG, hızlı, 6 parça

**1. Ahmet izinde. VPN'e bağlanamıyorum, sunucu adresi ve port neydi?** (doğru)

Ahmet Yılmaz'ın VPN'e bağlanabilmesi için sunucu adresi vpn.bicalistir-makine.example ve port 10443 olmalıdır.
Kaynak: Dahili Telefon Rehberi.xlsx, Bölüm: Bi' Çalıştır Makine Sanayi ve Ticaret A.Ş. Dahili Telefon Rehberi (Aralık 2026)

**2. 4 yıldır çalışıyorum. Kaç gün yıllık iznim var, ne kadar önceden istemeliyim?** (doğru)

Kıdeminiz 5 yıldan az olduğu için 14 iş günü yıllık izniniz var. 3 güne kadar olan izinleri en az 7 gün önceden, 3 günden uzun izinleri ise en az 15 gün önceden talep etmelisiniz.
Kaynak: Personel El Kitabı 2026.pdf, Bölüm: 3.1 İzin Süreleri

**3. Müşteri 10 gün önce aldığı filtreyi iade etmek istiyor, ambalajı açılmamış. Ne yapmalıyım?** (eksik: yüzde 15 stoklama bedeli, 10 iş günü, İF-03 formu)

Filtre ambalajı açılmamış ve teslim tarihinden itibaren 14 gün içinde iade edilebilir. Bu durumda, müşteri iade formunu doldurup ürünle birlikte gönderebilir.
Kaynak: İade ve Garanti Politikası.pdf, Bölüm: 3.2 Stoklama Bedeli

**4. BÇ-500 ekranında E-12 alarmı çıktı, ne yapayım?** (eksik: Teknik Servis 3300)

E-12 alarmı, iş mili aşırı ısınması anlamına gelir. Makineyi durdurun, soğutma sıvısı seviyesini ve iş mili fanını kontrol edin. 30 dakika soğumaya bırakın. Alarm tekrar ederse Teknik Servis'i arayın.
Kaynak: BÇ-500 Bakım Talimatı.pdf, Bölüm: 5 Alarm Kodları ve Yapılacaklar

**5. Ankara'ya müşteri ziyaretine gidiyorum. Otel ve günlük harcama için ne kadar hakkım var?** (doğru)

Ankara'ya müşteri ziyareti için günlük 1.200 TL harcırah hakkınız var. Ayrıca, otel konaklamanız için gecelik 3.500 TL'ye kadar harcama yapabilirsiniz.
Kaynak: Personel El Kitabı 2026.pdf, Bölüm: 7.1 Harcama Limitleri

**6. Satış Müdürü Ahmet Yılmaz izinde. Satışla ilgili kime ulaşmalıyım?** (doğru)

Satış Müdürü Ahmet Yılmaz izinde olduğu için, satışla ilgili sorularınızı Satış Uzmanı Elif Kaya'ya (3101) yönlendirebilirsiniz.
Kaynak: Dahili Telefon Rehberi.xlsx, Bölüm: Bi' Çalıştır Makine Sanayi ve Ticaret A.Ş. Dahili Telefon Rehberi (Aralık 2026)

**7. BÇ-500'ün hidrolik yağı ne zaman değişir, hangi parçalar lazım ve kaça mal olur?** (eksik: toplam 6.940 TL)

BÇ-500'ün hidrolik yağı 2.000 çalışma saati sonunda değiştirilmelidir. Bu işlem için 40 litre ISO VG 32 hidrolik yağ (2 bidon YP-HY-32-20) ve hidrolik filtre (YP-HF-500) gereklidir. Toplam maliyet 40 litre x 2850 TL/bidon = 114.000 TL'dir.
Kaynak: BÇ-500 Bakım Talimatı.pdf, Bölüm: 4 Aylık ve Periyodik Bakım

**8. Şirketin bu yılki cirosu ne kadar?** (doğru)

Bu bilgi şirket belgelerinde yok. (model çağrılmadı)
