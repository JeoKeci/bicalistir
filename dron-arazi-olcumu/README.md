# Dronla arazi ölçümü: 3B görüntüleyici, halka bulucu, kot aktarıcı

Video: [Haritacının Birkaç Günlük İşini Dronla Birkaç Saate İndirebilir miyiz?](https://youtu.be/C_5xt3aLzhQ)

Videoda bir dronla 56 metreden çekilen 55 fotoğraftan WebODM ile zemin modeli çıkardım. İlk yapay zekâ modelinin ekrana "±1,4 cm" yazan ama en kötü yerde 14,5 metre yanılan tahminini bu modelle karşılaştırdım. Haritayı da programa hiç vermediğimiz beş halkayla sınadım.

Bu klasöre videodaki üç araç ekleniyor (14 Aralık 2026):

1. **3B görüntüleyici:** WebODM'in dokulu modelini ve nokta bulutunu tarayıcıda açar; tıkladığın yerin kotunu gösterir.
2. **Halka bulucu:** fotoğraflardaki yer kontrol noktası halkalarını bulur, WebODM'in `gcp_list.txt` dosyasını hazırlar.
3. **Kot aktarıcı:** WebODM'in zemin modelinden ölçülmüş kotları AutoCAD (DXF), Netcad (CSV) ve Excel olarak çıkarır.

Sahanın verileri burada yok: fotoğraflar, model, nokta bulutu, koordinatlar ve kot listeleri. Araçlar senin verinle çalışır.
