# Futbol taktik masası: konuştukça kurulan taktik tahtası

[Ana sayfa](../README.md) | Videolar: [Bölüm 1](https://youtu.be/AhmkOQq6QHA) · [Bölüm 2](https://youtu.be/nW5_Fff3hQ0)

Futbol analizini sesli anlatıyorsun, tahta kendini kuruyor: adı söylenen oyuncu sahaya iniyor, diziliş değişiyor, koşu okları çiziliyor, boşalan alan taranıyor, maç verileri kartlarla geliyor. Bu klasör o skill'in herkesin kendi bilgisayarına kurabileceği hâli; Claude Code ve Antigravity gibi `SKILL.md` okuyan ajanlarla çalışır. Örnek maçlar kurgu, takımlar ve sayılar gerçek bir maça ait değil. Kod bilmiyorum; hepsini yapay zekâyla (Claude ve Gemini) kurdum.

Konuşma kaydından (ses/video) veya yazılı futbol analiz metninden zaman damgalı, otomatik animasyonlu taktik masası (**Koyu Kokpit**, **Krem Taktik Defteri**, **2.5D İzometrik** ve **Yeşil Ekran**) üreten yapay zekâ ajanı skill'i.

- **Tamamen yerel:** Ses ve kareler dışarıya gönderilmez; konuşma çözümü CPU üzerinde yerel `faster-whisper` modeliyle yapılır.
- **İki çıktı birden:** Tarayıcıda sesle senkron çalışan etkileşimli `onizleme.html` + HyperFrames üzerinden deterministik 16:9 / 9:16 MP4 video.
- **13 olay tipi + 5 veri kartı:** Kadro sayımı, diziliş geçişi (`4-3-3 → 3-5-2`), ok üstünde koşu, alan tarama ve rakibi dışa açma, pas, üçgen, balon, kamera odağı, faz bandı, otomatik odak, forma deseni ve istatistik kartları.
- **Tek komutla maç videosu (v1.6):** Maç dosyasından tahta, veri kartları, kendiliğinden bulunan kırılma anı ve o golün 3D tekrarı tek MP4'te. Yapay zekâ gerekmez.

---

## En kısa yol: tek komutla maç videosu

Python komutu çalıştırabiliyorsan yapay zekâya gerek yok. Kurulumda Adım 0, 1, 2, 3 ve 5 yeterli. Whisper modeli (Adım 4) bu yol için gerekmez.

```bash
# 1. Maçı bul (ücretsiz BSD anahtarı: https://sports.bzzoiro.com/)
python futbol-taktik-masasi/scripts/mac_videosu.py --ara "Fenerbahçe" --lig 11
# 2. Videoyu yap: tahta + veri kartları + kırılma anındaki golün 3D tekrarı
python futbol-taktik-masasi/scripts/mac_videosu.py --mac <ID> -o fb_ts
# 3. Videoyu izlerken maçı kendi sesinle anlat, kaydı ekle
python futbol-taktik-masasi/scripts/mac_videosu.py -o fb_ts --ses kaydim.m4a
```

- **Anahtar:** BSD anahtarını `BZZOIRO_API_KEY` ortam değişkenine ya da `ayarlar.json` içine `"bzzoiro_api_key"` olarak yaz. `ayarlar.json` `.gitignore`'da, depoya gitmez.
- **Anahtarsız:** `examples/mac_verisi_sablon.json` dosyasını kopyala, kendi maçınla doldur ve `--mac` yerine `--dosya mac_verisi.json` ver.
- **Çıktılar:** `fb_ts/mac_videosu.mp4` (sessiz) ve `fb_ts/mac_videosu_sesli.mp4`. Tarayıcı önizlemesi `fb_ts/tahta/onizleme.html`.
- **Seçenekler:**
  - 3D tekrar, kırılma anı adaylarından golü olan ilkini kurar. Adaylar ve kaynaklı nedenleri `<proje>/kirilma_adaylari.json` dosyasına yazılır.
  - `--tekrar <dakika>` başka bir golün 3D tekrarını kurar, `--tekrar yok` tekrarı kapatır.
  - `--tema dark-cockpit` ya da `tactical-notebook` görünümü değiştirir.
  - `--kontrol` render almadan kontrol kareleri çıkarır.
- **Python bilmiyorsan:** bu klasörü bilgisayarında çalışan bir yapay zekâ aracına (Claude Code, Antigravity, Codex gibi) ver ve "bunu kur" de. Sonra "şu maçın videosunu yap" de. `SKILL.md`'nin başındaki "En kısa yol" bölümü aracı bu komutlara yönlendirir.

Ekrana giren her sayı maç dosyasından gelir. Oyuncu yerleri ve paslar temsilidir, ekranda "TEMSİLİ" yazar.

---

## Paket yapısı

```text
futbol-taktik-masasi/          # depodaki bu klasör
├── README.md                  # Bu rehber
├── requirements.txt           # Sürümleri sabitli Python bağımlılıkları
├── ayarlar.ornek.json         # Ayar şablonu (kopyalayıp ayarlar.json yapın)
├── LISANSLAR.md               # Gömülü ve harici bileşenlerin lisansları
└── futbol-taktik-masasi/      # Ajanın skills klasörüne kopyalanacak skill
    ├── SKILL.md
    ├── scripts/
    │   ├── ayarlar.py         # Ortak ayar çözücü ve --kontrol öz-sınaması
    │   ├── ses_coz.py         # Yerel faster-whisper kelime zamanlı transkript
    │   ├── senaryo_dogrula.py # Şema, zamanlama ve görsel hijyen doğrulayıcı
    │   ├── derle.py           # onizleme.html + HyperFrames (hf/) derleyici
    │   ├── render_al.py       # HyperFrames lint, kontrol karesi, MP4 ve ses miksi
    │   ├── mac_videosu.py     # Tek komutla maç videosu (v1.6)
    │   ├── kaynak_bzzoiro.py  # BSD'den maç dosyası (v1.5)
    │   ├── mac_verisi_dogrula.py, mac_senaryo_uret.py, yayin.py  # maç dosyası araçları (v1.5)
    │   ├── kirilma_ani.py     # Kırılma anı adayları (v1.6)
    │   └── tekrar3d.py        # Golün 3D yayın tekrarı (v1.6)
    ├── templates/             # Motor, temalar, 12 diziliş, gsap.min.js, tekrar3d/ (three.js), fonts/
    ├── references/            # DSL şeması, Türkçe taktik sözlüğü, maç dosyası, yayın, kırılma anı, 3D tekrar
    └── examples/              # 3 hazır örnek senaryo + maç dosyası şablonu
```

---

## Gereksinimler

| Araç | Ne için gerekir? | Not |
| --- | --- | --- |
| **Python 3.11 veya üstü** (3.12 ile denendi) | Tüm betikler | Sanal ortam (`venv`) önerilir |
| **FFmpeg + FFprobe** | Ses kesme (`ses_coz.py`), süre ölçümü, −14 LUFS ses miksi | Sistem PATH'inde veya `ayarlar.json`'da |
| **Node.js 22+ (LTS)** | HyperFrames `0.9.25` CLI (`npx`) | Yalnız `render_al.py` (lint, kontrol karesi, MP4) için |
| **Yerel Whisper modeli** | Konuşmadan kelime zamanı çıkarma (`ses_coz.py`) | Tek komutlu yol ve yazılı/sessiz senaryo için gerekmez |

> Yalnızca senaryo doğrulama ve tarayıcı önizlemesi (`onizleme.html`) denemek için **sadece Python** yeterlidir.

---

## Adım 0: Dosyaları indir

- **Git ile:**
  ```bash
  git clone --depth 1 https://github.com/JeoKeci/bicalistir.git
  cd bicalistir/futbol-taktik-masasi
  ```
- **Git yoksa:** [depo sayfasında](https://github.com/JeoKeci/bicalistir) **Code > Download ZIP**. Arşivi açıp `bicalistir-main/futbol-taktik-masasi` klasörüne girin.

Aşağıdaki komutların hepsi bu klasörün içinde çalıştırılır.

---

## Adım 1: Python ve sanal ortam

### Windows (PowerShell)
Python 3.12 kurulu değilse [python.org](https://www.python.org/downloads/) üzerinden veya `winget` ile kurun (`Add python.exe to PATH` işaretli olsun):

```powershell
winget install Python.Python.3.12
```

Paket klasöründe (Adım 0) sanal ortam oluşturun ve sabitli paketleri kurun:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
```

> PowerShell betik çalıştırma izni uyarısı verirse aynı pencerede `Set-ExecutionPolicy -Scope Process Bypass` çalıştırıp tekrar `Activate.ps1` yapabilirsiniz.

### macOS ve Linux
`python3 --version` en az 3.11 göstermeli (Ubuntu 22.04 3.10 ile gelir; önce 3.11 ya da üstünü kurun).

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
pip install -r requirements.txt
```

---

## Adım 2: FFmpeg ve FFprobe kurulumu

### Windows
`winget` ile kurup yeni bir terminal açın:

```powershell
winget install Gyan.FFmpeg
```

Manuel arşiv indirirseniz resmi [gyan.dev/ffmpeg/builds](https://www.gyan.dev/ffmpeg/builds/) sayfasındaki SHA-256 değerini doğrulayın, arşivi açın (`ffmpeg.exe` ve `ffprobe.exe` bulunan `bin/` klasörünü) ya sistem PATH'ine ekleyin ya da `ayarlar.json` içine yazın.

Doğrulama:
```powershell
ffmpeg -version
ffprobe -version
```

### macOS
```bash
brew install ffmpeg
```

### Linux (Ubuntu / Debian)
```bash
sudo apt update && sudo apt install -y ffmpeg
```

---

## Adım 3: Node.js ve HyperFrames `0.9.25`

HyperFrames, `derle.py`'nin ürettiği HTML sahnesini deterministik olarak kontrol karelerine ve MP4 videoya çevirir.

### Node.js kurulumu
- **Windows:** `winget install OpenJS.NodeJS.LTS` (veya [nodejs.org](https://nodejs.org/))
- **macOS:** `brew install node`
- **Linux:** Dağıtım paket yöneticisi veya `nvm` ile Node 22+ LTS (HyperFrames 0.9.25 Node 22 ister).

Doğrulama:
```bash
node -v
npx -v
```

### HyperFrames komutu
Skill varsayılan olarak şu komutu kullanır:
```text
npx --yes hyperframes@0.9.25
```
- **İlk çalıştırma notu:** HyperFrames ilk `snapshot` veya `render` sırasında kendi önbelleğine (`~/.cache/hyperframes/chrome`) Chromium headless shell indirir. Sonraki çalıştırmalar yerel önbellekten yürür.
- **Telemetri:** `render_al.py`, varsayılan olarak HyperFrames'in telemetri ve otomatik güncelleme ortam değişkenlerini kapatır (`HYPERFRAMES_NO_TELEMETRY=1`, `DO_NOT_TRACK=1`, `HYPERFRAMES_NO_UPDATE_CHECK=1`, `HYPERFRAMES_SKIP_SKILLS=1`).
- **Sabit yerel kurulum (isteğe bağlı):** `npx` yerine paketi bir kez kurmak isterseniz:
  ```bash
  npm install -g hyperframes@0.9.25
  ```
  Sonra `ayarlar.json` içinde `"hyperframes_komut": ["hyperframes"]` yazın.

---

## Adım 4: Yerel Whisper modelinin indirilmesi (isteğe bağlı)

Yalnız konuşma kaydından tahta kuracaksan gerekir. Tek komutlu yol için bu adımı atla.

`ses_coz.py`, internetten gizlice model indirmez (`local_files_only=True`). Modeli kurulumda bir kez kendi klasörünüze indirirsiniz.

İki model desteklenir:
1. **`faster-whisper-large-v3-turbo` *(önerilen)*** — ~1,62 GB. Türkçe futbolcu ve takım adlarında çok daha isabetlidir.
   - Depo: `dropbox-dash/faster-whisper-large-v3-turbo`
2. **`faster-whisper-small` *(hafif seçenek)*** — ~484 MB. Düşük RAM/diskli bilgisayarlar için.
   - Depo: `Systran/faster-whisper-small`

Sanal ortam aktifken tek komutla `modeller/` klasörüne indirin:

### Önerilen model (`large-v3-turbo`)
```bash
python -c "from huggingface_hub import snapshot_download; snapshot_download('dropbox-dash/faster-whisper-large-v3-turbo', local_dir='modeller/faster-whisper-large-v3-turbo')"
```

### Hafif model (`small`)
```bash
python -c "from huggingface_hub import snapshot_download; snapshot_download('Systran/faster-whisper-small', local_dir='modeller/faster-whisper-small')"
```

İndirme bitince klasörde `model.bin` bulunmalıdır. SHA-256 değerini depodaki değerle karşılaştırın (17 Aralık 2026'da Hugging Face'teki değerler):

| Model | `model.bin` boyutu | SHA-256 |
| --- | --- | --- |
| `faster-whisper-large-v3-turbo` | 1.617.884.929 bayt | `e76620f83d5f5b69efd3d87e3dc180c1bd21df9fbebacfd4335e5e1efcc018da` |
| `faster-whisper-small` | 483.546.902 bayt | `3e305921506d8872816023e4c273e75d2419fb89b24da97b4fe7bce14170d671` |

- **Windows:** `Get-FileHash modeller\faster-whisper-large-v3-turbo\model.bin -Algorithm SHA256`
- **macOS / Linux:** `shasum -a 256 modeller/faster-whisper-large-v3-turbo/model.bin`

---

## Adım 5: Ayarlar (`ayarlar.json` veya ortam değişkenleri)

`ayarlar.ornek.json` dosyasını `ayarlar.json` adıyla kopyalayın:

- **Windows (PowerShell):** `Copy-Item ayarlar.ornek.json ayarlar.json`
- **macOS / Linux:** `cp ayarlar.ornek.json ayarlar.json`

`ffmpeg`, `ffprobe` ve `npx` sistem `PATH`'inizdeyse ve modeli `./modeller/` altına indirdiyseniz çoğu alanı boş (`""`) bırakabilirsiniz. Özel konumlar için yolları `ayarlar.json` içine yazın:

```json
{
  "ffmpeg": "C:/araclar/ffmpeg/bin/ffmpeg.exe",
  "ffprobe": "C:/araclar/ffmpeg/bin/ffprobe.exe",
  "modeller_klasoru": "./modeller",
  "whisper_model": "",
  "hyperframes_komut": ["npx", "--yes", "hyperframes@0.9.25"],
  "hyperframes_workers": 4,
  "hyperframes_telemetri_kapali": true
}
```

### Ayar okuma önceliği
1. Komut satırı `--ayar <dosya>`
2. Ortam değişkenleri:
   - `TAKTIK_AYARLAR` — `ayarlar.json` dosyasının tam yolu
   - `TAKTIK_FFMPEG` / `TAKTIK_FFPROBE`
   - `TAKTIK_WHISPER_MODEL` (tek model klasörü) veya `TAKTIK_MODELLER_KLASORU` (üst klasör)
   - `TAKTIK_HF_KOMUT` (ör. `npx --yes hyperframes@0.9.25` veya `hyperframes`)
   - `TAKTIK_HF_WORKERS` (düşük RAM'li bilgisayarlarda `2` yapabilirsiniz)
3. `ayarlar.json` otomatik arama sırası:
   - Çalışma klasörü (`./ayarlar.json`)
   - Skill klasörü (`futbol-taktik-masasi/ayarlar.json`)
   - Paket kökü (`../ayarlar.json`)
   - Kullanıcı ev klasörü (`~/.futbol-taktik-masasi/ayarlar.json`)
4. Sistem `PATH` ve varsayılan `npx --yes hyperframes@0.9.25`.

### Kurulum doğrulama (tek komut)
```bash
python futbol-taktik-masasi/scripts/ayarlar.py --kontrol
```
Tüm satırlar `TAMAM` veya geçerli yol gösteriyorsa kurulum hazırdır. Eksik bir araç varsa betik anlaşılır Türkçe yönergeyle neyin eksik olduğunu söyler.

---

## Adım 6: Skill'i yapay zekâ ajanına ekleme

`futbol-taktik-masasi/` klasörünü kullandığınız ajanın skills dizinine kopyalayın.

### Claude Code
- **Proje içi kurulum:** `<projeniz>/.claude/skills/futbol-taktik-masasi/`
- **Tüm projelerde (kullanıcı düzeyi):** `~/.claude/skills/futbol-taktik-masasi/`

### Antigravity ve diğer `SKILL.md` uyumlu ajanlar
- **Proje içi kurulum:** `<projeniz>/.agents/skills/futbol-taktik-masasi/`
- **Kullanıcı düzeyi:** `~/.agents/skills/futbol-taktik-masasi/`

> **İpucu:** Skill'i ayrı bir klasöre kopyaladıysanız `ayarlar.json` dosyasını `~/.futbol-taktik-masasi/ayarlar.json` konumuna (ya da doğrudan `futbol-taktik-masasi/ayarlar.json` içine) koyarsanız hangi proje klasöründe çalışırsanız çalışın tüm araçları otomatik bulur. Bu durumda `modeller_klasoru` alanına modellerin tam yolunu yazın; göreli yol, ayar dosyasının bulunduğu klasöre göre çözülür.

---

## Adım 7: İlk duman testi

Paketin içindeki tam özellikli örnek senaryoyla (`demo_tam_ozellik.json`) sıfır ses dosyasıyla kurulumu sınayın:

### 1. Senaryoyu doğrula
```bash
python futbol-taktik-masasi/scripts/senaryo_dogrula.py futbol-taktik-masasi/examples/demo_tam_ozellik.json
```
Beklenen çıktı: `Hata : 0 | Uyari: 0`.

### 2. Sessiz önizleme ve HyperFrames projesi derle
```bash
python futbol-taktik-masasi/scripts/derle.py futbol-taktik-masasi/examples/demo_tam_ozellik.json -o deneme_cikti
```
`deneme_cikti/onizleme.html` dosyasını tarayıcıda açın: oynat/duraklat, zaman çubuğu, tema geçişi (Koyu Kokpit / Krem Defter / 2.5D İzometrik / Yeşil Ekran) ve sahaya tıklayınca `[u, v]` koordinatı kopyalama çalışacaktır.

### 3. HyperFrames lint kontrolü (render almadan)
```bash
python futbol-taktik-masasi/scripts/render_al.py deneme_cikti --check-only
```
Beklenen çıktı: `LINT: errors=0, warnings=0`.

### 4. Kontrol kareleri ve isteğe bağlı MP4 render
```bash
# Olayların oturduğu anlardan otomatik kontrol kareleri + kontakt sayfa
python futbol-taktik-masasi/scripts/render_al.py deneme_cikti --snapshots auto

# Hızlı taslak MP4 (kontrol amaçlı; yayın için --draft olmadan çalıştırın)
python futbol-taktik-masasi/scripts/render_al.py deneme_cikti --render --draft -o deneme_cikti/out/taslak.mp4

# Yayın kalitesinde MP4 (30 fps, delivery)
python futbol-taktik-masasi/scripts/render_al.py deneme_cikti --render -o deneme_cikti/out/demo.mp4
```

### 5. Tek komut, anahtarsız (şablon maç dosyasıyla)
```bash
python futbol-taktik-masasi/scripts/mac_videosu.py --dosya futbol-taktik-masasi/examples/mac_verisi_sablon.json -o deneme_cikti/tek_komut --kontrol
```
Kontrol kareleri `deneme_cikti/tek_komut/tahta/work/kontrol_ozet.jpg` ve `deneme_cikti/tek_komut/tekrar3d/work/kontrol_ozet.jpg` içine yazılır. Videoyu almak için aynı komutu `--kontrol` olmadan çalıştırın. Şablondaki maç kurgudur.

---

## İki anlatım yolu

Bu skill iki farklı ses kaynağıyla aynı akışta çalışır:

### Yol A — Kendi ses kaydın (mikrofon / video kesiti)
1. Kendi analizini kaydet (`.wav`, `.mp3`, `.m4a` veya `.mp4`).
2. Kelime zaman damgalarını yerel `faster-whisper` ile çıkar:
   ```bash
   python futbol-taktik-masasi/scripts/ses_coz.py kayit.wav -o proje/transkript_kelime.json --isimler "Oyuncu1, Oyuncu2, TakımAdı"
   ```
   Uzun bir kayıttan kesit almak için `--start 47 --end 78 --save-clip proje/kesit.wav` ekle.
3. `proje/transkript_kelime.txt` içindeki kelime saniyelerine göre `proje/taktik_senaryo.json` dosyasını yaz (veya ajandan yazmasını iste).
4. Derle ve sesli render al:
   ```bash
   python futbol-taktik-masasi/scripts/derle.py proje/taktik_senaryo.json -o proje/derleme --audio kayit.wav --transkript proje/transkript_kelime.json
   python futbol-taktik-masasi/scripts/render_al.py proje/derleme --snapshots auto
   python futbol-taktik-masasi/scripts/render_al.py proje/derleme --render --audio kayit.wav -o proje/out/analiz.mp4
   ```

### Yol B — Herhangi bir dış seslendirme aracından gelen WAV / MP3
1. İstediğin yerel veya bulut seslendirme (TTS) aracında analiz metnini seslendirip `.wav` veya `.mp3` olarak kaydet.
2. Bu ses dosyasını Yol A'daki gibi `ses_coz.py`'den geçirerek kelime saniyelerini çıkar:
   ```bash
   python futbol-taktik-masasi/scripts/ses_coz.py dis_ses.wav -o proje/transkript_kelime.json --isimler "Oyuncu1, Oyuncu2"
   ```
3. `derle.py --transkript proje/transkript_kelime.json --audio dis_ses.wav` ile derle, `--snapshots auto` ile kareleri kontrol et ve `render_al.py --render --audio dis_ses.wav` ile −14 LUFS normalize edilmiş final MP4'ü al.

> **Not:** Klon ses / Gemini TTS hattı bu skill'in parçası değildir. Pakette herhangi bir API anahtarı, token veya ses kimliği bulunmaz.

---

## Sık karşılaşılan sorunlar

- **`ffmpeg bulunamadi`:** FFmpeg'i kurduktan sonra terminali kapatıp yeniden açın veya `ayarlar.json` içindeki `"ffmpeg"` alanına tam yolu yazın.
- **`faster-whisper modeli bulunamadi`:** Model klasöründe `model.bin` olduğundan emin olun; `ayarlar.json` içinde `"modeller_klasoru"` veya `"whisper_model"` yolunu kontrol edin.
- **Render sırasında RAM daralıyor:** `ayarlar.json` içinde `"hyperframes_workers": 2` (veya `TAKTIK_HF_WORKERS=2`) yapın.
- **Önizleme HTML'i açılınca ses çalmıyor:** Bazı tarayıcılar `file://` adresinde otomatik oynatmayı engeller; sayfadaki **▶ Oynat** düğmesine tıklayın veya klasörde `python -m http.server` açıp `http://localhost:8000/onizleme.html` üzerinden bakın.

---

## Lisanslar

Paketteki tüm dosyaların, `templates/gsap.min.js` (GSAP 3.15.0) bileşeninin ve harici bağımlılıkların lisans ayrıntıları için [LISANSLAR.md](LISANSLAR.md) dosyasına bakın.

## v1.5 · Gerçek maçtan önizleme

futbol-taktik-masasi/examples/mac_verisi_sablon.json kurgusal örnektir. Kendi maçın için kopyadaki bütün örnek değerleri değiştir. Hazır veri dosyasıyla API anahtarı gerekmez. Canlı veri için Bzzoiro hesabındaki anahtarı yalnız kendi bilgisayarında BZZOIRO_API_KEY ortam değişkenine koy. Sohbete veya projeye yazma. Sağlayıcının kullanım koşullarını kontrol et.

```text
python futbol-taktik-masasi/scripts/kaynak_bzzoiro.py --ara Fenerbahçe --lig 11
python futbol-taktik-masasi/scripts/kaynak_bzzoiro.py --event-id MAÇ_ID -o mac_verisi.json
python futbol-taktik-masasi/scripts/mac_verisi_dogrula.py mac_verisi.json --json
python futbol-taktik-masasi/scripts/mac_senaryo_uret.py mac_verisi.json -o taktik_senaryo.json
python futbol-taktik-masasi/scripts/derle.py taktik_senaryo.json -o derleme
```

Eksik alanları doğrula veya atla. Çıktı `derleme/onizleme.html`. Maç saati, durdurma, yavaş tekrar, kamera takibi, şematik çizimler ve grafikler [yayın rehberinde](futbol-taktik-masasi/references/yayin.md).

### Türkçe yazı ve oyuncu adları

Derleyici, `futbol-taktik-masasi/templates/fonts/` altında `Inter.ttf` ve `JetBrainsMono.ttf` tam ailelerini bulursa bu iki fontu çıktıdaki `hf/assets/` klasörüne kopyalar. Türkçe ve Orta Avrupa harflerini kapsayan değişken fontları kullan. Dosyalar yoksa önceki sistem yazı tipi seçimi sürer. v1.6'dan beri iki font pakette gelir (SIL Open Font License 1.1, lisans metinleri `templates/fonts/` içinde).

## v1.6 · Tek komut, kırılma anı ve 3D tekrar

- **`mac_videosu.py`:** yukarıdaki "En kısa yol". Maç dosyasını, tahtayı, veri kartlarını, kırılma anı bulucusunu, o golün 3D tekrarını ve sesi sırayla çalıştırır. Yapay zekâ kullanmaz.
- **`kirilma_ani.py`:** maç dosyasından kırılma anı için 2-3 aday çıkarır, her nedeni dosyadaki alanıyla yazar. Ayrıntı [references/kirilma_ani.md](futbol-taktik-masasi/references/kirilma_ani.md).
- **`tekrar3d.py`:** bir golü 11 saniyelik 3D yayın tekrarına çevirir. Ayrıntı [references/tekrar3d.md](futbol-taktik-masasi/references/tekrar3d.md).
  - Figürler koddan yapılmış mankenlerdir. Maç yayını görüntüsü, kulüp logosu ve oyuncu fotoğrafı yoktur.
  - three.js 0.187.0 `templates/tekrar3d/` içinde gelir (MIT, `three_LICENSE.txt`).
