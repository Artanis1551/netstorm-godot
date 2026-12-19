---
name: linux-desktop-automation
description: >-
  Drives Linux KDE Plasma 6 Wayland GUI applications via `kwin-mcp` (isolated
  virtual `kwin_wayland --virtual` sessions or live desktop attachment) for
  launching apps, injecting mouse/keyboard input, inspecting AT-SPI2 widget
  trees, reading app logs, and capturing screenshots. Use for interactive
  testing and visual verification of Godot 4, Blender, or other desktop GUIs.
---

# Linux Desktop Automation (`kwin-mcp`)

## Mode Selection & Safety

- **Default to Virtual Session Mode** (`session_start` → `launch_app` → interact/capture → `session_stop`) so automation runs inside an isolated `kwin_wayland --virtual` compositor without touching the user's live mouse, keyboard, or windows.
- **Use Live Session Mode** (`session_connect`) only when inspecting or controlling an already-running app on the user's desktop, and avoid destructive shortcuts or blind clicks.
- **Always call `session_stop`** when finished with a virtual session so background `kwin_wayland` processes do not linger.

## Godot & Blender Playtesting Workflow

1. **Start Session:** Call `session_start` (preferred) or `session_connect` if attaching to a live window.
2. **Launch App:** Call `launch_app` with `godot --path godot` (or `blender`).
3. **Wait & Focus:** Check `list_windows` and `focus_window` until the target window is ready. Monitor stdout/stderr via `read_app_log`.
4. **Interact:**
   - Use **AT-SPI2 accessibility tree queries** (`wait_for_element` / tree inspection) for standard Qt/GTK dialogs, menus, and form controls.
   - Use **screenshots + coordinate mouse/keyboard input** for Vulkan/OpenGL 3D viewports (Godot game window, Blender 3D viewport)—for example, testing *NetStorm* camera pan/zoom, `R` key bridge rotation, tile placement clicks, and HUD readability.
5. **Inspect & Verify:**
   - Visually inspect captured screenshots (compare silhouettes, lighting, contrast, and grid snapping against `docs/reference/` when available).
   - Confirm `read_app_log` shows zero crashes, unhandled exceptions, or shader errors.
6. **Tear Down:** Call `session_stop` to close the virtual session cleanly.
