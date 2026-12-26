# Bi' Çalıştır

"Düzelttim" dedi. Bi' çalıştır bakalım.

[Bi' Çalıştır](https://www.youtube.com/@bicalistir) YouTube kanalındaki videoların kodları, verileri ve ölçüm sonuçları bu depoda. Her videonun kendi klasörü var. Videoda ne yaptıysak klasörde de o duruyor; sen de kendi bilgisayarında açıp bi' çalıştırabilesin diye. Kod bilmiyorum; buradakilerin hepsini yapay zekâyla kurdum.

## Videolar

En yenisi en üstte.

| Video | Klasör | Kısaca |
| --- | --- | --- |
| [1 MB'lık Yapay Zekayı Arabaya Taktım, Laftan Anlıyor](https://youtu.be/RM4p752FSAQ) | [`esp32-araba/`](esp32-araba/) | Türkçe cümleyi komuta çeviren 1 MB'lık yapay zeka, ESP32-S3 çipinin içinde, internetsiz. Arabanın yazılımı, eğitim betikleri, 100 cümlelik sınav (96 doğru) ve [tarayıcıda denenen sanal araba](https://jeokeci.github.io/bicalistir/esp32-araba/sanal_araba/). |
| [Yapay Zekayla Maç Fotoğrafının İçine Girdim (0 TL, Kod Yok)](https://youtu.be/VUeJvOG-dwA)<br>Futbol Kanalı Otomasyonu: [Bölüm 1](https://youtu.be/AhmkOQq6QHA) · [Bölüm 2](https://youtu.be/nW5_Fff3hQ0) · [Bölüm 3](https://youtu.be/ZxsoQC_RTA4) | [`futbol-taktik-masasi/`](futbol-taktik-masasi/) | Tek bir maç fotoğrafını içinde gezebildiğin 3D sahneye çeviren program. "Kalecinin etrafında dön", "ofsayt çizgisini çek" diyorsun, kamera yapıyor; sesin senin bilgisayarında, internetsiz çözülüyor. Tek komutla maç videosu (kartlar, kırılma anı, gollerin 3D tekrarı) ve konuştukça kurulan taktik tahtası da içinde. Kurmak için bu klasörün bağlantısını Claude Code'a ya da Antigravity'ye ver, "bunu kur" de. |
| [Haritacının Birkaç Günlük İşini Dronla Birkaç Saate İndirebilir miyiz?](https://youtu.be/C_5xt3aLzhQ) | [`dron-arazi-olcumu/`](dron-arazi-olcumu/) | Bir dron, ücretsiz WebODM ve Claude ile arazi ölçümü. Tarayıcıda açılan 3B model ve nokta bulutu, fotoğraflarda yer kontrol noktası halkası bulucu, zemin modelinden AutoCAD, Netcad ve Excel kot listesi. Saha verileri yok; araçlar kendi verinle çalışır. |
| [TÜBİTAK BİLGE'yi Konuşturdum: İnternetsiz Şirket Asistanı](https://youtu.be/rE5WsJOMNdA) | [`bilge-sirket-asistani/`](bilge-sirket-asistani/) | TÜBİTAK BİLGEM'in BİLGE modelleriyle internete çıkmayan şirket asistanı. BİLGE'nin arama modeli doğru belgeyi buluyor; 18 dakikalık ince ayarla konuşturulan BİLGE 9B cevabı kaynağıyla yazıyor, 6 GB'lık eski bir ekran kartında. |
| [Kendi Yapay Zekâmı 1.138 TL'lik Çipe Kurdum (İnternet Yok)](https://youtu.be/-JLFMyyaNu8) | [`esp32-bolum0/`](esp32-bolum0/) | Yerel Yapay Zekâ Merdiveni, Bölüm 0. ESP32-S3 kartında internetsiz çalışan, sıfırdan eğitilmiş üç minik Türkçe model (masal, Tekir masalları, ev komutu) ve Wi-Fi sinyaliyle kamerasız hareket algılama. |
| ["Sırrımı Paylaşıyorum" Diyip Sunucu Satıyorlar! Aynı Yapay Zekâ Otomasyonunu 0 TL'ye Kurdum](https://youtu.be/_AWXvvezVw0) | [`sifir-tl-otomasyon/`](sifir-tl-otomasyon/) | Kiralık sunucu olmadan GitHub Actions ile saatlik kaynak takibi, yeni duyuruda Telegram bildirimi ve kendi bilgisayarında dikey video üretimi. |

## Klasör düzeni

- Her klasörün kendi README dosyası var: ne işe yaradığı, nasıl çalıştırıldığı ve videodaki sonuçlar.
- `.github/workflows/` kökte duruyor, çünkü GitHub iş akışlarını yalnızca buradan çalıştırıyor. İçindeki `kontrol.yml`, `sifir-tl-otomasyon` videosunun saatlik gözcüsü.
- Yeni videolar geldikçe kendi klasörüyle bu listeye eklenecek.

## Lisans

Kod MIT lisansıyla paylaşılıyor, ayrıntılar [LICENSE](LICENSE) dosyasında. Başka lisanslı parçalar kendi lisans dosyalarıyla duruyor (örneğin `esp32-bolum0/cip/LICENSE-llama2c`; GSAP için `futbol-taktik-masasi/LISANSLAR.md`).
