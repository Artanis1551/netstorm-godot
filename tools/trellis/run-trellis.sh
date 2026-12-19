#!/usr/bin/env bash
set -euo pipefail

IMAGE="localhost/netstorm-trellis:latest"
SCRIPT_DIR="$(cd "$(dirname "$(readlink -f "${BASH_SOURCE[0]}")")" && pwd)"
REPO_ROOT="$(cd "${SCRIPT_DIR}/../.." && pwd)"
HOST_UID_HOME="${HOME}"

usage() {
    cat <<'EOF'
Usage: trellis <command> [args...]

Commands:
  check                          Verify nvidia-smi, CUDA, RTX 4070, and all TRELLIS extensions
  generate --image IN --out OUT  Run headless image-to-3D and export a .glb asset
           [--seed N] [--simplify 0.95] [--texture-size 512] [--model ID]
  batch --manifest JSON          Run resumable batch image-to-3D from a JSON manifest
           [--seed N] [--simplify 0.88] [--texture-size 1024] [--model ID]
  demo                           Start the Gradio web UI on http://127.0.0.1:7860
  shell                          Open an interactive bash shell inside the container
EOF
}

build_gpu_args() {
    GPU_ARGS=(
        --security-opt label=disable
        --ipc=host
    )

    for dev in /dev/nvidia0 /dev/nvidiactl /dev/nvidia-uvm /dev/nvidia-uvm-tools /dev/nvidia-modeset; do
        if [[ -e "$dev" ]]; then
            GPU_ARGS+=(--device "$dev")
        fi
    done

    # Dynamically bind-mount host NVIDIA CUDA/GL/NVML shared libs (survives driver updates)
    local lib
    declare -A seen_libs=()
    shopt -s nullglob
    for lib in \
        /usr/lib64/libcuda.so* \
        /usr/lib64/libcudadebugger.so* \
        /usr/lib64/libnvidia-*.so* \
        /usr/lib64/libEGL_nvidia.so* \
        /usr/lib64/libGLX_nvidia.so*; do
        local base
        base="$(basename "$lib")"
        if [[ -n "${seen_libs[$base]+x}" ]]; then
            continue
        fi
        seen_libs[$base]=1
        GPU_ARGS+=(-v "${lib}:/usr/local/nvidia/lib64/${base}:ro")
    done
    shopt -u nullglob

    if [[ -x /usr/bin/nvidia-smi ]]; then
        GPU_ARGS+=(-v /usr/bin/nvidia-smi:/usr/local/bin/nvidia-smi:ro)
    fi

    # Persistent model & segmentation caches on host
    mkdir -p "${HOST_UID_HOME}/.cache/huggingface" "${HOST_UID_HOME}/.cache/torch" "${HOST_UID_HOME}/.u2net"
    GPU_ARGS+=(
        -v "${HOST_UID_HOME}/.cache/huggingface:/root/.cache/huggingface"
        -v "${HOST_UID_HOME}/.cache/torch:/root/.cache/torch"
        -v "${HOST_UID_HOME}/.u2net:/root/.u2net"
        -v "${REPO_ROOT}:/workspace"
    )
}

map_host_path() {
    local raw="$1"
    local abs
    abs="$(realpath -m "$raw")"
    if [[ "$abs" == "${REPO_ROOT}"/* ]]; then
        MAPPED_PATH="/workspace/${abs#${REPO_ROOT}/}"
        return
    fi
    if [[ "$abs" == "${REPO_ROOT}" ]]; then
        MAPPED_PATH="/workspace"
        return
    fi
    # Outside repo: mount its parent directory cleanly
    local parent
    parent="$(dirname "$abs")"
    local name
    name="$(basename "$abs")"
    mkdir -p "$parent"
    local mount_target="/mnt/trellis_io_${EXTRA_MOUNT_IDX}"
    EXTRA_MOUNT_IDX=$((EXTRA_MOUNT_IDX + 1))
    GPU_ARGS+=(-v "${parent}:${mount_target}")
    MAPPED_PATH="${mount_target}/${name}"
}

if [[ $# -lt 1 ]]; then
    usage
    exit 1
fi

CMD="$1"
shift

build_gpu_args
EXTRA_MOUNT_IDX=0

case "$CMD" in
    check)
        exec podman run --rm "${GPU_ARGS[@]}" "$IMAGE" bash -lc \
            'nvidia-smi --query-gpu=name,driver_version,memory.total --format=csv,noheader && python /opt/trellis/netstorm_generate_glb.py --check'
        ;;

    generate)
        FORWARD_ARGS=()
        while [[ $# -gt 0 ]]; do
            case "$1" in
                --image|--out)
                    if [[ $# -lt 2 ]]; then
                        echo "Missing value for $1" >&2
                        exit 2
                    fi
                    map_host_path "$2"
                    FORWARD_ARGS+=("$1" "$MAPPED_PATH")
                    shift 2
                    ;;
                *)
                    FORWARD_ARGS+=("$1")
                    shift
                    ;;
            esac
        done
        exec podman run --rm "${GPU_ARGS[@]}" "$IMAGE" \
            python /opt/trellis/netstorm_generate_glb.py "${FORWARD_ARGS[@]}"
        ;;

    batch)
        FORWARD_ARGS=()
        while [[ $# -gt 0 ]]; do
            case "$1" in
                --manifest)
                    if [[ $# -lt 2 ]]; then
                        echo "Missing value for $1" >&2
                        exit 2
                    fi
                    map_host_path "$2"
                    FORWARD_ARGS+=("$1" "$MAPPED_PATH")
                    shift 2
                    ;;
                *)
                    FORWARD_ARGS+=("$1")
                    shift
                    ;;
            esac
        done
        exec podman run --rm "${GPU_ARGS[@]}" "$IMAGE" \
            python /workspace/tools/trellis/batch_generate.py "${FORWARD_ARGS[@]}"
        ;;

    demo)
        exec podman run --rm -it -p 127.0.0.1:7860:7860 "${GPU_ARGS[@]}" \
            -e GRADIO_SERVER_NAME=0.0.0.0 \
            -e GRADIO_SERVER_PORT=7860 \
            "$IMAGE" python /opt/trellis/app.py
        ;;

    shell)
        exec podman run --rm -it "${GPU_ARGS[@]}" "$IMAGE" bash
        ;;

    -h|--help|help)
        usage
        ;;

    *)
        echo "Unknown command: $CMD" >&2
        usage
        exit 1
        ;;
esac
