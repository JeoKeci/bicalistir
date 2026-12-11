# Bilgi İşlem Prosedürleri

> Belge No: BT-03 | Yürürlük: 15.03.2026 | Revizyon: 2 | Sorumlu Birim: Bilgi İşlem

## 1. Şifre İşlemleri

### 1.1 Şifre Kuralları

Şirket hesabı şifreleri en az 12 karakterden oluşur ve büyük harf, küçük harf, rakam ile özel karakter içerir. Şifreler 90 günde bir değiştirilir. Son 5 şifre tekrar kullanılamaz.

### 1.2 Şifremi Unuttum

Şifrenizi unuttuysanız önce kendiniz sıfırlamayı deneyin:

- sifre.bicalistir-makine.example adresine gidin.
- Kullanıcı adınızı (ad.soyad) yazın.
- Telefonunuzdaki Microsoft Authenticator uygulamasına gelen onayı kabul edin.
- Yeni şifrenizi belirleyin.

Telefonunuz yanınızda değilse Bilgi İşlem Yardım Masası'nı (dahili 2400) arayın. Yardım masası kimliğinizi doğrulamak için personel sicil numaranızı sorar.

### 1.3 Hesap Kilitlenmesi

5 kez hatalı şifre girilen hesaplar 30 dakika boyunca otomatik olarak kilitlenir. Süre dolunca hesap kendiliğinden açılır. Acil durumlarda yardım masası kilidi hemen kaldırabilir.

## 2. VPN ile Uzaktan Bağlantı

Şirket dışından iç sistemlere (ERP, ortak klasörler, İK portalı) yalnızca VPN üzerinden bağlanılır.

### 2.1 Bağlantı Bilgileri

| Ayar | Değer |
|---|---|
| Uygulama | FortiClient VPN |
| Sunucu adresi | vpn.bicalistir-makine.example |
| Port | 10443 |
| Kullanıcı adı | ad.soyad (e-posta adresinizin @ işaretinden önceki kısmı) |
| İkinci doğrulama | Microsoft Authenticator kodu |

### 2.2 Sık Karşılaşılan Sorunlar

- "Kimlik doğrulama başarısız" hatası: kullanıcı adını e-posta adresinin tamamıyla değil, yalnızca ad.soyad olarak yazın.
- Bağlantı yüzde 40'ta takılıyor: ev internetinizde 10443 portu kapalı olabilir, telefonunuzun hücresel bağlantısıyla deneyin.
- Authenticator kodu kabul edilmiyor: telefonunuzun saatinin otomatik ayarlı olduğundan emin olun.

VPN hesabı, uzaktan çalışma hakkı olan personele İK onayıyla açılır.

## 3. Yeni Çalışan Hesabı

İK birimi Yeni Personel Formu'nu (YP-02) Bilgi İşlem'e gönderdikten sonra en geç 1 iş günü içinde:

- e-posta ve şirket hesabı açılır,
- dizüstü bilgisayar hazırlanır ve Zimmet Tutanağı (BT-Z1) ile teslim edilir,
- yetkiler birim yöneticisinin talebine göre tanımlanır.

İşten ayrılan çalışanın hesabı, son çalışma gününün mesai bitiminde kapatılır.

## 4. Yazıcılar

Ofiste kartla çıktı alma sistemi kullanılır. Yazdırdığınız belge, personel kartınızı herhangi bir yazıcıya okutana kadar beklemede kalır.

| Yazıcı | Konum | Özellik |
|---|---|---|
| YZC-1K | 1. kat, resepsiyon arkası | Siyah beyaz |
| YZC-2K | 2. kat, toplantı odası yanı | Renkli, A3 |
| YZC-URT | Üretim ofisi | Etiket yazıcısı |

Kâğıt sıkışması ve toner değişimi için yardım masasına kayıt açın, yazıcının kapaklarını kendiniz sökmeyin.

## 5. Kayıp veya Çalınan Cihaz

Şirkete ait dizüstü bilgisayar veya telefon kaybolduğunda ya da çalındığında en geç 1 saat içinde hem Bilgi İşlem'e (dahili 2400) hem de güvenlik birimine bildirim yapılır. Bilgi İşlem cihazı uzaktan kilitler ve gerekirse içeriğini siler. Çalınma durumunda emniyete verilen ifade tutanağının bir kopyası İK'ya iletilir.

## 6. Misafir İnterneti

Ziyaretçiler "BCM-Misafir" kablosuz ağını kullanır. Ağın şifresi her gün değişir ve resepsiyondan alınır. Şirket bilgisayarları misafir ağına bağlanmaz.

## 7. Yazılım ve Donanım Talebi

Yeni bir yazılım veya donanım ihtiyacı için BT portalındaki "Talep Oluştur" ekranından kayıt açılır. Ücretli yazılımlar için birim müdürünün onayı gerekir. Lisanssız yazılım kurmak ve şirket bilgisayarlarında kişisel e-posta istemcisi kullanmak yasaktır.

## 8. USB Bellek Kullanımı

Üretim alanındaki bilgisayarlarda USB bellek kullanımı kapalıdır. CNC programlarının makinelere aktarımı yalnızca ortak klasör (\\dosya\uretim\programlar) üzerinden yapılır. Zorunlu durumlarda Bilgi İşlem, belirli bir bellek için tek seferlik izin tanımlayabilir.
