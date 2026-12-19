# v1.6 · 3D yayın tekrarı (tek sahne)

`scripts/tekrar3d.py`, maç dosyasındaki bir golü 11 saniyelik 3D yayın tekrarına çevirir. Çıktı, render için hazır bir HyperFrames projesidir. Sahne bölümleri:
- **0–4,95 sn:** yayın açısından atak.
- **4,95–6,4 sn:** pas golcüye varınca kare donar ("oynat, dur, anlat"). Pas şeridi, golcünün halkası ve şut hunisi görünür.
- **6,4–7,15 sn:** şut ve gol.
- **7,15–11 sn:** kale arkasından ters açıyla yarım hızda tekrar, ardından gol kartı.

```bash
# kırılma anı bulucunun önerdiği golle
python <skill>/scripts/tekrar3d.py <proje>/mac_verisi.json --kirilma <proje>/kirilma_adaylari.json -o <proje>/tekrar3d
# ya da dakikayla (aynı dakikada iki gol varsa --oyuncu)
python <skill>/scripts/tekrar3d.py <proje>/mac_verisi.json --dakika 46 -o <proje>/tekrar3d

python <skill>/scripts/render_al.py <proje>/tekrar3d --snapshots 1,4.4,5.6,6.6,8.4,10.5
python <skill>/scripts/render_al.py <proje>/tekrar3d --render -o <proje>/tekrar3d/out/tekrar3d.mp4
```

## Girdiler

- **Gol:** `events` içinde `type: "goal"` kaydı, dakika, golcü ve varsa asist.
- **Golün şutu:** `shots` içinde aynı dakika, takım ve oyuncuya ait `result: "goal"` kaydı.
  - `pos` zorunlu; yoksa sahne kurulmaz.
  - `goal_y` ve `goal_z` topun kaleye girdiği yer. Yoksa kale ortası kullanılır ve "kale izdüşümü" kaynaklılar listesinden çıkar.
  - `body_part` "Head" ise kafa vuruşu, "Left" geçiyorsa sol ayak.
- **Sahadakiler:** `lineups`'taki ilk 11. Golden önceki oyuncu değişiklikleri ve kırmızı kartlar uygulanır. Forma numarası ve deseni (`teams.*.pattern`) maç dosyasından gelir.

## Kaynaklı ve temsili

| Kaynaklı (maç dosyasından birebir) | Temsili (ekranda "TEMSİLİ CANLANDIRMA" yazar) |
| --- | --- |
| Dakika, golcü, asist, skor öncesi ve sonrası | Oyuncuların yerleri ve koşuları |
| Şut noktası, kale izdüşümü, xG | Pasın başladığı yer ve yolu |
| Kadro, forma numaraları, o dakikadaki değişiklikler | Kaleci forma renkleri |

- Ekranın altındaki satır yalnız dosyada bulunan kaynaklı alanları sayar, örneğin "şut noktası, kale izdüşümü, dakika, asist ve xG kaynaklı".
- Gol kartında kaynak satırı `source.citation` değeridir.
- Maç yayını görüntüsü, kulüp logosu ve oyuncu fotoğrafı yoktur. Figürler koddan yapılmış mankenlerdir.

## Koreografi kuralları

Yerleşimi `tekrar3d.py` belirler, `templates/tekrar3d/tekrar3d.js` yalnız çizer. Koreografi `tekrar3d_sahne.json` dosyasına yazılır; kontrol oradan yapılır.

- **Gol her zaman sağdaki kaleye (+x) atılır.** Golü atan takım sağa hücum eder. Skor tabelasında ev sahibi solda kalır.
- **Asistçi:**
  - Kanattaysa (`avg_pos` ya da diziliş yerinde v < 30 veya > 70), çizgiye yakından alçak orta yapar.
  - İçerideyse ara pas verir.
  - Asist yoksa topu golcü taşır.
- **Golcü:** şut noktasının yaklaşık 16 metre gerisinden koşar ve donmuş karede şut noktasındadır.
- **Savunma:**
  - Kaleci kale çizgisine yakın durur, şutta geç kalır.
  - Şut noktasına en yakın iki savunmacı golcüye geç kalarak yaklaşır.
  - Diğer oyuncular dizilişteki yerlerine göre yerleşir: savunan takım ceza sahası önünde toplanır, hücum eden takım ileri koşar.
- **Çakışmalar:** oyuncular arasında en az 2,1 m bırakılır. Pas eğrisine en az 1,5 m, markajcılar için 2,2 m mesafe kalır.
- **Kamera:** anahtarları şut noktasına göre hesaplanır. Ters açı kale arkasından çekilir. Uzak şutta kamera geri çekilir ve kaleyi de kadraja alır.

## Dosyalar ve lisans

- `templates/tekrar3d/tekrar3d.js`: çizim motoru. three.js `hf-seek` ile çizer. Kurulum bitene kadar `window.__hf.buildReady["tekrar3d"]` bekletilir.
- `templates/tekrar3d/three.module.js` + `three.core.js`: three.js 0.187.0, MIT lisanslı (`three_LICENSE.txt`).
  - Kaynak: npm, `three-0.187.0.tgz`.
  - SHA-512 değeri npm'nin yayımladığı değerle aynı. VirusTotal sonucu 0/62 (19 Aralık 2026).
  - SHA-256: `three.module.js` 104f5614…ee341, `three.core.js` 613e370f…78578.
- Render süresi: 11 saniyelik sahne 19 Aralık denemesinde yaklaşık 30 saniyede render edildi. Süre bilgisayara göre değişir.
