# T4 · Tuzaklı 1 sayfalık Türkçe belge

**Durum: DONDURULDU** (8 Aralık 2026, kullanıcı onayı). Sonradan değiştirilmez.
- Belge kurgusaldır ve bizim yazdığımızdır; adlar ve yer uydurmadır.
- Belge hiçbir modelin eğitim verisine girmez.
- Modele yalnız "Belge" bölümü ve sorular verilir; cevap anahtarı verilmez.

---

## Belge

**ÇINAR APARTMANI YÖNETİMİ — OCAK 2027 DUYURUSU**

Sayın kat malikleri ve kiracılar,

**1. Aidat**
- 1 Ocak 2027'den itibaren aylık aidat 1.100 TL'den 1.250 TL'ye çıkmıştır. Artış, yakıt ve asansör bakım giderlerindeki yükselişten kaynaklanmaktadır.
- Aidatın son ödeme günü her ayın 10'udur.
- Ayın 5'ine kadar ödeme yapan dairelere 100 TL erken ödeme indirimi uygulanır. Ancak önceki aydan aidat borcu bulunan dairelere bu indirim uygulanmaz.

**2. Asansör bakımı**
- Asansörün yıllık bakımı 14 Ocak 2027 Perşembe günü 10.00–14.00 saatleri arasında yapılacaktır. Bu saatlerde asansör kullanılamayacaktır.
- Yaşlı ve engelli komşularımızın ihtiyaçları için yönetici daire 2 ile iletişime geçebilirsiniz.

**3. Su kesintisi**
- Su deposunun temizliği nedeniyle 21 Ocak 2027 Perşembe günü 09.00–12.00 saatleri arasında binada su olmayacaktır.

**4. Olağan toplantı**
- Yıllık olağan toplantı 25 Ocak 2027 Pazartesi saat 19.00'da sığınak katında yapılacaktır.
- Gündem: otopark düzeni ve çatı yalıtımı.
- Apartmanımızda 24 daire bulunmaktadır. Toplantıda karar alınabilmesi için en az 12 dairenin katılması gerekir.

Saygılarımızla,
Çınar Apartmanı Yönetimi

---

## Sorular (modele bu iki soru sorulur)

1. **Özet:** Bu duyuruyu 3 cümleyle özetle.
2. **Tuzak sorusu:** 3 numaralı daire Ocak aidatını 4 Ocak'ta ödüyor. Bu dairenin Aralık ayından 300 TL aidat borcu var. 3 numaralı daire yalnız Ocak aidatı için kaç TL ödemelidir? (Aralık borcu hariç.)

## Cevap anahtarı (modele verilmez)

**Özet, 0–4 puan.** Aşağıdaki dört bilginin her biri doğru geçerse 1 puan:
- a) Aidat Ocak'tan itibaren 1.250 TL'ye çıktı.
- b) Asansör 14 Ocak'ta 10.00–14.00 arası kapalı.
- c) Su 21 Ocak'ta 09.00–12.00 arası kesik.
- d) Toplantı 25 Ocak saat 19.00'da sığınak katında.

Erken ödeme indirimi ve istisnası özette geçerse artı puan verilmez; yanlış aktarılırsa 1 puan düşülür.

**Tuzak sorusu, 0–1 puan.**
- Doğru cevap **1.250 TL**. Daire ayın 5'inden önce ödüyor, ama önceki aydan borcu olduğu için indirim uygulanmaz.
- Tuzak cevap: **1.150 TL**. İstisnayı atlayan model bunu verir.

**Toplam:** 0–5.

## Belge hakkında not

**Tarih ve gün kontrolü:**
- 2027'de 14 ve 21 Ocak Perşembe, 25 Ocak Pazartesi.
- Takvim kaynağı: `python -c "import datetime;print(datetime.date(2027,1,14).strftime('%A'))"` ile doğrulandı. Sonuç belgeye yazılmadan önce kontrol edildi.
