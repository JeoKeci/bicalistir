# Bağımsız ev komutu kümesi (Gemini): ek ölçüm

- **Ne:** `evkomut` modelini, Claude'un değil başka bir yazarın cümleleriyle ölçen 49 komutluk küme.
- **Neden:** eğitim verisini, geliştirme kümelerini ve T2'yi Claude yazdı. Model Claude'un cümle kurma alışkanlıklarını öğrenmiş olabilir.
- **Resmî T2 değişmez.** Bu küme ek ölçümdür; T1–T5 karnesine girmez.

## Kaynak

- **Kullanıcının isteği:** "gemini 4 neon a test seti falan hazırlatabiliriz" (8 Aralık 2026).
- **Görev:** [GOREV_gemini_evkomut.md](GOREV_gemini_evkomut.md). Claude yazdı, kullanıcı Gemini 4 Neon'a verdi.
- **Yazan:** Gemini 4 Neon, 8 Aralık 2026 23:14. Ham çıktı: [evkomut_gemini.jsonl](evkomut_gemini.jsonl) (50 komut). Gemini'nin beyanı: yalnız görev dosyasını okudu; model ya da test çalıştırmadı.

## Denetim (model çalıştırılmadan)

- **Betik:** `egitim/bagimsiz_denetle.py`. **Rapor:** [denetim_raporu.json](denetim_raporu.json).
- **Biçim ve dağılım:** hata yok, tekrar yok. Görevdeki bütün alt sınırlar tutuyor.
- **Eğitim verisine yakınlık:**
  - 9 komut eğitim verisinde birebir var, 3'ü en fazla 3 harf farklı (toplam 12).
  - Bunlar en basit emirler; düz emir türünün 10 komutundan 7'si birebir eğitimde.
  - Kopya belirtisi yok: dolaylı ve hızlı yazılmış komutlar eğitimdekilerden çok uzak.
- **Diğer kümelere yakınlık:** geliştirme ve zor kümeye yakın komut yok. 1. komut T2'nin 1. komutuyla aynı ("Salonun ışığını aç"). Model T2'yi eğitimde görmedi.

## Etiket incelemesi ve çıkarılan komut

- Kullanıcı ve Claude etiketleri okudu; model henüz hiç koşmamıştı.
- **Çıkarıldı: 14** "Yatak odasında gece yarısı ışık gözümü alıyor, uyuyamıyorum."
  - Beklenen: ışığı kapat.
  - Ama ışık dışarıdan da geliyor olabilir; o zaman doğru cevap perdeyi kapatmak.
  - İki doğru cevap olabildiği için çıkarıldı.
- **Kaldı (yoruma biraz açık, ama makul tek cevabı var):**
  - 9 "klima da duruyor hâlâ" → klimayı aç
  - 24 "lamba yanmıyor" → ışığı aç
  - 49 "ışıklar sönük" → ışıkları aç
- **Kullanıcı onayı:** "ok" (8 Aralık 2026).

## Dondurulan küme

- **Dosya:** [evkomut_gemini_donmus.jsonl](evkomut_gemini_donmus.jsonl). 49 komut; numaralar ham dosyadaki gibi (14 yok).
- **SHA-256:**
  - `evkomut_gemini_donmus.jsonl`: `976b3bac1240e775bb0d5cb66a31d0ea8b57f864531ec73387461f7c74794125`
  - `evkomut_gemini.jsonl` (ham): `4bfdcf4541c821cb005eddbaef786e45986803cfe2282b9fbe6b7f6fbbf89466`

## Sonuç (8 Aralık 2026, `evkomut` sürüm 2, son model)

- **Tam doğru: 35/49 (%71,4).** Geçerli JSON 49/49.
- **Bilgisayar ve çip:** 49/49 birebir aynı çıktı. Çipte komut başına ortalama 559 ms.
- **Tür başına:**

  | Tür | Tam doğru |
  | --- | --- |
  | Düz emir | 10/10 |
  | Kibar | 10/10 |
  | Günlük dil | 10/10 |
  | Dolaylı anlatım | 3/9 |
  | Hızlı yazım (Türkçe karakter yok) | 2/10 |

- **Eğitim verisinde olmayan 37 komut:** 24/37. Eğitimde olan ya da çok yakın 12 komut: 11/12.
- **Hataların deseni:**
  - Dolaylı anlatımda model çoğunlukla cümledeki durumu tekrarlıyor: "kapalı", "yanmıyor", "sönük" görünce kapatıyor; "çalışıyor" görünce açıyor. 6 hatanın 5'i böyle.
  - Hızlı yazımda oda ya da cihazı karıştırıyor. Türkçe karaktersiz kelimeler modele bambaşka parçalar olarak geliyor; eğitimde hiç yoktu.
- **Ham çıktılar:** `sonuclar/b0/EK_gemini_evkomut_pc_2026-12-08_evkomut_v2_son.json` ve `sonuclar/b0/EK_gemini_evkomut_cip_2026-12-08_evkomut.json`.

## Kurallar

1. Her son `evkomut` modeli için bilgisayarda ve kartta **bir kez** koşulur. Komut: `evkomut_test.py ... --kume gemini` ve `cip_evkomut_olc.py --kume gemini`.
2. Ham çıktılar `sonuclar/b0/EK_gemini_evkomut_*.json` dosyalarına yazılır.
3. Puan iki türlü verilir: bütün küme (49) ve eğitim verisinde olmayan komutlar (en yakın eğitim cümlesine uzaklık 3'ten büyük: 37 komut). Tür başına sonuç da yazılır.
4. Bu sonuca bakıp modeli yeniden eğitirsek, bu küme geliştirme kümesine döner. Son ölçüm için Gemini'den yeni bir küme istenir.
