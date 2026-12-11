#!/usr/bin/env bash
# Hugging Face anahtarını Google Cloud'daki gizli anahtar deposuna (Secret Manager, "hf-token") koyar.
# Bulutta çalışan eğitim işi BİLGE 9B'yi bu anahtarla indirir. Anahtar bu bilgisayardaki dosyadan doğrudan okunur,
# ekrana yazılmaz. Bu betiği kullanıcı kendisi çalıştırır (hf_anahtari_buluta_koy.bat ile çift tıklayarak).
set -euo pipefail
BP="$(cygpath -u "${LOCALAPPDATA:-C:/Users/$USERNAME/AppData/Local}")/Google/Cloud SDK/google-cloud-sdk/platform/bundledpython/python.exe"
[ -x "$BP" ] && export CLOUDSDK_PYTHON="${CLOUDSDK_PYTHON:-$BP}"
PROJE="${PROJE:-PROJE_ADINIZ}"
DOSYA="$(cygpath -u "${USERPROFILE:-C:/Users/$USERNAME}")/.cache/huggingface/token"
[ -s "$DOSYA" ] || { echo "Hugging Face anahtar dosyası bulunamadı: $DOSYA"; exit 1; }

HESAP=""
for a in $(gcloud auth list --format='value(account)' --filter='account~gmail'); do
  if gcloud projects describe "$PROJE" --account "$a" --format='value(projectId)' > /dev/null 2>&1; then HESAP=$a; break; fi
done
[ -n "$HESAP" ] || { echo "Projeye erişen Google hesabı yok (gcloud auth login --no-activate)"; exit 1; }

if gcloud secrets describe hf-token --project "$PROJE" --account "$HESAP" > /dev/null 2>&1; then
  gcloud secrets versions add hf-token --data-file="$DOSYA" --project "$PROJE" --account "$HESAP"
else
  gcloud secrets create hf-token --data-file="$DOSYA" --replication-policy=automatic --project "$PROJE" --account "$HESAP"
fi
echo
echo "Tamam: hf-token gizli anahtarı Google Cloud'da hazır. Bu pencereyi kapatabilirsin."
