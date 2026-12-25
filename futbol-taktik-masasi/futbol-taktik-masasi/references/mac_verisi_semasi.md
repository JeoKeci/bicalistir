# Maç Verisi Şeması (`mac_verisi.json`)

`mac_verisi.json`, maç verisinin **kaynağını** (Bzzoiro API, API-Football, Sportmonks, açık veri seti ya da kullanıcının elle girdiği veriler) taktik masası motorundan (`taktik_senaryo.json`) ayıran standart ara dosyadır.

- Kaynak değişse bile dosya biçimi değişmez.
- Kayıtsız veya API'den boş dönen alanlar **`null`** bırakılır (asla uydurma `0` yazılmaz) ve `eksik_alanlar` dizisine eklenir.
- Boş kalan veriler için skill kullanıcıya sorar; kullanıcı değeri (ve kaynağını) elle girer ya da "geç" derse ilgili kart/alan senaryodan temizce çıkarılır.

---

## 1. Kanonik Saha Koordinatları (`[u, v]`)

`taktik_senaryo.json` ile birebir aynıdır (`references/dsl_semasi.md` §1):
- `u` (`0 → 100`): kendi kale çizgisinden (`0`) hedef kale çizgisine (`100`).
- `v` (`0 → 100`): sol taç çizgisinden (`0`) sağ taç çizgisine (`100`).
- **Şut haritası (`shots[]`):** Her şut, **şutu atan takım soldan sağa (`u=100` kalesine) hücum ediyormuş gibi** normalize edilir (`u` tipik olarak `50–100` aralığındadır).
  - *Bzzoiro dönüşümü:* Bzzoiro `x`'i hedef kale çizgisine uzaklık verir (`x=5` kale önüdür). Adaptör bunu `u = round(100 - x, 1)` olarak çevirir.
  - *Kale ağzı:* Bzzoiro topun kaleye girdiği yeri ayrı bir ölçekle verir (direkler 45,2 ve 54,8, üst direk 38) ve yatay ekseni terstir: 50'nin üstü şutu çekenin soludur. Adaptör ikisini de saha sistemine çevirir (`goal_y`, `goal_z`, bkz. §3.4). Başka kaynaktan veri girerken aynı çevrimi sen yaparsın. v2.0 ve öncesinin çektiği dosyalarda (`version` 1.0) iki alan kaynağın ham ölçeğindedir; araçlar bu dosyaları okurken kendiliğinden çevirir.

---

## 2. Kök JSON Yapısı

```json
{
  "version": "1.1",
  "match": {
    "id": "ornek_001",
    "competition": "Trendyol Süper Lig",
    "season": "2026/27",
    "round": "15. Hafta",
    "date": "2026-12-13",
    "kickoff_utc": "2026-12-13T16:00:00Z",
    "second_half_utc": "2026-12-13T17:03:10Z",
    "weather": { "description": "cloudy", "temperature_c": 12 },
    "venue": "Stadyum Adı",
    "referee": null,
    "score": { "home": 2, "away": 1, "ht_home": 1, "ht_away": 0 }
  },
  "source": {
    "provider": "Bzzoiro Sports Data (BSD)",
    "fetched_at": "2026-12-17",
    "url": "https://sports.bzzoiro.com/matches/...",
    "citation": "Bzzoiro Sports Data (BSD), 13.12.2026",
    "license_note": "Türetilmiş analiz çıktısı; resmî lig/federasyon verisi değildir."
  },
  "teams": {
    "home": {
      "name": "Ev Sahibi",
      "short": "EV",
      "formation": "4-2-3-1",
      "color": "#FACC15",
      "color2": "#1E3A8A",
      "pattern": "stripes",
      "stroke": "#0B1114",
      "text_color": "#0B1114",
      "coach": null
    },
    "away": {
      "name": "Deplasman",
      "short": "DEP",
      "formation": "4-3-3",
      "color": "#F8FAFC",
      "color2": "#DC2626",
      "pattern": "halves",
      "stroke": "#0B1114",
      "text_color": "#0B1114",
      "coach": null
    }
  },
  "lineups": {
    "home": [
      {
        "id": "ev_1",
        "name": "Ahmet",
        "number": 1,
        "slot": "GK",
        "position": "Kaleci",
        "starter": true,
        "captain": false,
        "avg_pos": null,
        "stats": {
          "minutes": 90,
          "goals": 0,
          "assists": 0,
          "shots": null,
          "shots_on_target": null,
          "xg": null,
          "passes": null,
          "accurate_passes": null,
          "pass_accuracy": null,
          "key_passes": null,
          "rating": null
        }
      }
    ],
    "away": []
  },
  "team_stats": {
    "possession": { "home": 58, "away": 42, "label": "Topla oynama", "prefix": "%" },
    "shots": { "home": 14, "away": 6, "label": "Şut" },
    "shots_on_target": { "home": 6, "away": 2, "label": "İsabetli şut" },
    "xg": { "home": 1.84, "away": 0.62, "label": "xG", "decimals": 2 },
    "big_chances": { "home": 3, "away": 1, "label": "Büyük şans" },
    "corners": { "home": 6, "away": 3, "label": "Korner" },
    "pass_accuracy": { "home": null, "away": null, "label": "Pas isabeti", "prefix": "%" },
    "fouls": { "home": null, "away": null, "label": "Faul" }
  },
  "shots": [
    {
      "minute": 46,
      "added": null,
      "team": "home",
      "player": "Demir",
      "pos": [93.0, 46.0],
      "xg": 0.52,
      "xgot": 0.88,
      "result": "goal",
      "situation": "Assisted",
      "body_part": "Right foot"
    }
  ],
  "events": [
    {
      "minute": 46,
      "added": null,
      "type": "goal",
      "team": "home",
      "player": "Demir",
      "assist": "Arda",
      "detail": null
    }
  ],
  "highlights": {
    "featured_player": null,
    "waffle_stat": null,
    "big_number_stat": null
  },
  "eksik_alanlar": []
}
```

---

## 3. Alan Kuralları

### 3.0 `match`: saat ve hava (isteğe bağlı)
3D gol tekrarı ışığını bu üç alandan alır (`hava.py`). Güneş, ev sahibinin şehrine göre hesaplanır; şehir takım adından ya da ligden bulunur. Saat ya da şehir bilinmiyorsa gece maçı kurulur.
- `kickoff_utc`: başlama saati, UTC (`2026-12-13T16:00:00Z`). Golün dakikası buna eklenir, güneşin yüksekliği hesaplanır.
- `second_half_utc`: ikinci yarının başlama saati. Yoksa başlamadan 62 dakika sonrası alınır.
- `weather`: `description` İngilizce tek söz (`clear`, `partly cloudy`, `cloudy`, `rain` …), `temperature_c` derece. Bilinmiyorsa `null`.
- `--isik` ve `--hava` seçenekleri bu alanların yerine geçer.

### 3.1 `source` ve Alan Bazlı `kaynak`
- `source.citation` zorunludur; ekrandaki her veri kartının altındaki `Kaynak: ...` satırını besler.
- Kullanıcı eksik bir alanı başka bir kaynaktan elle doldurduysa, o nesnenin içine ayrı `"kaynak": "..."` yazılabilir (ör. `"team_stats.possession.kaynak": "TFF / Yayıncı özeti, 13.12.2026"`). Kart üreticisi önce alanın kendi `kaynak` değerini, yoksa `source.citation` değerini yazar.
- Örnek/kurgu veride `source.citation` bunu açıkça söyler: `"Örnek veri · gerçek maç değil"`.

### 3.2 `teams` ve Forma Deseni
- Kulüp logosu ve oyuncu fotoğrafı kullanılmaz; `color`, `color2` ve `pattern` (`solid`, `stripes`, `hoops`, `halves`, `sash`) yeterlidir.
- `formation` `templates/formations.json` içindeki 14 hazır dizilişten biri olmalıdır (`4-3-3`, `4-2-3-1`, `3-5-2`, `3-4-3`, `3-2-5`, `4-4-2`, `4-1-4-1`, `5-4-1`, `5-3-2`, `4-2-4`, `4-3-2-1`, `3-4-2-1`, `3-4-1-2`, `4-4-1-1`).
- *Bzzoiro dönüşümü:* Renkler o maçta giyilen formadan gelir (`/metadata/` → `jerseys.<taraf>.player`: `base`, `stripes`). Zemin rengi koyu temada görünmeyecek kadar koyuysa (bordo, lacivert) ve şerit rengi belirgin açıksa ikisi yer değiştirir, çünkü `color` çubuklarda ve yazılarda kullanılır. Forma bilgisi yoksa takım adına göre hazır palet kullanılır.

### 3.3 `lineups` ve `avg_pos`
- Her takımda `starter: true` olan tam 11 oyuncu olması beklenir (yoksa doğrulayıcı `eksik_alanlar` bildirir).
- *Bzzoiro dönüşümü:* Adlar kısa addır ("M. Greenwood"), çünkü olaylar da kısa adla gelir. Yedeklerden yalnız oynayanlar (`minutes_played > 0`) kadroya girer.
- `avg_pos`: `[u, v]` kanonik saha koordinatı ya da `null`.
  - Bzzoiro `average_positions` değerinin `y` ekseni şut haritasının tersidir; adaptör `v = 100 - y` yazar (sol bek küçük `v`).
  - Bzzoiro'da `average_positions` boş gelirse adaptör önce `/heatmaps/` dokunma noktalarının ortalamasını hesaplamayı dener; ikisi de boşsa `null` bırakıp `eksik_alanlar`'a ekler.
  - `avg_pos` `null` ise tahta üreticisi oyuncuyu `slot` / `formation` standart yerine koyar.
- `slot`: Kaynak açık slot vermezse adaptör ilk 11'i dizilişin slotlarına, ortalama konumlara toplamda en yakın olacak biçimde dağıtır. Rol grubu tutmayan slot ceza alır: orta saha kanada kolay geçer, forvet ve defans yerinden zor kayar. Ortalama konum yoksa rol grubu ve kaynak sırası kullanılır.
- `stats`: Kaynaktan gelmeyen sayaçlar `null` bırakılır (Bzzoiro'da kayıtsız sayaç `0` gelebildiği için adaptör `/availability/` ve `minutes_played` kontrolüyle şüpheli sıfırları `null` yapar).

### 3.4 `shots`
- `result`: `"goal"` | `"saved"` | `"blocked"` | `"off"` (DSL `shot_map` ile birebir aynı).
- `xg`: `0.0`–`1.0` arası sayı (yoksa `null`).
- `pos`: `[u, v]`, `u` değeri `50–100` (şutu atan takım sağa hücum eder).
- `goal_y`: topun kale çizgisini geçtiği yer, `pos` ile aynı `v` ekseninde. Kale ağzı `44.6–55.4`; 50'nin altı şutu çekenin solu, kalecinin sağıdır.
- `goal_z`: yükseklik, üst direğin yüzdesi: `0` yer, `100` üst direk (2,44 m).
- `own_goal`: yalnız kendi kalesine golde `true` (bkz. §3.7).
- `situation`: atağın türü. 3D tekrar dizilişi buna göre kurar: `penalty`, `corner`, `free-kick`, `set-piece`, `throw-in-set-piece`; öbür değerler akan oyundur.

### 3.5 `highlights` (İsteğe Bağlı Otomatik Kart Seçimi)
Boş (`null`) bırakılırsa `mac_senaryo_uret.py` mevcut veriden en anlamlı kartı kendisi seçer:
- `featured_player`: `player_card` için öne çıkarılacak oyuncu `{ "team": "home", "id": "..." }` veya tam veri nesnesi.
- `waffle_stat`: `waffle` (10×10 kutu grafiği) için `{ "team": "home", "value": 58, "label": "Topla oynama oranı", "prefix": "%", "kaynak": "..." }`.
- `big_number_stat`: `big_number` için `{ "team": "home", "value": 2.56, "label": "Toplam gol beklentisi (xG)", "sub": "14 şutta 3 gol", "decimals": 2, "kaynak": "..." }`.

### 3.6 `eksik_alanlar` (Boş Veri Kullanıcıya Sorma Protokolü)
Adaptör veya doğrulayıcı boş/eksik kalan her alanı şu biçimde listeler:

```json
{
  "alan": "team_stats.xg",
  "onem": "istege_bagli",
  "aciklama": "Bu maçta xG verisi kaynaktan gelmedi.",
  "soru": "Ev sahibi ve deplasman xG değerlerini elle girmek ister misiniz? (Örn: 1.84 - 0.62 ve kaynak; geçmek için boş bırakın)",
  "varsayilan_davranis": "xG satırı ve büyük sayı xG kartı senaryodan çıkarılır."
}
```

- `onem`: `"zorunlu"` (takım adları, skor, kaynak satırı gibi; olmadan video kurulamaz) veya `"istege_bagli"` (xG, şut haritası, ortalama pozisyon, pas isabeti gibi; kullanıcı isterse elle girer, isterse geçer).
- **Ajan kuralı (`SKILL.md`):** `eksik_alanlar` boş değilse ajan kullanıcıya tek kısa listede sorar, asla sayı uydurmaz.
- **Terminal kuralı:** `python scripts/mac_verisi_dogrula.py <dosya> --tamamla` eksik alanları terminalde sırayla sorup JSON'a yazar.

### 3.7 `events`: goller ve pas zinciri
- **Golün takımı** skoru alan taraftır.
- **Kendi kalesine gol:** `detail: "own goal"` (BSD `owngoal` yazar, ikisi de okunur). `team` golün yazıldığı takım, `player` topu kendi kalesine gönderen oyuncudur. Şut kaydı varsa `own_goal: true` taşır. Bu goller takımın şut ve xG toplamına girmez, şut haritasında çizilmez; kaynak da böyle sayar.
- **Aynı dakikadaki olaylar** oluş sırasıyla yazılır: önce gol, sonra golcünün sevinç kartı. 3D tekrar, golle aynı dakikadaki değişikliğin ya da kırmızı kartın golden önce mi olduğunu bu sıradan anlar. Bzzoiro listesi sondan başa gelir; adaptör onu çevirir.
- **Dakika farkı:** kaynağın olay listesi ile şut haritası aynı golü bir dakika farkla yazabiliyor (79 ve 80). Betikler bir dakikalık farkı aynı gol sayar ve ekrana olay listesindeki dakikayı yazar.
- **Pas zinciri (`sequence`, isteğe bağlı):** golden önceki top temasları, sırayla. 3D tekrar atağı buradan başlatır.

  ```json
  "sequence": [
    { "event": "pass", "player": "Mert", "from": [61.0, 40.0], "to": [78.5, 18.0] },
    { "event": "cross", "player": "Kerem", "from": [90.0, 12.0], "to": [93.0, 46.0], "assist": true },
    { "event": "goal", "player": "Demir", "from": [93.0, 46.0], "keeper": [98.6, 49.0] }
  ]
  ```
  - Konumlar golü yazdıran takımın yönündedir (`u = 100` hedef kale), şut haritasıyla aynı.
  - `event`: `pass`, `cross`, `throw-in`, `ball-movement`, `ball-touch`, `save`, `miss`, `post`, `tackle`, `interception`, `clearance`, `goal`. Son halka golün kendisidir.
  - `to`: topun vardığı yer. `keeper`: şut anında savunan kalecinin yeri, yalnız `goal` halkasında.
  - `player`, `lineups` içindeki adla aynı yazılır.
  - *Bzzoiro dönüşümü:* `incidents[].sequence` alanından gelir. Kaynak her golü ev sahibi soldan sağa hücum eder gibi yazar; adaptör golü yazdıran takımın yönüne çevirir.
  - Bilinmeyen halka ya da konum yazılmaz. Alan hiç yoksa topun geldiği yer temsilidir.


## v1.5

Güncel eksik veri kuralları, değişiklikler, şut hedefi, momentum ve birikimli xG için [yayın rehberi](yayin.md) geçerlidir. Eksik konum, diziliş, kimlik veya hedef kaynaktan gelmiş gibi doldurulmaz.
