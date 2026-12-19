#!/usr/bin/env bash
set -euo pipefail

# Checks required and optional prerequisites for netstorm-godot on Linux.

MISSING_REQUIRED=0

ok() {
    printf '  [OK]      %-14s %s\n' "$1" "$2"
}

warn() {
    printf '  [OPTIONAL] %-13s %s\n' "$1" "$2"
}

missing() {
    printf '  [MISSING] %-14s %s\n' "$1" "$2"
    MISSING_REQUIRED=1
}

check_godot() {
    local bin=""
    for candidate in godot godot4 godot-mono; do
        if command -v "$candidate" >/dev/null 2>&1; then
            bin="$candidate"
            break
        fi
    done

    if [[ -z "$bin" ]]; then
        missing "godot" "Install official Godot 4.8 .NET Linux zip (avoid Flatpak) and symlink to ~/.local/bin/godot"
        return
    fi

    local ver
    ver="$("$bin" --version 2>/dev/null | head -n 1 || true)"
    if [[ "$ver" == *"mono"* || "$ver" == *"dotnet"* ]]; then
        ok "godot" "$ver ($(command -v "$bin"))"
    else
        missing "godot" "Found '$ver' without .NET/mono support — install Godot 4.8 .NET build"
    fi
}

check_dotnet() {
    if ! command -v dotnet >/dev/null 2>&1; then
        missing "dotnet" "Install .NET 10 SDK (required by Godot 4.8 .NET): sudo dnf install dotnet-sdk-10.0"
        return
    fi

    local sdks
    sdks="$(dotnet --list-sdks 2>/dev/null || true)"
    if echo "$sdks" | grep -q '^10\.'; then
        local ver
        ver="$(echo "$sdks" | grep '^10\.' | tail -n 1 | awk '{print $1}')"
        ok "dotnet" "SDK $ver ($(command -v dotnet))"
    else
        missing "dotnet" "No .NET 10 SDK found (installed: $(dotnet --version 2>/dev/null || echo 'none')). Run: sudo dnf install dotnet-sdk-10.0"
    fi
}

check_blender() {
    if ! command -v blender >/dev/null 2>&1; then
        missing "blender" "Install native Blender (avoid Flatpak): sudo dnf install blender"
        return
    fi
    local ver
    ver="$(blender --version 2>/dev/null | head -n 1 || true)"
    ok "blender" "$ver ($(command -v blender))"
}

check_required_simple() {
    local cmd="$1"
    local hint="$2"
    if command -v "$cmd" >/dev/null 2>&1; then
        local ver
        ver="$("$cmd" --version 2>/dev/null | head -n 1 || true)"
        ok "$cmd" "$ver ($(command -v "$cmd"))"
    else
        missing "$cmd" "$hint"
    fi
}

check_optional_simple() {
    local cmd="$1"
    local hint="$2"
    if command -v "$cmd" >/dev/null 2>&1; then
        local ver
        ver="$("$cmd" --version 2>/dev/null | head -n 1 || true)"
        ok "$cmd" "${ver:-present} ($(command -v "$cmd"))"
    else
        warn "$cmd" "$hint"
    fi
}

echo "=== Required Tools ==="
check_godot
check_dotnet
check_blender
check_required_simple "git" "Install git: sudo dnf install git"
check_required_simple "gh" "Install GitHub CLI: https://cli.github.com/"

echo ""
echo "=== MCP & Asset Tooling ==="
check_optional_simple "node" "Install Node.js 20+ (needed for @coding-solo/godot-mcp via npx)"
check_optional_simple "npx" "Installed with npm/Node.js (needed for Godot MCP)"
check_optional_simple "uv" "Install uv (needed for mcp-for-blender via uvx)"
check_optional_simple "uvx" "Installed with uv (needed for Blender MCP)"
check_optional_simple "python3" "Install Python 3 for helper scripts"
check_optional_simple "magick" "Install ImageMagick for PBR/texture processing: sudo dnf install ImageMagick"
check_optional_simple "ffmpeg" "Install ffmpeg for media/capture utilities"
check_optional_simple "vulkaninfo" "Install vulkan-tools to inspect Vulkan driver support"
check_optional_simple "kwin_wayland" "Optional KDE Plasma 6 Wayland compositor (for kwin-mcp virtual sessions)"
check_optional_simple "kwin-mcp" "Optional KDE Wayland computer-use MCP server (see .agents/plugins/linux-computer-use/README.md)"
check_optional_simple "comfyui" "Optional local ComfyUI CUDA server (run ./scripts/setup-comfyui.sh)"
check_optional_simple "podman" "Optional rootless container runtime (used for containerized TRELLIS)"
check_optional_simple "trellis" "Optional containerized Microsoft TRELLIS 3D generator (run ./scripts/setup-trellis.sh)"

echo ""
if [[ "$MISSING_REQUIRED" -ne 0 ]]; then
    echo "Result: Missing required tool(s) listed above."
    exit 1
else
    echo "Result: All required tools are installed!"
fi
