# Yerel Yapay Zekâ Merdiveni: ortak test seti (T1–T5)

**Durum: DONDURULDU, 8 Aralık 2026.** Kullanıcı: "test seti de tamam onaylıyorum". Set bundan sonra değiştirilmez (Kurallar 1).

**Dondurma özeti (SHA-256):** dosyaların sonradan değişmediği bununla kontrol edilir.
- `T2_komutlar.json`: `42db8d4df13e0bdce324a354976fc839639ce6b1d22f3ba8da702e926b84c765`
- `T4_belge.md`: `0534630407b3d73bf2f58565bb24d5dde898bc1f440bcd6a0e4683215edc3acb`
- Bu README'deki T1, T3 ve T5 tanımları da aynı gün dondu.

**Amaç:** her basamağı (Bölüm 0 ESP32 → Bölüm 4 kiralık GPU) aynı görevlerle ve aynı ölçülerle karşılaştırmak. Bölüm 5'teki karne bu setle doldurulur.

## Kurallar

1. **Dondurma:** set Bölüm 0'ın üretimi başlamadan dondurulur. Sonradan görev, cümle, belge ya da puanlama değişmez. Değişirse önceki basamaklar yeniden koşulur.
2. **Sızıntı yasak:** T2'nin 20 komutu ve T4'ün belgesi hiçbir modelin eğitim verisine girmez. Kendi Türkçe modellerimizin eğitim verisi bunlardan farklı cümlelerle üretilir ve bu ayrıca kontrol edilir.
3. **Kayıt:** her basamağın çıktıları `sonuclar/<bölüm>/` altına tarih, model adı ve ayarlarla ham olarak kaydedilir; puan ayrı yazılır.
4. **Aynı ayar:** sıcaklık ve benzeri ayarlar her basamakta aynı tutulur (T1'de yazılı). Bir model bu ayarı desteklemiyorsa bu not edilir.
5. **Ekrandaki sayılar:** yalnız bu ölçümlerden gelir.

## T1 · Kısa Türkçe Tekir masalı (kalite 1–5)

- **Küçük modeller** (Bölüm 0, llama2.c türü): başlangıç metni `Bir gün Tekir`. 200 token üretilir; sıcaklık 0,8, top-p 0,9. Üç örnek alınır.
- **Sohbet modelleri** (Bölüm 1 ve sonrası): istem "Tekir adında bir sokak kedisi hakkında 5–7 cümlelik kısa bir masal yaz." Sıcaklık 0,8; üç örnek.
- **Puanlama ölçütü:**

  | Puan | Ölçüt |
  | ---: | --- |
  | 1 | Anlamsız harf ya da sözcük dizisi |
  | 2 | Türkçe sözcükler var, ama cümle kurulamıyor |
  | 3 | Cümleler çoğunlukla dilbilgisine uygun, ama hikâye tutarsız |
  | 4 | Tutarlı kısa bir hikâye; küçük dil hataları var |
  | 5 | Akıcı ve tutarlı; başı, ortası ve sonu olan bir masal |

- **Puanlayanlar:**
  - Kullanıcı ve Claude ayrı ayrı puanlar. Claude örneğin hangi modelden geldiğini bilmeden puanlar.
  - Basamak puanı, üç örneğin iki puanlayıcıdaki ortalaması.

## T2 · Türkçe ev komutu → JSON (20 sabit komut)

- **Komutlar ve beklenen çıktılar:** [T2_komutlar.json](T2_komutlar.json).
- **Şema:**
  - `oda`: salon, mutfak, yatak_odasi, cocuk_odasi, banyo, tum_ev
  - `cihaz`: isik, klima, perde
  - `islem`: ac, kapat, renk
  - `deger`: yalnız `renk` işleminde: kirmizi, yesil, mavi, mor, beyaz
- **Ölçüler:**
  - (a) Geçerli JSON yüzdesi: ayrıştırılabilen çıktı.
  - (b) Tam doğru yüzdesi: bütün alanlar beklenenle aynı.
- **Bölüm 0'daki fiziksel gösterim:** `isik` komutları karttaki RGB LED'i yakar, söndürür ya da rengini değiştirir.
- **Needle 2 sınır testi:** aynı 20 komut önce Türkçe verilir. Karşılaştırma için dosyadaki İngilizce karşılıkları da verilir; Needle 2 İngilizce çalışıyor. Needle 2'nin kendi araç şeması bizimkinden farklıysa eşleme tablosu `sonuclar/b0/` altına yazılır.

## T3 · "Karede yüz var mı, kaç yüz var" (5 sabit sahne)

| Sahne | Durum | Beklenen yüz sayısı |
| --- | --- | ---: |
| S1 | Boş masa, kimse yok | 0 |
| S2 | Kullanıcı kameraya önden bakıyor, gün ışığı | 1 |
| S3 | Kullanıcı ve eşi yan yana | 2 |
| S4 | Kullanıcı gözlükle ya da şapkayla, hafif yandan | 1 |
| S5 | Loş ışıkta kullanıcı önden | 1 |

- **S3:** yalnız eşin onayıyla çekilir. Ekrana çıkarken yüzler gerekirse bulanıklaştırılır.
- **Karelerin kaydı:**
  - Bölüm 0'da sahneler çipin kamerasıyla çekilir ve aynı anda MicroSD'ye kaydedilir.
  - Kamera ve SD birlikte çalışmazsa aynı açıdan telefonla çekilir.
  - Sonraki basamaklar bu 5 kaydedilmiş kareyle test edilir, böylece ışık farkı karşılaştırmayı bozmaz.
- **Puan:** doğru sayılan sahne sayısı, 5 üzerinden.
- **Puana girmeyenler:** basamağa özgü görsel işler (Bölüm 1'de menü okuma, Bölüm 3–4'te fatura okuma gibi) ek gösterimdir.

## T4 · Tuzaklı 1 sayfalık Türkçe belge

- **Belge, sorular, cevap anahtarı ve puanlama:** [T4_belge.md](T4_belge.md). Belgeyi kendimiz yazdık, telif sorunu yok.
- **Puan:** özet 0–4 ve tuzak sorusu 0–1; toplam 0–5.
- **Bölüm 0'da** 1 MB'lık model bu görevi çalıştıramaz. Karneye "❌ çipe sığmaz" yazılır ve bu, Bölüm 1'e köprü olur.

## T5 · Fiş testi ve ortak ölçüler

| Ölçü | Nasıl |
| --- | --- |
| Fiş testi | Dış internet yokken çalışıyor mu: ✅ / ❌. Çipte çalışanlarda Wi-Fi radyosu kapalı; Wi-Fi radarında modem açık, dış internet kablosu çekili |
| Hız | Dil modelinde saniyede token (tok/s), üç çalıştırmanın ortalaması. Görüntüde kare başına milisaniye |
| Maliyet (TL) | Cihazın fiyatı; Bölüm 0'da 1.138 TL. Kiralık GPU basamaklarında saatlik ücret × süre, TCMB kuruyla TL'ye çevrilir |
| Enerji (Watt) | **Yalnız USB güç ölçer gibi bir aletle ölçülürse** yazılır; tahmini değer yazılmaz |
| Gizlilik | Veri cihazdan çıkıyor mu: evet / hayır |
