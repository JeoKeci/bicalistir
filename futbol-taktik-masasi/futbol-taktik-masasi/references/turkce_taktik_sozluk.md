# Türkçe Futbol Anlatımı → Taktik DSL Eşleme Sözlüğü

AI ajanı, konuşma transkriptini `taktik_senaryo.json`'a çevirirken aşağıdaki Türkçe kalıpları doğrudan karşılık gelen DSL aksiyonlarına dönüştürür.

## 1. Kadro Sayımı ve Mevki Eşlemeleri (`place_player`)

| Konuşma İfadesi | Slot | Kanonik `[u, v]` (Ev Sahibi) |
| --- | --- | --- |
| kalede / kaleci | `GK` | `[6, 50]` |
| sağ bek / sağ savunma | `RB` | `[26, 86]` |
| sol bek / sol savunma | `LB` | `[26, 14]` |
| sağ stoper | `RCB` | `[22, 62]` |
| sol stoper | `LCB` | `[22, 38]` |
| merkez stoper / üçlünün ortası | `CB` | `[20, 50]` |
| 6 numara / ön libero / defansif orta saha | `CDM` | `[39, 50]` |
| sağ 8 / sağ iç | `RCM` | `[53, 70]` |
| sol 8 / sol iç | `LCM` | `[53, 30]` |
| 10 numara / ofansif orta saha / serbest 10 | `CAM` | `[66, 50]` |
| sağ kanat / sağ açık / çizgide sağda | `RW` | `[73, 88]` |
| sol kanat / sol açık / çizgide solda | `LW` | `[73, 12]` |
| sağ kanat bek (3'lüde) | `RWB` | `[50, 90]` |
| sol kanat bek (3'lüde) | `LWB` | `[50, 10]` |
| santrfor / 9 numara / forvet | `ST` | `[82, 50]` |
| çift forvet (sol / sağ) | `LST` / `RST` | `[81, 37]` / `[81, 63]` |

## 2. Diziliş İfadeleri (`set_formation`)

- *"4-3-3 dizilirse / 4-3-3 oynarken"* → `set_formation` `"4-3-3"`
- *"3-5-2'ye dönerse / üçlü savunma"* → `set_formation` `"3-5-2"`
- *"top bizdeyken 3-2-5 oluyor / bekler içe girince"* → `set_formation` `"3-2-5"`
- *"5-4-1 kapalı blok / 5-4-1 karşılıyor"* → `set_formation` `"5-4-1"`
- **Dil sürçmesi koruması:** Konuşmacı yanlışlıkla *"4-4-3"* gibi toplamı 11 saha oyuncusu eden (kaleciyle 12 kişi!) bir diziliş söylerse, doğrulayıcı uyarır; bağlama göre `4-3-3` veya `4-2-3-1` önerilir, ya da konuşmacı gerçekten şaka/hata örneği veriyorsa `allow_invalid_count: true` ile açıkça işaretlenir.

## 3. Koşu, Bindirme ve Kaçış Kalıpları (`run_arrow`)

| Konuşma İfadesi | Aksiyon ve Yol Şekli |
| --- | --- |
| *"X şu alana kaçıp boşa çıkmalı"* | `run_arrow`, `follow_arrow: true`, `style: "curved_dashed"`, hedef `v` iç koridor veya savunma arkası |
| *"bek çizgiden bindiriyor / bindirme yapıyor"* | Bek için `v=92` (veya `v=8`) çizgi boyunca ileri `u: 30 → 76` kavisli ok + `follow_arrow: true` |
| *"kanat içeri kat ediyor"* | `RW`/`LW` için çizgiden (`v=88`/`12`) ceza sahası içine (`u=84, v=62`/`38`) içe kıvrılan ok |
| *"savunma arkasına sarkıyor / koşu atıyor"* | Rakip stoper hattının (`u≈74`) arkasına (`u=89`) dikey hız oku |
| *"ikinci hattan / geriden ceza sahasına koşu"* | Orta saha (`u=55`) → penaltı noktası (`u=84, v=50`) dikey ok |
| *"stoperi üstüne çekip..."* | Önce hücumcu geriye/yana `run_arrow`, hemen ardından rakip stopere `move_player` (`leave_ghost: true`) |

## 4. Boşluk, Koridor ve Baskı Kalıpları (`highlight_zone`)

| Konuşma İfadesi | Alan Tanımı ve Ayar |
| --- | --- |
| *"bu alanda boşluk oluşuyor / boşalan aralık"* | `highlight_zone` (`shape: "ellipse"` veya `"polygon"`), `style: "hatched_red"`, **`clear_opponents: true`**, `label: "BOŞALAN ARALIK"` |
| *"sağ iç koridor / half-space"* | `shape: "corridor"`, `u_range: [55, 86]`, `v_range: [64, 82]`, `style: "hatched_lime"` |
| *"sol kanat savunması / koridoru"* | `shape: "corridor"`, `u_range: [18, 65]`, `v_range: [2, 24]`, `style: "hatched_red"` |
| *"hatlar arası boşluk / cep"* | Rakip defans ve orta saha hattı arası: `u_range: [60, 74]`, `v_range: [24, 76]`, `clear_opponents: true` |
| *"bek ile stoper arası"* | `shape: "ellipse"`, rakip `LB`–`LCB` veya `RB`–`RCB` ortasında, `clear_opponents: true`, `label: "BEK–STOPER ARASI"` |
| *"ikisinin ortasında kaldı (2v1)"* | İki hücumcu + bir savunmacı üstünde `link_players` + `callout` (`"2v1"`) |
| *"takip etmiyor / markaj yok"* | Boştaki oyuncuda `callout` (`"TAKİP YOK"`, `variant: "danger"`) |

## 5. Anlatım Temposu ve Görsel Hijyen
- Her `8–15` saniyede bir net görsel durum değişimi olmalı (oyuncu hareketi, tarama, pas veya kamera yakınlaşması).
- Aynı anda ekranda en fazla `3` ok ve `2` taranmış alan tut; faz değişiminde mutlaka `clear_overlays` çağır.
- Oyuncu adları en çok bozulan kelimelerdir (örn. ipucusuz Whisper *"Grimhut"*, *"Muric"* yazdı; doğrusu *"Greenwood"*, *"Muriqi"*):
  - Önce `ses_coz.py --isimler "Greenwood, Muriqi, ..."` ile adlar modele ipucu olarak verilir.
  - Yine de yanlış kalan ad, senaryonun kökünde `"caption_fixes": {"Yanlış": "Doğru"}` ile altyazıda düzeltilir.
  - Oyuncu `label`'ları JSON yazılırken doğru yazımla girilir.
