#!/usr/bin/env bash
set -euo pipefail

# Builds the rootless Podman TRELLIS image (CUDA 12.1 + PyTorch 2.4 + RTX 4070 SM 8.9),
# symlinks the `trellis` launcher into ~/.local/bin/trellis, and runs `trellis check`.

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "${SCRIPT_DIR}/.." && pwd)"
IMAGE="localhost/netstorm-trellis:latest"
LAUNCHER="${REPO_ROOT}/tools/trellis/run-trellis.sh"
BIN_LINK="${HOME}/.local/bin/trellis"

if ! command -v podman >/dev/null 2>&1; then
    echo "ERROR: podman is required (sudo dnf install podman)" >&2
    exit 1
fi

chmod +x "$LAUNCHER"
mkdir -p "${HOME}/.local/bin"

echo "[setup-trellis] Building ${IMAGE} (this takes several minutes on first build)..."
podman build \
    -t "$IMAGE" \
    -f "${REPO_ROOT}/tools/trellis/Containerfile" \
    "${REPO_ROOT}/tools/trellis"

ln -sf "$LAUNCHER" "$BIN_LINK"
echo "[setup-trellis] Linked ${BIN_LINK} -> ${LAUNCHER}"

echo "[setup-trellis] Running GPU and CUDA-extension verification..."
"$BIN_LINK" check
