#!/usr/bin/env bash
# BİLGE 9B ince ayar işini bu bilgisayardan yönetir (Git Bash).
#   bash bulut.sh yukle            kod ve veriyi kovaya koyar
#   bash bulut.sh izin             işin hizmet hesabına hf-token gizli anahtarını okuma izni verir
#   bash bulut.sh kur              işi is.yaml'dan kurar ya da günceller
#   bash bulut.sh calistir [ENV]   yeni koşu başlatır (ör. ADIM_SINIRI=5); koşu adını yazar
#   bash bulut.sh durum            son koşuların durumu
#   bash bulut.sh gunluk [N]       son N günlük satırı
#   bash bulut.sh bekle KOSU       koşu bitene kadar bekler (arka planda çalıştırmak için)
#   bash bulut.sh indir KOSU [desen]  çıktıları C:/araclar/models/bicalistir-asistan-9b/KOSU altına indirir
# Git Bash'te gcloud kendi Python'unu kullansın diye CLOUDSDK_PYTHON verilir. Antivirüsünüz HTTPS trafiğini
# tarıyorsa gcloud'a sertifika paketini gösterin: export CLOUDSDK_CORE_CUSTOM_CA_CERTS_FILE=<paket.pem>
set -euo pipefail
cd "$(dirname "$0")"
BP="$(cygpath -u "${LOCALAPPDATA:-C:/Users/$USERNAME/AppData/Local}")/Google/Cloud SDK/google-cloud-sdk/platform/bundledpython/python.exe"
[ -x "$BP" ] && export CLOUDSDK_PYTHON="${CLOUDSDK_PYTHON:-$BP}"
PROJE="${PROJE:-PROJE_ADINIZ}"
BOLGE=europe-west4
KOVA="${KOVA:-gs://KOVA_ADINIZ}"
IS=bilge-ince-ayar
HESAP="${BULUT_HESAP:-}"
if [ -z "$HESAP" ]; then
  for a in $(gcloud auth list --format='value(account)' --filter='account~gmail'); do
    if gcloud projects describe "$PROJE" --account "$a" --format='value(projectId)' > /dev/null 2>&1; then HESAP=$a; break; fi
  done
fi
[ -n "$HESAP" ] || { echo "projeye erişen gmail hesabı yok"; exit 1; }
G() { gcloud "$@" --project "$PROJE" --account "$HESAP"; }

case "${1:-}" in
  yukle)
    G storage cp istem.py egit.py is.sh "$KOVA/kod/"
    G storage cp veri/sinav_parcalari.json "$KOVA/veri/sinav_parcalari.json"
    G storage cp "${VERI_CSV:-veri/train.csv}" "$KOVA/veri/train.csv"
    G storage ls -l "$KOVA/kod/" "$KOVA/veri/" ;;
  izin)
    NO=$(G projects describe "$PROJE" --format='value(projectNumber)')
    G secrets add-iam-policy-binding hf-token --member "serviceAccount:${NO}-compute@developer.gserviceaccount.com" \
      --role roles/secretmanager.secretAccessor --format='value(etag)' ;;
  kur)
    G run jobs replace is.yaml --region "$BOLGE" ;;
  calistir)
    KOSU=$(date -u +%Y%m%d-%H%M%S)
    G run jobs execute "$IS" --region "$BOLGE" --async --update-env-vars "KOSU=$KOSU${2:+,$2}" --format='value(metadata.name)'
    echo "KOSU=$KOSU" ;;
  durum)
    G run jobs executions list --job "$IS" --region "$BOLGE" --limit 3 \
      --format='table(metadata.name,status.startTime,status.completionTime,status.succeededCount,status.failedCount)' ;;
  gunluk)
    G logging read "resource.type=cloud_run_job AND resource.labels.job_name=$IS" --limit "${2:-40}" --freshness 4h \
      --format='value(textPayload)' | tac ;;
  bekle)
    while true; do
      if G storage ls "$KOVA/cikti/$2/TAMAM" > /dev/null 2>&1; then echo "TAMAM $2"; break; fi
      if G storage ls "$KOVA/cikti/$2/HATA" > /dev/null 2>&1; then echo "HATA $2"; break; fi
      S=$(G run jobs executions list --job "$IS" --region "$BOLGE" --limit 1 --format='value(status.completionTime)' 2> /dev/null || true)
      if [ -n "$S" ]; then sleep 30; G storage ls "$KOVA/cikti/$2/TAMAM" > /dev/null 2>&1 && echo "TAMAM $2" || echo "BİTTİ (işaret yok) $2"; break; fi
      sleep 60
    done
    G logging read "resource.type=cloud_run_job AND resource.labels.job_name=$IS" --limit 60 --freshness 4h \
      --format='value(textPayload)' | tac ;;
  indir)
    HEDEF="C:/araclar/models/bicalistir-asistan-9b/$2"
    mkdir -p "$HEDEF"
    G storage cp -r "$KOVA/cikti/$2/${3:-*}" "$HEDEF/"
    ls -la "$HEDEF" ;;
  *)
    sed -n '2,12p' "$0" ;;
esac
