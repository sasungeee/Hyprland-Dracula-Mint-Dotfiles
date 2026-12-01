#!/usr/bin/env bash
# If pwvucontrol is open, close it and exit 42. Otherwise exit 0 so Quickshell
# opens/toggles its own in-bar audio panel.
set -u
app_id="com.saivert.pwvucontrol"

# Flatpak doesn't always expose a process name that pgrep can reliably match.
if command -v flatpak >/dev/null 2>&1; then
    if flatpak ps --columns=application 2>/dev/null | grep -Fxq "$app_id"; then
        flatpak kill "$app_id" >/dev/null 2>&1 || true
        exit 42
    fi
fi

# Also support native/package installs, or wrapper processes started from a desktop entry.
pids="$( { pgrep -x 'pwvucontrol' 2>/dev/null || true; pgrep -f 'com\.saivert\.pwvucontrol' 2>/dev/null || true; } | sort -un )"
self_pid="$$"
parent_pid="$PPID"
found=0

while IFS= read -r pid; do
    [[ -z "$pid" ]] && continue
    [[ "$pid" == "$self_pid" || "$pid" == "$parent_pid" ]] && continue
    # Verify the match still exists before signalling it.
    kill -0 "$pid" 2>/dev/null || continue
    if kill -TERM "$pid" 2>/dev/null; then
        found=1
    fi
done <<< "$pids"

if [[ "$found" -eq 1 ]]; then
    # Give the GUI a short opportunity to exit cleanly; only force it if needed.
    for _ in {1..8}; do
        still_running=0
        while IFS= read -r pid; do
            [[ -z "$pid" ]] && continue
            if kill -0 "$pid" 2>/dev/null; then
                still_running=1
            fi
        done <<< "$pids"
        [[ "$still_running" -eq 0 ]] && break
        sleep 0.05
    done
    while IFS= read -r pid; do
        [[ -z "$pid" ]] && continue
        kill -KILL "$pid" 2>/dev/null || true
    done <<< "$pids"
    exit 42
fi
exit 0
