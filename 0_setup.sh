#!/bin/bash
# 0_setup.sh — Environment setup for NL-TMF921 dataset generation pipeline
# Creates .venv, installs deps, builds llama.cpp with CUDA, downloads model
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

echo "=== Stage 0: Environment Setup ==="

# ── 1. Create and activate virtual environment ──────────────────────────────
echo "[1/5] Setting up Python virtual environment..."
if [ ! -d ".venv" ]; then
    python3 -m venv .venv
fi
source .venv/bin/activate
pip install --upgrade pip

# ── 2. Install Python dependencies ─────────────────────────────────────────
echo "[2/5] Installing Python dependencies..."
pip install -r requirements.txt

# ── 3. Build llama.cpp with CUDA support ────────────────────────────────────
echo "[3/5] Building llama.cpp with CUDA support..."
if [ ! -f "llama.cpp/llama-server" ]; then
    if [ ! -d "llama.cpp" ]; then
        git clone https://github.com/ggml-org/llama.cpp
    fi
    cmake llama.cpp -B llama.cpp/build \
        -DBUILD_SHARED_LIBS=OFF -DGGML_CUDA=ON
    cmake --build llama.cpp/build --config Release -j$(nproc) \
        --target llama-server llama-cli
    cp llama.cpp/build/bin/llama-server llama.cpp/
    cp llama.cpp/build/bin/llama-cli llama.cpp/
    echo "  llama.cpp built successfully."
else
    echo "  llama.cpp already built, skipping."
fi

# ── 4. Download Qwen3.5-35B-A3B Dynamic 4-bit GGUF ─────────────────────────
echo "[4/5] Downloading Qwen3.5-35B-A3B GGUF model..."
mkdir -p models/qwen3.5-35b-a3b
if ! ls models/qwen3.5-35b-a3b/*UD-Q4_K_XL* 1>/dev/null 2>&1; then
    HF_HUB_ENABLE_HF_TRANSFER=1 python -c "
from huggingface_hub import snapshot_download
snapshot_download(
    'unsloth/Qwen3.5-35B-A3B-GGUF',
    local_dir='models/qwen3.5-35b-a3b',
    allow_patterns=['*UD-Q4_K_XL*'],
)
print('Model downloaded successfully.')
"
else
    echo "  Model already present, skipping download."
fi

# ── 5. GPU sanity check ────────────────────────────────────────────────────
echo "[5/5] GPU sanity check..."
python -c "
import torch
print(f'  GPU: {torch.cuda.get_device_name(0)}')
gb = torch.cuda.get_device_properties(0).total_memory / 1e9
free_gb = torch.cuda.mem_get_info()[0] / 1e9
print(f'  Total VRAM: {gb:.1f} GB — Free: {free_gb:.1f} GB')
assert free_gb >= 20, f'Not enough free VRAM: {free_gb:.1f} GB (need ~22 GB for model + KV cache)'
print('  GPU check passed ✓')
"

# ── Create output directories ──────────────────────────────────────────────
mkdir -p seeds templates augmented validated dataset/seeds analysis

echo ""
echo "=== Setup complete ==="
echo ""
echo "Next: Start llama-server in a tmux pane:"
echo "  source .venv/bin/activate"
echo "  ./llama.cpp/llama-server \\"
echo "      --model models/qwen3.5-35b-a3b/Qwen3.5-35B-A3B-UD-Q4_K_XL.gguf \\"
echo "      --ctx-size 4096 \\"
echo "      --alias 'Qwen3.5-35B-A3B' \\"
echo "      --port 8000 \\"
echo "      --chat-template-kwargs '{\"enable_thinking\":false}'"
