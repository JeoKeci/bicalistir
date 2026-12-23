# Taktik Koreografi DSL Şeması (`taktik_senaryo.json`)

## 1. Kanonik Saha Koordinat Sistemi (`[u, v]`)

Tüm koordinatlar **`0` ile `100` arasında normalize tek bir kanonik uzayda** yazılır. Bu sayede **aynı JSON** hiçbir koordinat değişmeden hem `16:9` yatay sahaya, hem `9:16` dikey sahaya, hem `2.5D` izometrik sahaya otomatik uyarlanır.

- **`u` (`0 → 100`):** Derinlik (Ev sahibi kale çizgisinden rakip kale çizgisine)
  - `u = 0`: Ev sahibi kale çizgisi (Ev sahibi kaleci ≈ `u = 6`)
  - `u = 16.5`: Ev sahibi ceza sahası çizgisi
  - `u = 33`: 1. Bölge / 2. Bölge sınırı
  - `u = 50`: Orta saha çizgisi
  - `u = 67`: 2. Bölge / 3. Bölge sınırı
  - `u = 83.5`: Rakip ceza sahası çizgisi
  - `u = 100`: Rakip kale çizgisi (Rakip kaleci ≈ `u = 94`)
- **`v` (`0 → 100`):** Genişlik (Ev sahibinin sol taç çizgisinden sağ taç çizgisine)
  - `v = 0–18`: **Sol kanat** (çizgi ≈ `10`)
  - `v = 18–36`: **Sol iç koridor (Left Half-Space)** (merkez ≈ `27`)
  - `v = 36–64`: **Merkez koridor** (eksen `50`)
  - `v = 64–82`: **Sağ iç koridor (Right Half-Space)** (merkez ≈ `73`)
  - `v = 82–100`: **Sağ kanat** (çizgi ≈ `90`)

> **Eşleme:**
> - Yatay saha (`16:9`): `ekranX = u`, `ekranY = v` (soldan sağa hücum)
> - Dikey saha (`9:16`): `ekranX = v`, `ekranY = 100 - u` (aşağıdan yukarı hücum)

---

## 2. Kök JSON Yapısı

```json
{
  "version": "1.0",
  "caption_fixes": { "Grimhut": "Greenwood" },
  "meta": {
    "title": "Fenerbahçe – Trabzonspor: Sağ Koridor Şifresi",
    "eyebrow": "TAKTİK MASASI · CANLI ANALİZ",
    "brand": "Taktik Masası",
    "duration": 38.0,
    "aspect": "16:9",
    "theme": "dark-cockpit",
    "chroma": false
  },
  "teams": {
    "home": {
      "name": "EV SAHİBİ",
      "short": "EV",
      "color": "#D4FF2A",
      "stroke": "#0B1114",
      "text_color": "#0B1114"
    },
    "away": {
      "name": "RAKİP",
      "short": "RKP",
      "color": "#4DA6FF",
      "stroke": "#0B1114",
      "text_color": "#0B1114"
    }
  },
  "initial_players": [],
  "events": [],
  "captions": []
}
```

### Kök alanlar
- `caption_fixes` *(opsiyonel)*: `derle.py --transkript` altyazı kurarken Whisper'ın yanlış yazdığı kelimeleri düzeltir.
  - Biçim: `{"yanlış": "doğru"}`. Tek kelime eşlenir; büyük/küçük harf duyarsızdır, noktalama korunur.
  - Örnek: `"Grimhuda": "Greenwood'a"`.
  - `ses_coz.py --isimler` ile adlar çoğunlukla doğru gelir; bu alan kalanlar içindir.
- `_` ile başlayan her alan nottur (`"_not": "..."`); motor ve doğrulayıcı yok sayar. Bu kural olaylar ve oyuncular için de geçerlidir.
- Bilinmeyen alan adı (yazım hatası) motor tarafından sessizce yok sayılır. `senaryo_dogrula.py` bunları **UYARI** olarak, benzer doğru adı önererek yazar.

### `meta` Alanları
- `duration` *(float)*: Toplam video süresi (sn). Zorunludur; tek istisnası `derle.py`'ye `--audio` ya da `--transkript` verilmesidir, o zaman eksikse ses süresinden doldurulur. Ses `duration`'dan uzunsa derleyici uyarır (sesin sonu kesilir).
- `aspect`: `"16:9"` (`1920×1080`, yatay saha) veya `"9:16"` (`1080×1920`, dikey saha).
- `theme`: `"dark-cockpit"` | `"tactical-notebook"` | `"isometric-25d"`.
- `orientation` *(opsiyonel)*: Varsayılan olarak `16:9 → "horizontal"`, `9:16 → "vertical"`. İstenirse `16:9`'da da `"vertical"` zorlanabilir.
- `chroma` *(bool)*: `true` ise dış arka plan `#00B140` yeşil ekran olur.
- `auto_focus` *(bool, varsayılan `true`, v1.2)*: o an anlatılan oyuncu parlar, diğerleri söner. Ayrıntı 4b'de. `false` kapatır.
- `prevent_overlap` *(bool, varsayılan `true`, v1.3)*: üst üste binen oyuncu pullarını deterministik olarak birbirinden ayırır (2D ve 2.5D ekran mesafesine göre). `false` kapatır.
- `stadium_fx` *(bool, varsayılan `true`, v1.3)*: koyu ve 2.5D temalarda stadyum projektör ışık huzmelerini ve gol flâşını açar/kapatır. Defter temasında ve `chroma: true` modunda otomatik kapalıdır.

### `teams` Alanları
- `name`, `short`, `color`, `stroke`, `text_color`: ad, kısa ad (rozette), pul rengi, pul konturu, numara rengi.
- `pattern` *(v1.2)*: forma deseni.
  - `"solid"` (varsayılan), `"stripes"` (dikey çubuk), `"hoops"` (yatay çubuk), `"halves"` (iki yarım), `"sash"` (çapraz bant).
  - Desen pulda ve başlıktaki renk kutucuğunda görünür. Ortadaki bant ana renkte kalır; numara ana renkte konturla okunur.
- `color2` *(v1.2)*: desenin ikinci rengi. Yoksa pul düz renk çizilir, doğrulayıcı uyarır.
- Defter temasında pullar her zaman sarı ve mavidir; desen ve takım rengi kullanılmaz.
- Kulüp logosu ve oyuncu fotoğrafı kullanılmaz. Forma rengi, deseni ve numara yeter.

---

## 3. Olaylar (`events`) Kataloğu

Her olay en az `"t"` (başlangıç saniyesi) ve `"type"` içerir.

### 3.1 `place_player` — Oyuncuyu Konuşma Anında Sahaya Koy
```json
{
  "t": 1.2,
  "type": "place_player",
  "id": "ahmet",
  "label": "Ahmet",
  "number": 1,
  "team": "home",
  "slot": "GK",
  "pos": [6, 50],
  "highlight": true,
  "duration": 0.55
}
```
- `pos` verilmezse `slot` (`GK`, `LB`, `LCB`, `RCB`, `RB`, `CDM`, `LCM`, `RCM`, `CAM`, `LW`, `RW`, `ST` vb.) otomatik standart koordinata çözülür.
- `highlight: true` kısa bir sonar halkası yayar.

### 3.2 `place_team` — Bir Takımın Tamamını Dizilişle Yerleştir
```json
{
  "t": 0.2,
  "type": "place_team",
  "team": "away",
  "formation": "4-4-2",
  "stagger": 0.06,
  "players": [
    {"id": "r_gk", "slot": "GK", "label": "Kaleci", "number": 1},
    {"id": "r_lb", "slot": "LB", "label": "Sol Bek", "number": 3}
  ]
}
```
- `players` eksik veya boş bırakılırsa dizilişin tüm 11 oyuncusu otomatik numara ve mevki etiketiyle doldurulur!
- `stagger`: Her oyuncunun sırayla giriş gecikmesi (sn).

### 3.3 `set_formation` — Anlık Diziliş Geçişi (`4-3-3 → 3-5-2`)
```json
{
  "t": 12.5,
  "type": "set_formation",
  "team": "home",
  "formation": "3-5-2",
  "duration": 1.3,
  "badge_text": "4-3-3 → 3-5-2",
  "overrides": {
    "mehmet": [58, 72]
  }
}
```
- Takımdaki tüm mevcut oyuncular rol yakınlığına göre yeni diziliş slotlarına yumuşak (`easeInOutCubic`) kayar.
- `overrides`: İsteğe bağlı olarak belirli oyuncuları özel `[u, v]` noktasına çeker.
- Takımın sahada hiç oyuncusu yoksa dizilişin 11 oyuncusu otomatik id'lerle girer: `<takım>_<slot>_<sıra>`, örn. `away_gk_0`, `away_lb_1`. Sonraki olaylar bu id'leri kullanabilir.
- Toplamı 10 olmayan diziliş (`4-4-3` = kaleciyle 12 kişi) **HATA** verir. Konuşmacı bunu bilerek örnek veriyorsa `"allow_invalid_count": true` verilir; o zaman oyuncular kaymaz, yalnız rozet görünür (örn. `"badge_text": "4-4-3 ✗ 12 KİŞİ"`).

### 3.4 `run_arrow` — Koşu / Boşa Kaçış Oku Çiz ve Oyuncuyu Ok Üstünde Koştur
```json
{
  "t": 19.0,
  "type": "run_arrow",
  "id": "mehmet_kacis",
  "player": "mehmet",
  "path": [[36, 72], [58, 86], [76, 74]],
  "arrow_draw_sec": 0.65,
  "run_delay_sec": 0.45,
  "run_duration_sec": 1.6,
  "follow_arrow": true,
  "style": "curved_dashed",
  "color": "#D4FF2A",
  "label": "BOŞA KAÇIŞ",
  "keep_arrow_until": 28.0
}
```
- `path`: 2 nokta (düz/hafif yay) veya 3 nokta (`[başlangıç, kontrol, hedef]` kuadratik Bezier eğrisi). İlk nokta verilmezse oyuncunun o anki konumu otomatik başlangıç alınır!
- `follow_arrow: true`: Oyuncu tam olarak çizilen Bezier eğrisi üzerinde hareket eder ve sonunda hedef noktada kalır.
- `style`: `"curved_dashed"` | `"solid"` | `"dribble_wave"` | `"press_red"`.

### 3.5 `move_player` — Oyuncuyu Oksuz Kaydır / Çek (`pull_defender` dahil)
```json
{
  "t": 23.0,
  "type": "move_player",
  "player": "r_lcb",
  "to": [66, 62],
  "duration": 1.1,
  "leave_ghost": true
}
```
- `leave_ghost: true`: Oyuncunun terk ettiği eski konumda soluk kesikli hayalet çember bırakır (savunmacının yerini nasıl boşalttığını net gösterir!).

### 3.6 `highlight_zone` — Boşluk / Koridor Tarama + Rakip Açılması
```json
{
  "t": 24.0,
  "type": "highlight_zone",
  "id": "bosluk_sag_ic",
  "shape": "polygon",
  "points": [[68, 56], [88, 56], [88, 84], [68, 84]],
  "style": "hatched_red",
  "label": "BOŞALAN ALAN",
  "clear_opponents": true,
  "clear_team": "away",
  "clear_margin": 8,
  "fade_in": 0.6,
  "until": 34.0
}
```
- `shape`: `"polygon"` (`points: [[u,v], ...]`) veya `"ellipse"` (`center: [u,v]`, `rx`, `ry`, `angle`) veya `"corridor"` (`u_range: [u1,u2]`, `v_range: [v1,v2]`).
- `style`: `"hatched_red"` (tehlike/boşluk tarama) | `"hatched_lime"` (fırsat alanı) | `"hatched_blue"` | `"soft_glow"`.
- **`clear_opponents: true`:** Belirtilen alanın içine (veya `clear_margin` yakınına) düşen `clear_team` (varsayılan `"away"`) oyuncuları otomatik olarak alan sınırının dışına doğru kaydırılır; böylece taranan bölgede **rakip oyuncu kalmaz**!

### 3.7 `pass_ball` — Top Hareketi / Pas / Yayın Şut Konisi
```json
{
  "t": 26.2,
  "type": "pass_ball",
  "from": "semedo",
  "to": "mehmet",
  "duration": 0.85,
  "lofted": false,
  "show_trail": true,
  "trail_until": 31.0,
  "cone": true,
  "color": "#D4FF2A",
  "is_goal": false,
  "impact": true
}
```
- `from` ve `to` bir oyuncu `id`'si veya `[u, v]` koordinatı olabilir. `lofted: true` ise top havadan yay çizerek büyüyüp küçülür ve yere gölge bırakır.
- **v1.3 Yayın Efektleri:**
  - `cone: true`: topun arkasından hedefe doğru genişleyen yarı saydam yayın konisi ve parlak çekirdek izi çizer.
  - `impact: true`: top hedefe vardığında yayılan darbe halkası çıkarır.
  - `is_goal: true`: topun varış anında (`t + duration`) otomatik olarak bir `fx_burst` (üçlü şok dalgası + 18 kıvılcım + kamera titreşimi + stadyum flâşı + `"GOL!"` rozeti) tetikler. İsteğe bağlı `goal_label`, `burst_duration`, `shake`, `flash`, `color` ile özelleştirilir.

### 3.8 `link_players` — Üçgen / Savunma Hattı / 2v1 Bağlantısı
```json
{
  "t": 28.0,
  "type": "link_players",
  "id": "sag_ucgen",
  "players": ["semedo", "greenwood", "oguz"],
  "closed": true,
  "fill_alpha": 0.14,
  "color": "#D4FF2A",
  "label": "SAĞ ÜÇGEN",
  "until": 34.0
}
```

### 3.9 `callout` — Oyuncu veya Saha Üstü Vurgu Etiketi
```json
{
  "t": 25.2,
  "type": "callout",
  "id": "uyari_1",
  "anchor": "mehmet",
  "offset": [0, -7],
  "text": "TAKİP YOK!",
  "variant": "danger",
  "until": 31.0
}
```
- `variant`: `"accent"` (limon) | `"danger"` (kırmızı) | `"info"` (mavi) | `"neutral"` (koyu).
- `offset` balonun tercih edilen yeridir; birim ≈ 6 px. Varsayılan `[0, -7]`, yani oyuncunun üstü.
  - Balon o yerde bir oyuncuyu (kendi oyuncusu dahil) örtecekse motor onu ayna konuma ya da en yakın boş yana kaydırır. Kaydırma yumuşak olur.
  - Metin 28 karakteri geçerse doğrulayıcı uyarır; uzun balon sahayı kapatır.

### 3.10 `camera_focus` — Saha Kamera Yakınlaştırma / Kaydırma
```json
{
  "t": 22.0,
  "type": "camera_focus",
  "preset": "attack_half",
  "duration": 1.0
}
```
- Hazır önayarlar: `"full"`, `"attack_half"`, `"defense_half"`, `"left_corridor"`, `"right_corridor"`, `"center"`, `"opponent_box"`, `"own_box"` veya özel `zoom` + `center: [u, v]`.

### 3.11 `phase_banner` — Kısa Faz / Başlık Kartı
```json
{
  "t": 12.0,
  "type": "phase_banner",
  "eyebrow": "DİZİLİŞ DEĞİŞİMİ",
  "title": "4-3-3 → 3-5-2",
  "duration": 2.4
}
```

### 3.12 `clear_overlays` — Ok / Tarama / Bağlantı Temizliği
```json
{
  "t": 18.5,
  "type": "clear_overlays",
  "keep": []
}
```

### 3.13 `data_card` — Veri Kartı (v1.2)
Tahtanın üstüne kart açılır, arkadaki saha kararır. Altyazı ve başlık kartın üstünde kalır; tahta arkada oynamaya devam eder.
```json
{
  "t": 3.0,
  "type": "data_card",
  "id": "kart_istatistik",
  "kind": "stat_compare",
  "duration": 5.0,
  "eyebrow": "İLK YARI",
  "title": "Maçın özeti",
  "data": { "rows": [ { "label": "Şut", "home": 14, "away": 6 } ] },
  "kaynak": "Opta, 17.12.2026"
}
```
- `kind`: kartın türü, aşağıdaki beşinden biri.
- `duration` *(varsayılan 4,5 sn)*. Kart 0,45 sn'de açılır, 0,35 sn'de kapanır. Sayılar sıfırdan sayarak gelir, çubuklar dolar.
- `eyebrow`, `title`: kartın üstündeki küçük başlık ve büyük başlık. İkisi de isteğe bağlı.
- `kaynak`: kartın altındaki "Kaynak: ..." satırı.
  - Kanal kuralı: ekrandaki her sayı birincil kaynakta birebir bulunur. Kaynak yoksa doğrulayıcı uyarır.
  - Örnek veride bile kaynak satırı bunu söyler: `"Örnek veri · gerçek maç değil"`.
- `scrim` *(varsayılan `true`)*: `false` ise arkadaki saha kararmaz.
- Aynı anda tek kart. İki kart üst üste binerse doğrulayıcı uyarır.
- Sayı biçimi Türkçedir: `1.84` → `1,84`, `347342` → `347.342`.
  - Ondalık hane sayının yazılışından okunur; `decimals` (0-3) ile zorlanır.
  - `prefix` ve `suffix` sayının önüne ve arkasına eklenir: `"prefix": "%"` → `%58`, `"suffix": " km"` → `112,4 km`.

**Türler ve `data` alanları:**

| `kind` | Ne gösterir | `data` |
| --- | --- | --- |
| `stat_compare` | İki takımın istatistikleri yan yana, ortada pay çubukları | `rows`: en çok 5 satır, her biri `{label, home, away}` + isteğe bağlı `prefix`/`suffix`/`decimals`. Büyük değer parlak yazılır. |
| `big_number` | Tek büyük sayı | `value`, `label`, `sub` (alt satır), `team` (sayı o takımın renginde) + `prefix`/`suffix`/`decimals` |
| `waffle` | 10×10 kutu grafiği, yüzde kadar kutu alttan dolar | `value` (0-100), `label`, `team` + `prefix`/`suffix` |
| `shot_map` | Rakip yarı sahada şutlar; daire büyüklüğü xG | `shots`: `{pos: [u, v], xg, result}`; `result` = `goal` (dolu), `saved` (isabetli, içi açık), `blocked` ya da `off` (isabetsiz, kesik çizgi). Ayrıca `team`, `summary` (sağdaki özet satırı, örn. `"14 şut · 1,84 xG"`). Harita yalnız u 50-100 aralığını gösterir. |
| `player_card` | Oyuncu kartı: forma desenli numara diski, ad, mevki, en çok 4 istatistik | `name`, `number`, `team`, `position`, `stats`: `{label, value}` + `prefix`/`suffix`/`decimals` |

Tam örnek: `examples/demo_veri_kartlari.json` (beş tür, desenli formalar; sayılar uydurma).

### 3.14 `heatmap` — Canlı Termal Isı Haritası (v1.3)
Gerçek maç temas noktalarını (`[[u, v], ...]` veya ağırlıklı `[[u, v, w], ...]`) perspektif uyumlu termal katman (zümrüt → sarı → turuncu → kırmızı) olarak çim üstüne ve saha çizgilerinin içine kırparak çizer.
```json
{
  "t": 14.0,
  "type": "heatmap",
  "id": "hm_greenwood",
  "points": [[68, 74], [72, 78], [76, 68], [84, 58]],
  "label": "ISI HARİTASI · M. GREENWOOD",
  "intensity": 0.88,
  "radius": 9.0,
  "fade_in": 0.65,
  "until": 18.0
}
```
- `points`: kanonik `[u, v]` (0–100) koordinat listesi (isteğe bağlı 3. eleman ağırlık).
- `intensity` *(varsayılan `0.85`)*, `radius` *(varsayılan `8.5`, saha birimi)*, `fade_in` *(varsayılan `0.7` sn)*.
- `clear_overlays` ile `id` belirtilmezse otomatik kapatılır.

### 3.15 `fx_burst` — Gol / Darbe Patlaması & Kamera Titreşimi (v1.3)
Gol anında veya kritik bir taktik darbede deterministik kamera titreşimi, üçlü şok dalgası halkası, 18 tohumlu kıvılcım çizgisi, radyal stadyum flâşı ve kinetik rozet üretir (sıfır `Math.random()`, paralel render'da kare garantili).
```json
{
  "t": 11.4,
  "type": "fx_burst",
  "id": "gol_patlama",
  "pos": [99.5, 50],
  "kind": "goal",
  "label": "51' GOL!",
  "duration": 1.65,
  "shake": 1.0,
  "flash": true,
  "color": "#D4FF2A"
}
```
- `pos` (`[u, v]`) veya `anchor` (oyuncu `id`'si).
- `kind`: `"goal"` | `"impact"` | `"pulse"`. `shake`: titreşim şiddeti (`0` kapatır, `1.0` varsayılan gol darbesi).

---

## 4. Etiket Yerleşimi (otomatik)

Etiketlerin yeri senaryoda verilmez. Motor her 0,4 sn'de yeniden yerleştirir. Sonuç yalnız zamana bağlıdır, paralel render'da da aynı kareler çıkar.

**Geçiş:**
- Etiket aynı yanda kalıyorsa (kamera yaklaşırken, oyuncu koşarken) yumuşak kayar.
- Başka yana geçiyorsa (alttan üste gibi) kaymaz; eski yerinde söner, yeni yerinde belirir. Kayarsa kendi pulunun üstünden geçerdi.
- Geçiş dilimin ikinci yarısında olur, 0,2 sn sürer. `render_al.py --snapshots auto` kontrol karelerini bu geçişin dışına koyar.
- Balon, ok ve oyuncu daha görünmeden bir dilim önce yerleşime girer, sönüşü bitene kadar da kalır. Böylece öbür etiketler önceden yer açar, ilk karede sıçrama olmaz.
- Seçilen yer kadraj kenarından taşıyorsa etiket içeri itilir; yazı kenarda kesilmez.

**Yerleşim sırası:**
1. Alan etiketleri ve gol rozeti (`goal_label`, `fx_burst` yazısı) sabittir; öbür yazılar onlardan kaçar.
2. Vurgu balonları yazarın `offset`'inde durur; bir oyuncuyu örtecekse kayar.
3. Ok etiketleri okun 5 noktası × iki yan arasından seçilir. Koşan oyuncunun son konumu sayılır, böylece etiket koşu sırasında oyuncudan kaçmaz.
4. Bağlantı (üçgen) etiketleri ağırlık merkezi ya da çevresine konur.
5. Oyuncu adları alt, üst, sağ, sol ve çaprazlar arasından seçilir.

**Oyuncu adlarında öncelik:**
- En önce o an anlatılan oyuncu: balon, ok, bağlantı ya da pasın oyuncusu.
- Sonra yeni giren vurgulu oyuncu, sonra ev sahibi adları, sonra rakip adları.
- En son otomatik mevki etiketleri (`LCB`, `Stoper`...). Kalabalıkta önce bunlar gizlenir.

Kamera yakınken pulu kadraj dışında kalan oyuncunun adı gösterilmez. Bütün yazılar pulların üstünde çizilir, her zaman okunur.

---

## 4b. Otomatik Odak (v1.2)

O an anlatılan oyuncu parlar, çevresinde nabız gibi atan bir hale çıkar. Diğer oyuncular söner. Senaryoya ek alan gerekmez; odak olaylardan çıkar:

| Olay | Odaktaki oyuncu | Süre |
| --- | --- | --- |
| `run_arrow` (`player` ile) | koşan oyuncu | koşu bitince +1,2 sn; oyuncu koşmuyorsa ok çizilince +2,5 sn |
| `pass_ball` (oyuncu id'leriyle) | pası atan ve alan | top varınca +1,2 sn |
| `link_players` | bağlanan oyuncular | 3,5 sn |
| `callout` (`anchor` oyuncuysa) | balonun oyuncusu | 3 sn |

- Pencere `clear_overlays` ya da `until` ile erken kapanırsa odak da erken biter.
- 0,8 sn'den kısa aralar köprülenir; iki anlatım arasında sahne bir anlığına aydınlanıp sönmez.
- Sönme koyu ve izometrik temada karartmadır, pul opak kalır. Defterde pul solar.
- Sönen oyuncunun adı da söner ama okunur kalır. Defterde hale kırmızı kalem halkasıdır.
- Bütün takım yer değiştirirken (`place_team`, `set_formation`) odak yoktur; kimse sönmez.
- `meta.auto_focus: false` kapatır.

---

## 5. Karaoke Altyazı (`captions`)

**Önerilen yol:** altyazı elle yazılmaz.
- `derle.py ... --transkript <proje>/transkript_kelime.json` altyazıyı `ses_coz.py` çıktısındaki kelime zamanlarından kurar.
- Bloklar en fazla 7 kelimedir (`--max-words`). Yeni blok cümle sonunda, 0,6 sn'den uzun duraksamada ya da 4+ kelimeden sonra virgülde başlar.
- `caption_fixes` uygulanır, senaryodaki oyuncu adları kendiliğinden vurgulanır.

Elle yazmak gerekirse biçim:
```json
"captions": [
  {
    "start": 0.4,
    "end": 3.0,
    "text": "Kalede Ahmet, stoperde Mehmet ile başlıyoruz.",
    "highlights": ["Ahmet,", "Mehmet"]
  }
]
```
- İsteğe bağlı olarak kelime zamanlı `words: [{"w": "Kalede", "s": 0.4, "e": 0.8}, ...]` dizisi de verilebilir; varsa aktif kelime anlık olarak sarı/vurgulu hap içine alınır.
- `words` yoksa vurgu blok süresine orantılı ilerler. Bu, konuşmayla tam örtüşmez; ses varsa `--transkript` kullan.
- Bloklar birbirine binmemeli (doğrulayıcı uyarır).


## v1.5

İsteğe bağlı kök `broadcast` alanı ve `camera_focus.follow` için [yayın rehberi](yayin.md).
