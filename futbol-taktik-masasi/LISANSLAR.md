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
- `futbol-taktik-masasi/templates/pitch_engine.js`
- `futbol-taktik-masasi/templates/themes.css`
- `futbol-taktik-masasi/templates/formations.json`
- `futbol-taktik-masasi/references/dsl_semasi.md`
- `futbol-taktik-masasi/references/turkce_taktik_sozluk.md`
- `futbol-taktik-masasi/examples/*.json`
- `README.md`, `requirements.txt`, `ayarlar.ornek.json`, `LISANSLAR.md`

> **Not:** Bu dosyalar deponun kökündeki MIT lisansıyla paylaşılır ([LICENSE](../LICENSE)). `templates/gsap.min.js` bu lisansın dışındadır; koşulları aşağıda.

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
| `Pillow` | `13.0.0` | MIT-CMU | `render_al.py --snapshots` kontakt sayfa |
| FFmpeg / FFprobe | 9.0.2 (veya güncel) | LGPL 2.1+ / GPL 2+ (derlemeye bağlı) | Ses kesme, süre okuma, −14 LUFS ses miksi |
| Node.js | 22+ LTS | MIT | `npx hyperframes@0.9.25` çalıştırma |

---

## 3. Kullanıcının indirdiği yapay zekâ modelleri (pakette yoktur)

| Model | Depo | Temel model lisansı | Boyut (yaklaşık) |
| --- | --- | --- | --- |
| `faster-whisper-large-v3-turbo` *(önerilen)* | `dropbox-dash/faster-whisper-large-v3-turbo` *(eski ad: `mobiuslabsgmbh/faster-whisper-large-v3-turbo`)* | MIT (OpenAI Whisper large-v3-turbo, CTranslate2 dönüşümü) | ~1,62 GB |
| `faster-whisper-small` *(hafif seçenek)* | `Systran/faster-whisper-small` | MIT (OpenAI Whisper small, CTranslate2 dönüşümü) | ~484 MB |

---

## 4. Fontlar ve medya
- `themes.css` ve `derle.py` harici CDN ya da Google Fonts bağlantısı kullanmaz; yerel sistem fontları (`Inter`, `Segoe UI`, `JetBrains Mono`, `Consolas`) ve HyperFrames'in kendi yerleşik fontları kullanılır.
- Pakette kulüp logosu, oyuncu fotoğrafı, telifli ses veya kişisel ses klonu bulunmaz.
