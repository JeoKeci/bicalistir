# Lisanslar ve Üçüncü Taraf Bileşenler

Bu belge, `futbol-taktik-masasi` paketinin içinde gelen dosyalar ile kullanıcının kendi bilgisayarına ayrıca kurduğu araç ve modellerin lisans durumunu özetler.

---

## 1. Paketin içindeki dosyalar

### 1.1 Özgün proje dosyaları
Aşağıdaki dosyalar bu proje için özgün olarak yazılmıştır:
- `futbol-taktik-masasi/SKILL.md`
- `futbol-taktik-masasi/scripts/ayarlar.py`
- `futbol-taktik-masasi/scripts/ses_coz.py`
- `futbol-taktik-masasi/scripts/senaryo_dogrula.py`
- `futbol-taktik-masasi/scripts/derle.py`
- `futbol-taktik-masasi/scripts/render_al.py`
- `futbol-taktik-masasi/scripts/kaynak_bzzoiro.py`, `mac_verisi_dogrula.py`, `mac_senaryo_uret.py`, `yayin.py`
- `futbol-taktik-masasi/scripts/mac_videosu.py`, `kirilma_ani.py`, `tekrar3d.py`, `gol3d.py`, `hava.py`
- `futbol-taktik-masasi/scripts/kare_videosu.py`, `kare3d.py`, `sahne3d.py`, `foto_isik.py`, `foto_izgara.py`, `canli.py`, `soz_kamera.py`, `saha_sesi.py`
- `futbol-taktik-masasi/templates/pitch_engine.js`
- `futbol-taktik-masasi/templates/broadcast.js`
- `futbol-taktik-masasi/templates/tekrar3d/tekrar3d.js`
- `futbol-taktik-masasi/templates/stadyum3d/*.js`
- `futbol-taktik-masasi/templates/themes.css`
- `futbol-taktik-masasi/templates/formations.json`
- `futbol-taktik-masasi/references/*.md`
- `futbol-taktik-masasi/references/duruslar.jpg` (duruş tablosu; 1.4'teki CC0 modellerle bu motorda çizildi)
- `futbol-taktik-masasi/examples/*.json`
- `README.md`, `requirements.txt`, `ayarlar.ornek.json`, `LISANSLAR.md`

> **Not:** Bu dosyalar deponun kökündeki MIT lisansıyla paylaşılır ([LICENSE](../LICENSE)). `templates/gsap.min.js`, `templates/tekrar3d/three.*.js`, `templates/stadyum3d/varlik/` ve `templates/fonts/` bu lisansın dışındadır; koşulları aşağıda.

### 1.2 Gömülü üçüncü taraf dosya: `templates/gsap.min.js`

| Alan | Değer |
| --- | --- |
| Bileşen | GSAP (GreenSock Animation Platform) `3.15.0` |
| Telif | Copyright 2026, GreenSock. All rights reserved. (`@author: Jack Doyle`) |
| Lisans | **GreenSock Standard "No Charge" License** (`https://gsap.com/standard-license`) |
| OSI açık kaynak mı? | **Hayır** (MIT / Apache-2.0 değildir; kaynak görünür, özel standart lisanslıdır) |

**Önemli lisans koşulları (özet — bağlayıcı metin `https://gsap.com/standard-license` adresindedir):**
- Kişisel ve ticari projelerde ücretsiz kullanılabilir.
- Dosya başındaki `@license` / telif bildirimi kaldırılamaz.
- Webflow'un görsel animasyon araçlarıyla yarışan, kodsuz görsel animasyon araçlarında kullanılamaz.
- Dosya, telif başlığı değiştirilmeden pakette duruyor. Silinirse `derle.py` uyarır; resmi `gsap@3.15.0` paketindeki `dist/gsap.min.js` aynı konuma (`futbol-taktik-masasi/templates/gsap.min.js`) konabilir.

### 1.3 Gömülü üçüncü taraf dosya: three.js (`templates/tekrar3d/`)

| Alan | Değer |
| --- | --- |
| Bileşen | three.js `0.187.0` (`three.module.js`, `three.core.js`) |
| Telif | Copyright © 2010-2026 three.js authors |
| Lisans | MIT. Tam metin `templates/tekrar3d/three_LICENSE.txt` |
| Kaynak | npm `three-0.187.0.tgz`. SHA-512 npm'nin yayımladığı değerle aynı, VirusTotal 0/62 (19 Aralık 2026) |
| Kullanım yeri | 3D gol tekrarı, fotoğraftan 3D sahne ve canlı oda |

### 1.4 3D insan modeli ve dokular (`templates/stadyum3d/varlik/`)

| Alan | Değer |
| --- | --- |
| Kaynak | MakeHuman çekirdek ve sistem varlıkları (`http://www.makehumancommunity.org`) |
| Lisans | CC0 1.0 (kamu malı) |
| Ne yapıldı | Gövde, iskelet, saç, ten ve kumaş dokuları küçültülüp tek dosyaya toplandı; forma, eldiven ve krampon yeniden biçimlendirildi |
| Dosya dosya döküm | `templates/stadyum3d/VARLIK_LISANSI.md` |

Yüzler genel insan modelidir, gerçek bir oyuncuya benzetilmemiştir.

### 1.5 Gömülü yazı tipleri (`templates/fonts/`)

| Dosya | Telif | Lisans |
| --- | --- | --- |
| `Inter.ttf` (sürüm 4.001) | Copyright 2016 The Inter Project Authors | SIL Open Font License 1.1, metin `OFL_Inter.txt` |
| `JetBrainsMono.ttf` (sürüm 2.211) | Copyright 2020 The JetBrains Mono Project Authors | SIL Open Font License 1.1, metin `OFL_JetBrainsMono.txt` |

Yazı tipleri değiştirilmeden dağıtılır. Derleyici bunları çıktının `hf/assets/` klasörüne kopyalar; Türkçe ve Orta Avrupa harfleri böylece doğru çizilir.

---

## 2. Kullanıcının ayrıca kurduğu dış araçlar ve kütüphaneler

Aşağıdaki araçlar paketin içinde **bulunmaz**; kullanıcı kendi bilgisayarına kurar:

| Bileşen | Sürüm (denenen) | Lisans | Kullanım yeri |
| --- | --- | --- | --- |
| HyperFrames | `0.9.25` | Apache-2.0 (`https://hyperframes.heygen.com`) | `render_al.py` (lint, kontrol karesi, MP4 render) |
| `faster-whisper` | `1.2.1` | MIT | `ses_coz.py` (yerel CPU konuşma çözümü) |
| `ctranslate2` | `4.9.1` | MIT | `faster-whisper` çıkarım motoru |
| `huggingface-hub` | `2.4.0` | Apache-2.0 | Whisper model indirme |
| `tokenizers` | `0.23.3` | Apache-2.0 | `faster-whisper` alt bağımlılığı |
| `onnxruntime` | `1.32.0` | MIT | `faster-whisper` VAD (`silero-vad`) alt bağımlılığı |
| `av` (PyAV) | `15.1.0` | BSD-3-Clause | `faster-whisper` ses okuma |
| `Pillow` | `13.0.0` | MIT-CMU | Fotoğraf okuma (`kare3d.py`, `sahne3d.py`), kontrol görselleri |
| `numpy` | `2.5.5` | BSD-3-Clause | Kamera hesabı (`kare3d.py`), ışık okuma, stat sesi, canlı oda |
| FFmpeg / FFprobe | 9.0.2 (veya güncel) | LGPL 2.1+ / GPL 2+ (derlemeye bağlı) | Ses kesme, süre okuma, −14 LUFS ses miksi |
| Node.js | 22+ LTS | MIT | `npx hyperframes@0.9.25` çalıştırma |

---

## 3. Kullanıcının indirdiği yapay zeka modelleri (pakette yoktur)

| Model | Depo | Temel model lisansı | Boyut (yaklaşık) |
| --- | --- | --- | --- |
| `faster-whisper-large-v3-turbo` *(isteğe bağlı)* | `dropbox-dash/faster-whisper-large-v3-turbo` *(eski ad: `mobiuslabsgmbh/faster-whisper-large-v3-turbo`)* | MIT (OpenAI Whisper large-v3-turbo, CTranslate2 dönüşümü) | ~1,62 GB |
| `faster-whisper-small` *(kurulumla iner)* | `Systran/faster-whisper-small` | MIT (OpenAI Whisper small, CTranslate2 dönüşümü) | ~484 MB |

---

## 4. Fontlar ve medya
- `themes.css` ve `derle.py` harici CDN ya da Google Fonts bağlantısı kullanmaz. Pakete gömülü Inter ve JetBrains Mono kullanılır (1.5); bulunmazsa sistem fontlarına (`Segoe UI`, `Consolas`) düşülür.
- Maç verisi pakette yoktur. `kaynak_bzzoiro.py` veriyi kullanıcının kendi BSD anahtarıyla çeker; sağlayıcının kullanım koşulları kullanıcıyı bağlar.
- Pakette kulüp logosu, oyuncu fotoğrafı, telifli ses veya kişisel ses klonu bulunmaz. Tribün, vuruş ve file sesi `saha_sesi.py` içinde hesapla üretilir.
- Kullanıcının verdiği maç karesinin hakları sahibine aittir. Yayımlanacak videoda kendi fotoğrafınızı ya da lisansı izin veren bir fotoğrafı kullanın ve künyesini yazın.
