# v2.0 · Golün 3D tekrarı

`scripts/tekrar3d.py`, maç dosyasındaki bir golü 17–25 saniyelik 3D filme çevirir. Stadyum, çim, ışık, gerçek ölçekli insan modelleri ve topun fiziği `templates/stadyum3d/` motorundadır. Çıktı, render için hazır bir HyperFrames projesidir. Çekimler:
1. **Yayın kamerası:** atak, gerçek mesafelere göre oynar.
2. **Zaman durur:** top ayağa ya da alna değdiği anda donar, kamera golcünün çevresinde döner. Şut noktasının kaleye uzaklığı ve xG yazılır, kaleyi gördüğü açı sahaya çizilir.
3. **Topun arkasından:** şuttan kaleye kadar topla birlikte.
4. **Kalenin arkasından:** gol, file, kaleci.
5. **Kalecinin gözünden:** kendi elleri ve eldivenleriyle uçar.
6. **Sevinç** ve gol kartı.

Bir maçın bütün gollerini arka arkaya göstermek için 10–12 saniyelik kısa biçim vardır: atak ve gol, tek tekrar açısı, sevinç. Tek komutla: `mac_videosu.py … --tekrar hepsi` (kırılma anı tam uzunlukta, öbür goller kısa).

```bash
# kırılma anı bulucunun önerdiği golle
python <skill>/scripts/tekrar3d.py <proje>/mac_verisi.json --kirilma <proje>/kirilma_adaylari.json -o <proje>/tekrar3d
# ya da dakikayla (uzatmada --dakika 90+5, aynı dakikada iki gol varsa --oyuncu)
python <skill>/scripts/tekrar3d.py <proje>/mac_verisi.json --dakika 46 -o <proje>/tekrar3d

# kontrol karelerinin saniyeleri sahneye göre değişir: tekrar3d.py'nin son satırda yazdığı komut kullanılır
python <skill>/scripts/render_al.py <proje>/tekrar3d --snapshots <yazdığı saniyeler>
# ses (tribün, vuruş, file; hesapla üretilir) ve render
python <skill>/scripts/saha_sesi.py <proje>/tekrar3d/tekrar3d_sahne.json -o <proje>/tekrar3d/ses.wav
python <skill>/scripts/render_al.py <proje>/tekrar3d --render --audio <proje>/tekrar3d/ses.wav --no-norm -o <proje>/tekrar3d/out/tekrar3d.mp4
```

`mac_videosu.py` bunların hepsini kendisi yapar. `--kontrol` ile kontrol karelerini, `tekrar3d_sahne.json` içindeki `kontrol_anlari` alanından okur.

Aynı golün içinde konuşarak gezmek için: `python <skill>/scripts/canli.py <proje>/tekrar3d` ([kareden3d.md](kareden3d.md) §7).

| Seçenek | Ne yapar |
| --- | --- |
| `--isik oto\|gece\|aksam\|gunduz` | `oto`: golün atıldığı saatte güneşin yüksekliği hesaplanır |
| `--hava oto\|acik\|parcali\|bulutlu\|yagmurlu` | `oto`: maç dosyasındaki hava |
| `--sevinc oto\|diz\|ucak\|zipla` | Golcünün sevinci: dizlerinin üstünde kayar, kollarını açıp koşar, zıplayıp yumruğunu sıkar. `oto`: golün dakikasına göre değişir |
| `--kisa N` | 10–12 saniyelik biçim. Tekrar açısı N'e göre değişir: 0 kalenin arkası, 1 kalecinin gözü, 2 topun arkası, 3 yine kalenin arkası… |
| `--motor stadyum\|eski` | `eski`: v1.7'nin hızlı, basit figürlü tekrarı. Ekran kartı zayıf bilgisayar için |

## Girdiler

- **Gol:** `events` içinde `type: "goal"` kaydı, dakika, golcü ve varsa asist.
- **Golün şutu:** `shots` içinde aynı takım ve oyuncuya ait `result: "goal"` kaydı. Kaynağın olay listesi ile şut haritası dakikayı bir farklı yazabiliyor; bu yüzden bir dakikalık fark kabul edilir. Ekrana olay listesindeki dakika yazılır.
  - `pos` zorunlu; yoksa sahne kurulmaz.
  - `goal_y` ve `goal_z` topun kaleye girdiği yer ([mac_verisi_semasi.md](mac_verisi_semasi.md) §3.4). Yoksa kale ortası kullanılır ve "kale izdüşümü" kaynaklılar listesinden çıkar.
  - `body_part` "Head" ise kafa vuruşu, "Left" geçiyorsa sol ayak.
  - `situation` atağın türünü belirler: `penalty`, `corner`, `free-kick`, `set-piece`, `throw-in-set-piece`.
- **Golün pas zinciri (isteğe bağlı):** golün `sequence` alanı. Topu golcüye veren oyuncu, topun çıktığı yer ve kalecinin şut anındaki yeri buradan alınır. Yoksa bunlar temsilidir. Alanlar: [mac_verisi_semasi.md](mac_verisi_semasi.md) §3.7.
- **Saat ve hava (isteğe bağlı):** `match.kickoff_utc`, `match.second_half_utc`, `match.weather`. Yoksa ışık gecedir.
- **Sahadakiler:** `lineups`'taki ilk 11. Golden önceki oyuncu değişiklikleri ve kırmızı kartlar uygulanır. Aynı dakikadaki olaylarda dosyadaki sıra geçerlidir. Golcü ve asist yapan her durumda sahadadır. Forma numarası ve deseni (`teams.*.pattern`) maç dosyasından gelir.

## Kaynaklı ve temsili

| Kaynaklı (maç dosyasından birebir) | Temsili (ekranda "TEMSİLİ CANLANDIRMA" yazar) |
| --- | --- |
| Dakika, golcü, asist, skor öncesi ve sonrası | Oyuncuların yerleri, koşuları, hareketleri ve yüzleri |
| Şut noktası, kale izdüşümü, xG | Topun havadaki yolu |
| Topun golcüye geldiği yer (dosyada `sequence` varsa) | Topun geldiği yer (dosyada `sequence` yoksa) |
| Kadro, forma numaraları, o dakikadaki değişiklikler | Kaleci forma renkleri, stat, tribün, sevinç |
| Hava ve başlama saati (dosyada varsa) | Güneşin yönü: stadın hangi yöne baktığı bilinmez, saha kuzey-güney sayılır |

- Ekranın altındaki satır yalnız dosyada bulunan kaynaklı alanları sayar, örneğin "pasın ve şutun yeri, golün girdiği yer, dakika, asist ve xG gerçek maç verisinden".
- **"KALEYE x m"** kaynaktaki şut noktasından hesaplanır; `tekrar3d_sahne.json` içinde `hesaplanan` altında durur.
- **Kaleci kaynağa yakındır:** şut anında dosyadaki yerinde durur. Top içinden geçecekse en çok 2–3 metre yana kaydırılır. Bu yüzden ekranda kaynaklı diye yazılmaz.
- **Tribün golü atana göre davranır:** ev sahibi atınca stat patlar; konuk takım atınca ev sahibi tribünü susar, deplasman köşesi sevinir. Ses de öyle üretilir.
- **Güneşin yüksekliği** tarihten, saatten ve ev sahibinin şehrinden hesaplanır. Aynı maçın 19. dakikası gündüz, 90. dakikası akşam olabilir.
- Gol kartında kaynak satırı `source.citation` değeridir.
- Maç yayını görüntüsü, kulüp logosu, reklam ve oyuncu fotoğrafı yoktur.

## Koreografi kuralları

Yerleşimi `tekrar3d.py` belirler, `gol3d.py` onu motorun sahnesine çevirir. Koreografi `tekrar3d_sahne.json` dosyasına yazılır; kontrol oradan yapılır.

- **Gol her zaman sağdaki kaleye (+x) atılır.** Golü atan takım sağa hücum eder. Skor tabelasında ev sahibi solda kalır.
- **Atağın türü** (komut "atak:" satırında yazar):

  | Tür | Ne zaman | Diziliş |
  | --- | --- | --- |
  | pas, orta | Zincirde golcüden önceki pas ya da orta. Zincir yoksa asist yapan oyuncudan, temsili yerden | Akan oyun: savunan takım kendi ceza sahasının önünde, hücum eden ileri koşar |
  | seken top | Golcüden önceki halka pas değil: takım arkadaşının dönen şutu ya da topa dokunuşu | Akan oyun |
  | korner | Zincir köşeden başlıyor ya da `situation` korner | İki takım da ceza sahasında, vuran köşede |
  | penaltı | `detail` ya da `situation` penaltı | Vuran ve kaleci dışında herkes ceza sahasının ve yayın dışında |
  | serbest vuruş | `situation: "free-kick"` ve zincirde pas yok | 2–4 kişilik baraj 9,15 m'de; top barajın üstünden geçer |
  | kaynakta pas yok | Zincirde pas, olayda asist yok | Topu golcü kendi sürer. Kafa golünde top temsili bir yerden gelir |

- **Kendi kalesine gol:** top hücum eden takımdan gelir, son dokunan savunmacı ya da kalecidir. Etikette "(K.K.)", kartta "KENDİ KALESİNE GOL" yazar. Asist ve xG yazılmaz, sevinç çekimi yoktur.
- **Golcü:** topu aldığı yer ile şut noktası arasında 2 metreden fazla varsa topu oraya kadar sürer. Donmuş karede şut noktasındadır.
- **Asist:** kaynağın yazdığı asistçi sahada olduğu hâlde zincirde yoksa pası yine o verir. Pasın çıktığı yer o zaman temsilidir.
- **Şut:** top kale çizgisini kaynaktaki izdüşümden geçer. Şut mesafeyle uzar (0,35–1,7 sn).
- **Ofsayt görünmez:** pas anında kaleden ikinci rakip en az golcünün hizasındadır. Canlı odada "ofsayt çizgisini çek" bu sahnede çalışmaz: yerler temsili olduğu için ölçülecek bir şey yoktur.
- **Kalecinin önü açıktır:** oyun içindeki golde şut anında kaleciyle golcünün arasında kimse durmaz; kalecinin gözünden bakan kamera şutu görür. Penaltı, serbest vuruş ve kalabalık duran toplarda bu kural yoktur.
- **Savunma:** kaleci şuta geç kalır. Şut noktasına en yakın iki rakip golcüye geç kalarak yaklaşır (penaltı ve serbest vuruş dışında).
- **Çakışmalar:** oyuncular arasında en az 2,1 m, topun yerden gittiği yolda 1,5 m aralık hedeflenir. Çok kalabalık ceza sahasında bu aralık kısalabilir. Kamera, önünü kapatan oyuncuyu saydamlaştırır.

## Render

- Sahne ekran kartında kurulur ve açılması uzun sürer. `render_ayar.json` render'ı kendiliğinden 2 işçiye ve uzun bekleme süresine alır; elle ayar gerekmez.
- 22 Aralık denemesi (GTX 1660 Ti): 21 saniyelik film taslak kalitede 3 dakika 14 saniye. Süre bilgisayara ve o anki yüke göre değişir.
- Kontrol kareleri de aynı dosyadaki süreyi kullanır (en çok 170 saniye). Bilgisayar çok yoğunken sahne yine yetişmezse öbür programlar kapatılıp komut yeniden çalıştırılır.
- Motorun dosyaları, ölçüleri ve lisansları: [stadyum_motoru.md](stadyum_motoru.md).
