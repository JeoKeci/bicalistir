#!/usr/bin/env bash
# Cloud Run işi (bilge-ince-ayar): BİLGE 9B ince ayarı, birleştirme, GGUF'a çevirme ve sıkıştırma.
# Kova /mnt/kova'ya bağlı: kod/ (istem.py, egit.py, is.sh), veri/ (train.csv, sinav_parcalari.json), cikti/<KOSU>/.
# Ortam: HF_TOKEN (Secret Manager'dan), KOSU (çalıştırırken verilir), isteğe bağlı ADIM_SINIRI ve ADAPTOR.
# Built with Bilge (https://bilge.gov.tr/license).
set -euo pipefail
KOVA=/mnt/kova
KOSU="${KOSU:-$(date -u +%Y%m%d-%H%M%S)}"
CIKTI="$KOVA/cikti/$KOSU"
AD=bicalistir-asistan-9b
mkdir -p "$CIKTI"
exec > >(tee -a /tmp/is.log) 2>&1
log() { echo "[$(date -u +%H:%M:%S)] $*"; }
bitir() {
  kod=$?
  log "çıkış kodu $kod"
  cp /tmp/is.log "$CIKTI/is.log" 2> /dev/null || true
  cp /tmp/llama_arka.log "$CIKTI/llama_arka.log" 2> /dev/null || true
  if [ "$kod" -eq 0 ]; then date -u > "$CIKTI/TAMAM"; else date -u > "$CIKTI/HATA"; fi
}
trap bitir EXIT

log "koşu $KOSU başladı"
nvidia-smi --query-gpu=name,memory.total,driver_version --format=csv,noheader
python -c "import torch; print('torch', torch.__version__, 'cuda', torch.version.cuda, torch.cuda.is_available())"
free -g | head -2
export HF_HOME=/tmp/hf PYTHONUNBUFFERED=1 TOKENIZERS_PARALLELISM=false PIP_ROOT_USER_ACTION=ignore PIP_DISABLE_PIP_VERSION_CHECK=1
export PIP_BREAK_SYSTEM_PACKAGES=1   # kalıptaki Python sistem Python'u (PEP 668); kap tek kullanımlık, sakıncası yok
[ -n "${HF_TOKEN:-}" ] || { log "HF_TOKEN yok"; exit 1; }

# 1) llama.cpp kaynağı ve CPU derlemesi arka planda (dönüştürme ve sıkıştırma için)
(
  set -e
  export DEBIAN_FRONTEND=noninteractive
  apt-get update -qq
  apt-get install -y -qq --no-install-recommends git cmake build-essential ca-certificates > /dev/null
  git clone --depth 1 https://github.com/ggml-org/llama.cpp /tmp/llama.cpp
  touch /tmp/klon_hazir
  cmake -S /tmp/llama.cpp -B /tmp/llama.cpp/build -DGGML_CUDA=OFF -DLLAMA_CURL=OFF -DCMAKE_BUILD_TYPE=Release \
    -DLLAMA_BUILD_TESTS=OFF -DLLAMA_BUILD_EXAMPLES=OFF
  cmake --build /tmp/llama.cpp/build --target llama-quantize llama-tokenize -j 12
  touch /tmp/derleme_hazir
) > /tmp/llama_arka.log 2>&1 &
ARKA=$!
bekle() {   # $1: hazır dosyası
  while [ ! -f "$1" ]; do
    if ! kill -0 "$ARKA" 2> /dev/null && [ ! -f "$1" ]; then log "llama.cpp hazırlığı başarısız"; tail -40 /tmp/llama_arka.log; exit 1; fi
    sleep 5
  done
}

# 2) Python paketleri (torch kalıptan gelir)
pip install -q --upgrade "transformers>=5.5.4" peft accelerate safetensors sentencepiece protobuf "huggingface_hub[hf_xet]"
python -c "import transformers, peft, torch; print('transformers', transformers.__version__, 'peft', peft.__version__, 'torch', torch.__version__)"

# 3) BİLGE 9B temel modeli
python - << 'EOF'
import time
from huggingface_hub import snapshot_download
t = time.time()
snapshot_download("BILGEM-AI/Bilge-9B-base", local_dir="/tmp/taban")
print(f"indirme {time.time() - t:.0f} sn")
EOF
ls -la /tmp/taban

# 4) Sözlük dönüşüm denemesi: llama.cpp BİLGE'nin ön ayırıcısını tanımalı (erken hata)
bekle /tmp/klon_hazir
pip install -q /tmp/llama.cpp/gguf-py
(cd /tmp/llama.cpp && git log -1 --format='llama.cpp %h %cd %s')
python /tmp/llama.cpp/convert_hf_to_gguf.py /tmp/taban --vocab-only --outfile /tmp/sozluk.gguf
cat > /tmp/gguf_bak.py << 'EOF'
import sys
from gguf import GGUFReader
r = GGUFReader(sys.argv[1])
def deger(k):
    x = r.fields.get(k)
    if x is None:
        return None
    if hasattr(x, "contents"):
        return x.contents()
    v = x.parts[x.data[0]]
    try:
        return bytes(v).decode()
    except Exception:
        return v[0]
for k in sys.argv[2:]:
    print(f"  {k} = {deger(k)}")
if "tokenizer.ggml.pre" in sys.argv[2:]:
    assert deger("tokenizer.ggml.pre") == "bilge", "ön ayırıcı 'bilge' değil"
EOF
python /tmp/gguf_bak.py /tmp/sozluk.gguf general.architecture tokenizer.ggml.model tokenizer.ggml.pre \
  tokenizer.ggml.bos_token_id tokenizer.ggml.eos_token_id tokenizer.ggml.add_bos_token
rm -f /tmp/sozluk.gguf

# 5) Eğitim, sınavlar ve birleştirme (küçük çıktılar doğrudan kovaya)
cp "$KOVA/kod/istem.py" "$KOVA/kod/egit.py" /tmp/
EK=()
[ -n "${ADIM_SINIRI:-}" ] && EK+=(--adim-siniri "$ADIM_SINIRI")
[ -n "${ADAPTOR:-}" ] && EK+=(--adaptor "$KOVA/cikti/$ADAPTOR/adaptor")
[ -n "${SADECE_SINAV:-}" ] && EK+=(--sadece-sinav)
python /tmp/egit.py --taban /tmp/taban --veri "$KOVA/veri/train.csv" --sinav "$KOVA/veri/sinav_parcalari.json" \
  --cikti "$CIKTI" --birlesik /tmp/birlesik "${EK[@]}"
free -g | head -2
if [ -n "${SADECE_SINAV:-}" ]; then log "yalnız sınav: dönüştürme atlandı"; exit 0; fi

# 6) GGUF'a çevirme (bf16), sonra sıkıştırma
python /tmp/llama.cpp/convert_hf_to_gguf.py /tmp/birlesik --outtype bf16 --outfile /tmp/$AD-bf16.gguf
rm -rf /tmp/birlesik
python /tmp/gguf_bak.py /tmp/$AD-bf16.gguf general.architecture tokenizer.ggml.pre qwen3.context_length \
  qwen3.rope.freq_base qwen3.block_count tokenizer.ggml.add_bos_token
bekle /tmp/derleme_hazir
Q=/tmp/llama.cpp/build/bin/llama-quantize
for t in Q3_K_M IQ4_XS Q4_K_M; do
  log "sıkıştırma $t"
  "$Q" /tmp/$AD-bf16.gguf /tmp/$AD-$t.gguf "$t" 16 > /tmp/quant_$t.log 2>&1 || { tail -30 /tmp/quant_$t.log; exit 1; }
  tail -3 /tmp/quant_$t.log
  cp /tmp/$AD-$t.gguf "$CIKTI/"
  ls -la "$CIKTI/$AD-$t.gguf"
  [ "$t" = Q3_K_M ] || rm -f /tmp/$AD-$t.gguf
done
rm -f /tmp/$AD-bf16.gguf

# 7) Kontrol: llama.cpp ile Hugging Face aynı Türkçe metni aynı parçalara bölüyor mu?
METIN="İstanbul'da Excel'de BÇ-500'ün hidrolik yağı 2.000 saatte değişir; toplam 6.940 TL. Türkiye'nin başkenti Ankara'dır."
/tmp/llama.cpp/build/bin/llama-tokenize -m /tmp/$AD-Q3_K_M.gguf -p "$METIN" --ids --log-disable 2> /dev/null | tail -1 > /tmp/ids_llama.txt || true
python - "$METIN" << 'EOF'
import ast, sys
from transformers import AutoTokenizer
hf = AutoTokenizer.from_pretrained("/tmp/taban")(sys.argv[1], add_special_tokens=False)["input_ids"]
try:
    ll = ast.literal_eval(open("/tmp/ids_llama.txt").read().strip())
except Exception as e:
    print("llama-tokenize çıktısı okunamadı:", e); sys.exit(0)
if ll and ll[0] == 0 and (not hf or hf[0] != 0):
    ll = ll[1:]   # baştaki <|im_start|> (başlangıç parçası)
print("Hugging Face:", hf)
print("llama.cpp   :", ll)
print("AYNI" if hf == ll else "FARKLI")
EOF
rm -f /tmp/$AD-Q3_K_M.gguf
ls -la "$CIKTI"
log "bitti"
