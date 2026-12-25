# Futbol taktik masası: maç karesinden 3D, konuşarak yönetilen saha

[Ana sayfa](../README.md) | Videolar: [Maç fotoğrafının içine girdim (3D)](https://youtu.be/VUeJvOG-dwA) · [Bölüm 1](https://youtu.be/AhmkOQq6QHA) · [Bölüm 2](https://youtu.be/nW5_Fff3hQ0) · [Bölüm 3](https://youtu.be/ZxsoQC_RTA4)

Bir maç karesi veriyorsun, içine giriyorsun: kamera fotoğraftan kopup sahaya iniyor, donmuş anın etrafında dönüyor, kalecinin gözünden bakıyor. "Topun arkasından göster" diyorsun, kamera oraya uçuyor; "ofsayt çizgisini çek" diyorsun, son savunmacının tam hizasına iniyor. Aynı paket konuştukça kurulan taktik tahtasını ve tek komutla maç videosunu da yapıyor. Bu klasör o skill'in herkesin kendi bilgisayarına kurabileceği hâli; Claude Code ve Antigravity gibi `SKILL.md` okuyan ajanlarla çalışır. Örnek maçlar kurgu, takımlar ve sayılar gerçek bir maça ait değil. Kod bilmiyorum; hepsini yapay zekayla (Claude ve Gemini) kurdum.

## Kur, fotoğrafı ver, konuş

1. **Kur.** Bilgisayarında çalışan bir yapay zeka aracına (Claude Code ya da Antigravity) bu sayfanın bağlantısını ver, "bunu kur" yaz.
2. **Fotoğrafı ver.** Saha çizgileri görünen bir maç fotoğrafı bırak, "bunu üç boyuta çevir" yaz. On, on beş dakika sürer.
3. **Konuş.** "Odayı aç" yaz, açılan sayfada "Mikrofonla başla"ya bas ve söyle: "kalecinin etrafında dön", "tribünler coşsun", "ofsayt çizgisini çek". Mikrofonun yoksa Enter'a basıp yazabilirsin.

- **Program ücretsiz.** [Claude Code ücretli plan ister](https://code.claude.com/docs/en/setup). Fotoğraf adımını Claude ile de Antigravity'nin ücretsiz modeliyle de denedik (Aralık 2026).
- **Ekran kartı gerekir.** GTX 1660 Ti (6 GB) yetti.
- **Yayımlayacaksan** kendi çektiğin ya da lisansı izin veren bir fotoğraf kullan.

> **Yapay zeka aracına not: kullanıcı "bunu kur" derse**
> 1. Adım 0–6'nın hepsini sırayla yap. Klasörü kalıcı bir yere indir; sonra taşınırsa yollar bozulur.
> 2. Sanal ortamı etkinleştirmeye güvenme: her komutta `.venv\Scripts\python.exe` (macOS ve Linux'ta `.venv/bin/python`) yolunu yaz.
> 3. `winget` ile yeni kurulan programı açık duran araç göremeyebilir. Yeniden kurma; PATH'i yenile (Adım 2'deki satır) ya da kullanıcıdan uygulamayı kapatıp açmasını iste, sonra devam et.
> 4. Adım 4'teki `small` konuşma modeli kurulumun parçasıdır: o inmezse canlı odada mikrofon çalışmaz.
> 5. Kurulum, Adım 6'daki `ayarlar.py --kaydet` son satırda `SONUC: Tum araclar ve paketler hazir.` yazınca biter. O zaman kullanıcıya fotoğrafın dosya yolunu verip "bunu üç boyuta çevir" yazmasını söyle.
> 6. Maç verisi anahtarını kurulumda sorma; yalnız maç videosu istenince gerekir.

Komutları kendin çalıştıracaksan:

| Ne istiyorsun | Komut |
| --- | --- |
| **Maç karesini 3D yap** | `kare_videosu.py mac.png -o is` |
| **Sahnenin içinde konuşarak gez** | `canli.py is` |
| **Maçın videosunu yap** (kartlar, kırılma anı, golün 3D tekrarı) | `mac_videosu.py --mac <ID> -o proje` |
| **Konuşmayı taktik tahtasına çevir** | `ses_coz.py` → `derle.py` → `render_al.py` |

- **Program dışarıya bir şey göndermez:** sesin bu bilgisayarda, yerel `faster-whisper` modeliyle yazıya çevrilir; 3D sahne ekran kartında çizilir. Fotoğrafı bir yapay zeka aracına verirsen onu o araç da görür.
- **Hazır görüntü yok:** stat, çim, oyuncular, tribün ve sesler hesapla üretilir. Maç yayını görüntüsü, kulüp logosu ve gerçek oyuncu yüzü kullanılmaz.
- **Ne ölçüldü, ne temsili, ekranda yazar.** Kareden kameranın ve oyuncuların yeri ölçülür; karenin öncesi ve sonrası temsilidir.

---

## 1. Maç karesinden 3D

```bash
# Kamera ve oyuncular bulunur, kontrol görselleri yazılır
python futbol-taktik-masasi/scripts/kare_videosu.py mac.png -o is
# Düzeltmeler ve planla sahne kurulur, kontrol kareleri çıkar
python futbol-taktik-masasi/scripts/kare_videosu.py mac.png -o is --duzeltme is/duzeltme.json --plan is/plan.json
# Sesli film
python futbol-taktik-masasi/scripts/kare_videosu.py mac.png -o is --duzeltme is/duzeltme.json --plan is/plan.json --render
```

- Karede ceza alanı çizgileri, kale ya da orta yuvarlak seçilebilmeli. Yayın kamerası, kale arkası ve tribün açıları çalışır.
- **En rahatı yapay zeka aracıyla:** kareyi ver, "bunu 3D yap" de. Araç kontrol görsellerine bakar, kaçan oyuncuları ve duruşları tamamlar. Elle yapmak istersen dosya biçimleri [references/kareden3d.md](futbol-taktik-masasi/references/kareden3d.md) içinde.
- **Ofsayt çizgisi:** `--cekim "foto tara acil ofsayt don"`. Kamera sondan ikinci savunmacının hizasına iner, öndeki oyuncunun metresini ve ölçüm payını yazar. Fark paydan küçükse "kıl payı" der, karar vermez. Hakem kararı değildir; kare pasın çıktığı an olmalı.
- `--dikey` 9:16 verir. `--konusma kayit.m4a` kamerayı senin sözünle yönetir: ne dersen o olur, film konuşman kadar sürer.
- Kare filmde görünür. Yayımlayacaksan kendi çektiğin ya da lisansı izin veren bir fotoğraf kullan.

## 2. Canlı oda: konuş, kamera uçsun

```bash
python futbol-taktik-masasi/scripts/canli.py is                # fotoğraftan kurulan sahne
python futbol-taktik-masasi/scripts/canli.py proje/tekrar3d    # maç dosyasından kurulan gol
```

Bütün golleri kurduysan (`--tekrar hepsi`) klasörün adı `tekrar3d_01_<dakika>` biçimindedir. `--motor eski` ile kurulan gol odada açılmaz.

Tarayıcıda açılır. "Mikrofonla başla"ya bas ve konuş: "kalecinin gözünden göster", "dur", "etrafında dön", "geri sar", "yavaş çekim", "yağmur yağsın", "kaleciyle top arasını ölç", "ofsayt çizgisini çek". Enter ile yazabilir, fareyle gezebilirsin. Mikrofon, kurulumda inen küçük konuşma modeliyle çalışır (Adım 4). Oturumun sesi saklanır: `canli.py is --film` aynı gösterinin film projesini `is/canli/film` içine kurar, MP4'ü sonunda yazdığı `render_al.py` komutu çıkarır. Komut oda açık kaldıkça bitmez; Ctrl+C kapatır.

## 3. Tek komutla maç videosu

Python komutu çalıştırabiliyorsan yapay zekaya gerek yok. Kurulumda Adım 0, 1, 2, 3 ve 5 yeterli. Konuşma modeli (Adım 4) bu yol için gerekmez.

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
- **Çıktılar:** `fb_ts/mac_videosu.mp4` (yalnız stat sesi) ve `fb_ts/mac_videosu_sesli.mp4` (senin anlatımınla). Tarayıcı önizlemesi `fb_ts/tahta/onizleme.html`.
- **Işık ve hava:** 3D tekrar, golün atıldığı saatteki güneşi ve maç dosyasındaki havayı kullanır. `--isik` ve `--hava` ile değişir.
- **Seçenekler:**
  - 3D tekrar, kırılma anı adaylarından golü olan ilkini kurar. Adaylar ve kaynaklı nedenleri `<proje>/kirilma_adaylari.json` dosyasına yazılır.
  - `--tekrar hepsi` maçın bütün gollerini sırayla 3D gösterir: kırılma anı tam uzunlukta, öbürleri 10–12 saniye. Render gol başına birkaç dakika sürer.
  - `--tekrar <dakika>` başka bir golün 3D tekrarını kurar (uzatmada `90+5` gibi), `--tekrar yok` tekrarı kapatır.
  - `--odak-takim home` ya da `away` kartların takımını seçer. Yazmazsan kazanan takım gösterilir.
  - `--marka "Kanal adın"` sağ üste kanal adını yazar. Hep aynı ad çıksın istersen `ayarlar.json` içindeki `"marka"` alanına yaz.
  - `--tema dark-cockpit` ya da `tactical-notebook` görünümü değiştirir.
  - `--saha-sesi yok` stat sesini, `--motor eski` yeni stadyum motorunu kapatır (zayıf ekran kartı için).
  - `--kontrol` render almadan kontrol kareleri çıkarır.
- **Python bilmiyorsan:** bu klasörü bilgisayarında çalışan bir yapay zeka aracına (Claude Code ya da Antigravity gibi) ver ve "bunu kur" de. Sonra "şu maçın videosunu yap" de.

Ekrana giren her sayı maç dosyasından gelir. Oyuncu yerleri ve koşular temsilidir, ekranda "TEMSİLİ" yazar.

## 4. Konuşmadan taktik tahtası

Futbol analizini sesli anlatıyorsun, tahta kendini kuruyor: adı söylenen oyuncu sahaya iniyor, diziliş değişiyor, koşu okları çiziliyor, boşalan alan taranıyor, maç verileri kartlarla geliyor. Komutlar aşağıda, "İki anlatım yolu" bölümünde.

- **İki çıktı birden:** tarayıcıda sesle senkron çalışan `onizleme.html` ve HyperFrames ile 16:9 / 9:16 MP4.
- **13 olay tipi + 5 veri kartı:** kadro sayımı, diziliş geçişi (`4-3-3 → 3-5-2`), ok üstünde koşu, alan tarama ve rakibi dışa açma, pas, üçgen, balon, kamera odağı, faz bandı, otomatik odak, forma deseni ve istatistik kartları.
- **Dört görünüm:** Koyu Kokpit, Krem Taktik Defteri, 2.5D İzometrik, Yeşil Ekran.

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
    │   ├── kare_videosu.py    # Tek komutla maç karesinden 3D film ya da canlı oda
    │   ├── kare3d.py          # Fotoğraftan kamera ve oyuncu yerleri
    │   ├── sahne3d.py, foto_isik.py, foto_izgara.py  # Fotoğraftan sahne, ışık okuma, piksel ızgarası
    │   ├── canli.py, soz_kamera.py  # Canlı oda ve söz → kamera
    │   ├── saha_sesi.py       # Tribün, vuruş ve file sesi (hesapla)
    │   ├── mac_videosu.py     # Tek komutla maç videosu
    │   ├── kaynak_bzzoiro.py  # BSD'den maç dosyası
    │   ├── mac_verisi_dogrula.py, mac_senaryo_uret.py, yayin.py  # Maç dosyası araçları
    │   ├── kirilma_ani.py     # Kırılma anı adayları
    │   └── tekrar3d.py, gol3d.py, hava.py  # Golün 3D tekrarı ve o anın ışığı
    ├── templates/             # Tahta motoru, temalar, 14 diziliş, stadyum3d/ (3D motor), tekrar3d/ (three.js), fonts/
    ├── references/            # Kareden 3D, 3D motor, DSL şeması, taktik sözlüğü, maç dosyası, yayın, kırılma anı, 3D tekrar
    └── examples/              # 3 hazır örnek senaryo + maç dosyası şablonu
```

---

## Gereksinimler

| Araç | Ne için gerekir? | Not |
| --- | --- | --- |
| **Python 3.11 veya üstü** (3.12 ile denendi) | Tüm betikler | Sanal ortam (`venv`) önerilir |
| **FFmpeg + FFprobe** | Ses kesme (`ses_coz.py`), süre ölçümü, −14 LUFS ses miksi | Sistem PATH'inde veya `ayarlar.json`'da |
| **Node.js 22+ (LTS)** | HyperFrames `0.9.25` CLI (`npx`) | Yalnız `render_al.py` (lint, kontrol karesi, MP4) için |
| **Yerel konuşma modeli** (`faster-whisper-small`, 484 MB) | Canlı odada mikrofon, konuşmadan kelime zamanı çıkarma (`ses_coz.py`) | Kurulumun parçası (Adım 4). Yalnız maç videosu yapacaksan gerekmez |
| **Ekran kartı** | 3D sahne (fotoğraf, gol tekrarı, canlı oda) | GTX 1660 Ti (6 GB) ile denendi; canlı oda orada saniyede 60 kare çalıştı |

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
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

Bu belgedeki `python`, bu sanal ortamın Python'udur: ya `.\.venv\Scripts\python.exe` yazın ya da pencereyi açınca bir kez `.\.venv\Scripts\Activate.ps1` çalıştırın (izin uyarısı çıkarsa önce `Set-ExecutionPolicy -Scope Process Bypass`).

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
`winget` ile kurun:

```powershell
winget install Gyan.FFmpeg
```

Yeni kurulan program açık pencerede görünmezse yeni bir terminal açın ya da PATH'i yenileyin (Python ve Node için de geçerli):

```powershell
$env:Path = [Environment]::GetEnvironmentVariable('Path','Machine') + ';' + [Environment]::GetEnvironmentVariable('Path','User')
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

## Adım 4: Konuşma modeli (canlı odanın mikrofonu)

Canlı oda seni bu modelle duyar. Model bir kez iner, sonra internetsiz çalışır; sesin bilgisayarından çıkmaz. Betikler internetten gizlice model indirmez (`local_files_only=True`), o yüzden indirmeyi kurulumda sen yaparsın.

Sanal ortamın Python'uyla `modeller/` klasörüne indir (`Systran/faster-whisper-small`, 484 MB):

```bash
python -c "from huggingface_hub import snapshot_download; snapshot_download('Systran/faster-whisper-small', local_dir='modeller/faster-whisper-small')"
```

### İsteğe bağlı: büyük model
Konuşma kaydından taktik tahtası kuracaksan bunu da indir (`dropbox-dash/faster-whisper-large-v3-turbo`, 1,62 GB). Futbolcu ve takım adlarını çok daha doğru yazar; `ses_coz.py` bulunca onu kullanır. Canlı oda küçük modelle daha hızlı cevap verir.

```bash
python -c "from huggingface_hub import snapshot_download; snapshot_download('dropbox-dash/faster-whisper-large-v3-turbo', local_dir='modeller/faster-whisper-large-v3-turbo')"
```

İndirme bitince klasörde `model.bin` bulunmalıdır. SHA-256 değerini depodaki değerle karşılaştırın (17 Aralık 2026'da Hugging Face'teki değerler):

| Model | `model.bin` boyutu | SHA-256 |
| --- | --- | --- |
| `faster-whisper-small` | 483.546.902 bayt | `3e305921506d8872816023e4c273e75d2419fb89b24da97b4fe7bce14170d671` |
| `faster-whisper-large-v3-turbo` | 1.617.884.929 bayt | `e76620f83d5f5b69efd3d87e3dc180c1bd21df9fbebacfd4335e5e1efcc018da` |

- **Windows:** `Get-FileHash modeller\faster-whisper-small\model.bin -Algorithm SHA256`
- **macOS / Linux:** `shasum -a 256 modeller/faster-whisper-small/model.bin`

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
  "hyperframes_telemetri_kapali": true,
  "marka": ""
}
```

### Ayar okuma önceliği
1. Ortam değişkenleri:
   - `TAKTIK_FFMPEG` / `TAKTIK_FFPROBE`
   - `TAKTIK_WHISPER_MODEL` (tek model klasörü) veya `TAKTIK_MODELLER_KLASORU` (üst klasör)
   - `TAKTIK_HF_KOMUT` (ör. `npx --yes hyperframes@0.9.25` veya `hyperframes`)
   - `TAKTIK_HF_WORKERS` (düşük RAM'li bilgisayarlarda `2` yapabilirsiniz)
2. `ayarlar.json`: `TAKTIK_AYARLAR` ortam değişkeniyle ya da `--ayar <dosya>` ile gösterilen dosya (`--ayar` yalnız `ayarlar.py`, `ses_coz.py`, `derle.py` ve `render_al.py`'de var). Gösterilmezse arama sırası:
   - Çalışma klasörü (`./ayarlar.json`)
   - Skill klasörü (`futbol-taktik-masasi/ayarlar.json`)
   - Paket kökü (`../ayarlar.json`)
   - Kullanıcı ev klasörü (`~/.futbol-taktik-masasi/ayarlar.json`)
3. Sistem `PATH` ve varsayılan `npx --yes hyperframes@0.9.25`.

### Kurulum doğrulama (tek komut)
```bash
python futbol-taktik-masasi/scripts/ayarlar.py --kontrol
```
Tüm satırlar `TAMAM` veya geçerli yol gösteriyorsa ve son satır `SONUC: Tum araclar ve paketler hazir.` diyorsa kurulum hazırdır. Eksik bir araç varsa betik anlaşılır Türkçe yönergeyle neyin eksik olduğunu söyler.

---

## Adım 6: Skill'i yapay zeka ajanına ekleme

`futbol-taktik-masasi/` klasörünü kullandığınız ajanın skills dizinine kopyalayın.

### Claude Code
- **Proje içi kurulum:** `<projeniz>/.claude/skills/futbol-taktik-masasi/`
- **Tüm projelerde (kullanıcı düzeyi):** `~/.claude/skills/futbol-taktik-masasi/`

### Antigravity ve diğer `SKILL.md` uyumlu ajanlar
- **Proje içi kurulum:** `<projeniz>/.agents/skills/futbol-taktik-masasi/`
- **Kullanıcı düzeyi:** `~/.agents/skills/futbol-taktik-masasi/`

### Son adım: yolları kaydet
Kopyalanan skill başka bir klasörden çalışır; Python'u, FFmpeg'i ve konuşma modelini bulabilmesi için yolları bir kez kaydedin:

- **Windows (PowerShell):** `.\.venv\Scripts\python.exe futbol-taktik-masasi/scripts/ayarlar.py --kaydet`
- **macOS / Linux:** `.venv/bin/python futbol-taktik-masasi/scripts/ayarlar.py --kaydet`

Komut tam yolları `~/.futbol-taktik-masasi/` klasörüne yazar (`ayarlar.json` ve `python.txt`); orada duran anahtar ve ayarlar korunur. Son satırda `SONUC: Tum araclar ve paketler hazir.` yazmalı. Paket klasörünü taşırsanız yeniden çalıştırın. Skill yapay zeka aracında görünmüyorsa yeni bir sohbet açın.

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

- **`ffmpeg bulunamadi`:** FFmpeg'i kurduktan sonra PATH'i yenileyin (Adım 2), terminali kapatıp yeniden açın veya `ayarlar.json` içindeki `"ffmpeg"` alanına tam yolu yazın.
- **`faster-whisper modeli bulunamadi`:** Model klasöründe `model.bin` olduğundan emin olun; `ayarlar.json` içinde `"modeller_klasoru"` veya `"whisper_model"` yolunu kontrol edin.
- **Render sırasında RAM daralıyor:** `ayarlar.json` içinde `"hyperframes_workers": 2` (veya `TAKTIK_HF_WORKERS=2`) yapın.
- **"Kamera bulunamadı" ya da "güven düşük":** karede saha çizgileri az görünüyor olabilir. Fotoğrafta gördüğün 4–6 saha noktasını `duzeltme.json` içine yaz ([references/kareden3d.md](futbol-taktik-masasi/references/kareden3d.md)).
- **3D render "not ready" diye duruyor ya da çok yavaş:** başka ağır programları kapat; 3D sahneler kendiliğinden iki işçiyle çalışır. Maç videosunda `--motor eski` daha hafiftir.
- **Canlı oda takılıyor:** `canli.py is --hafif`. Mikrofon çalışmazsa `ayarlar.py --kontrol` çıktısında konuşma modelinin yolu görünmeli (Adım 4); bu arada Enter'a basıp komutu yazabilirsin.
- **Önizleme HTML'i açılınca ses çalmıyor:** Bazı tarayıcılar `file://` adresinde otomatik oynatmayı engeller; sayfadaki **▶ Oynat** düğmesine tıklayın veya klasörde `python -m http.server` açıp `http://localhost:8000/onizleme.html` üzerinden bakın.

---

## Lisanslar

Paketteki tüm dosyaların, `templates/gsap.min.js` (GSAP 3.15.0) bileşeninin ve harici bağımlılıkların lisans ayrıntıları için [LISANSLAR.md](LISANSLAR.md) dosyasına bakın.

## Türkçe yazı ve oyuncu adları

Inter ve JetBrains Mono `futbol-taktik-masasi/templates/fonts/` içinde gelir (SIL Open Font License 1.1, lisans metinleri aynı klasörde). Derleyici bunları çıktıya kopyalar; Türkçe ve Orta Avrupa harfleri doğru çizilir. Dosyalar yoksa sistem yazı tipi kullanılır.

## Sürümler

- **v2.0.1:** topun kaleye girdiği köşe düzeltildi. Kaynak kale ağzını ayrı ölçekle ve ters eksenle veriyor; önceki sürümler golü kalenin karşı yanına ve olduğundan alçağa çiziyordu. Daha önce çekilmiş maç dosyaları okunurken kendiliğinden düzelir; tahtayı ya da 3D tekrarı yeniden kurmak yeter.
- **v2.0:** maç karesinden 3D (`kare_videosu.py`), konuşarak yönetilen canlı oda (`canli.py`), yeni stadyum motoru (gerçek insan modelleri, tribün, çim, gündüz/akşam/gece, yağmur), kalecinin gözünden kamera, golün gerçek saatindeki ışık, hesapla üretilen stat sesi. Kurulum artık canlı odanın konuşma modelini de indirir.
- **v1.7:** 3D tekrarda top golün kaynaktaki pas zincirinden çıkar; korner, orta, serbest vuruş, penaltı ve kendi kalesine gol kendi dizilişiyle kurulur. Kartlar kazanan takımı gösterir. `3-4-1-2` ve `4-4-1-1` eklendi.
- **v1.6:** tek komutla maç videosu, kırılma anı bulucu, golün 3D tekrarı.
- **v1.5:** gerçek maç dosyasından tahta, veri kartları, maç saati ve grafikler.

Eski `mac_verisi.json` dosyaları çalışır. Pas zinciri, saat ve hava bilgisi için maçı `kaynak_bzzoiro.py` ile yeniden çek.
