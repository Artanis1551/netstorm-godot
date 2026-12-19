#!/usr/bin/env bash
set -euo pipefail

# Reproducible user-space installer for ComfyUI + PyTorch CUDA (no sudo, no nvcc).
# Targets Python 3.13 via uv and creates a local launcher at ~/.local/bin/comfyui.

COMFY_DIR="${COMFY_DIR:-$HOME/.local/opt/comfyui}"
VENV_DIR="${VENV_DIR:-$HOME/.local/opt/comfyui-venv}"
BIN_DIR="${BIN_DIR:-$HOME/.local/bin}"
UV_BIN="${UV_BIN:-$(command -v uv || echo "$HOME/.local/bin/uv")}"
COMFY_REPO="${COMFY_REPO:-https://github.com/comfyanonymous/ComfyUI.git}"
SD_TURBO_URL="${SD_TURBO_URL:-https://huggingface.co/stabilityai/sd-turbo/resolve/main/sd_turbo.safetensors}"

DOWNLOAD_SD_TURBO=0

usage() {
    cat <<'EOF'
Usage: scripts/setup-comfyui.sh [--download-sd-turbo] [--help]

Installs ComfyUI in user-space (~/.local/opt/comfyui) with a Python 3.13 uv
virtualenv (~/.local/opt/comfyui-venv) and PyTorch CUDA wheels (cu128, fallback
cu124), plus the ~/.local/bin/comfyui launcher wrapper.

Options:
  --download-sd-turbo  Download stabilityai/sd-turbo checkpoint (~2.6 GB) into
                       ~/.local/opt/comfyui/models/checkpoints/sd_turbo.safetensors
  -h, --help           Show this help message and exit
EOF
}

while [[ $# -gt 0 ]]; do
    case "$1" in
        --download-sd-turbo)
            DOWNLOAD_SD_TURBO=1
            shift
            ;;
        -h|--help)
            usage
            exit 0
            ;;
        *)
            echo "Unknown option: $1" >&2
            usage >&2
            exit 1
            ;;
    esac
done

if [[ ! -x "$UV_BIN" ]]; then
    echo "Error: uv not found at '$UV_BIN'. Install uv first (https://docs.astral.sh/uv/)." >&2
    exit 1
fi

if ! "$UV_BIN" python find 3.13 >/dev/null 2>&1; then
    echo "Installing Python 3.13 via uv..."
    "$UV_BIN" python install 3.13
fi

mkdir -p "$(dirname "$COMFY_DIR")" "$BIN_DIR"

if [[ -d "$COMFY_DIR/.git" ]]; then
    echo "ComfyUI repo already present at $COMFY_DIR (updating fast-forward if clean)..."
    if git -C "$COMFY_DIR" diff --quiet && git -C "$COMFY_DIR" diff --cached --quiet; then
        git -C "$COMFY_DIR" pull --ff-only || true
    fi
else
    echo "Cloning ComfyUI into $COMFY_DIR..."
    git clone --depth 1 "$COMFY_REPO" "$COMFY_DIR"
fi

if [[ ! -x "$VENV_DIR/bin/python" ]]; then
    echo "Creating Python 3.13 virtualenv at $VENV_DIR..."
    "$UV_BIN" venv --python 3.13 "$VENV_DIR"
fi

VENV_PY="$VENV_DIR/bin/python"

echo "Installing PyTorch CUDA wheels (cu128, fallback cu124)..."
if ! "$UV_BIN" pip install --python "$VENV_PY" torch torchvision torchaudio --index-url https://download.pytorch.org/whl/cu128; then
    echo "cu128 wheel index failed; falling back to cu124..." >&2
    "$UV_BIN" pip install --python "$VENV_PY" torch torchvision torchaudio --index-url https://download.pytorch.org/whl/cu124
fi

echo "Installing ComfyUI requirements..."
"$UV_BIN" pip install --python "$VENV_PY" -r "$COMFY_DIR/requirements.txt"

# Ensure CUDA build of torch wasn't overwritten by PyPI CPU wheel during requirements install.
if ! "$VENV_PY" -c "import torch, sys; sys.exit(0 if torch.cuda.is_available() or '+cu' in torch.__version__ else 1)" 2>/dev/null; then
    echo "Re-pinning PyTorch CUDA wheels after requirements install..."
    if ! "$UV_BIN" pip install --python "$VENV_PY" --reinstall torch torchvision torchaudio --index-url https://download.pytorch.org/whl/cu128; then
        "$UV_BIN" pip install --python "$VENV_PY" --reinstall torch torchvision torchaudio --index-url https://download.pytorch.org/whl/cu124
    fi
fi

LAUNCHER="$BIN_DIR/comfyui"
cat > "$LAUNCHER" <<EOF
#!/usr/bin/env bash
exec "$VENV_PY" "$COMFY_DIR/main.py" --listen 127.0.0.1 --port 8188 "\$@"
EOF
chmod +x "$LAUNCHER"

echo "Verifying PyTorch + CUDA..."
"$VENV_PY" -c "import torch; print('torch:', torch.__version__, 'cuda_available:', torch.cuda.is_available(), 'device:', torch.cuda.get_device_name(0) if torch.cuda.is_available() else 'NONE')"

if [[ "$DOWNLOAD_SD_TURBO" -eq 1 ]]; then
    CKPT_DIR="$COMFY_DIR/models/checkpoints"
    CKPT_PATH="$CKPT_DIR/sd_turbo.safetensors"
    mkdir -p "$CKPT_DIR"
    if [[ -f "$CKPT_PATH" ]]; then
        echo "Checkpoint already exists: $CKPT_PATH"
    else
        echo "Downloading sd_turbo.safetensors into $CKPT_PATH..."
        curl -fL --progress-bar -C - -o "$CKPT_PATH.part" "$SD_TURBO_URL"
        mv "$CKPT_PATH.part" "$CKPT_PATH"
        echo "Downloaded $CKPT_PATH"
    fi
fi

echo "Done! Start ComfyUI with: $LAUNCHER"
