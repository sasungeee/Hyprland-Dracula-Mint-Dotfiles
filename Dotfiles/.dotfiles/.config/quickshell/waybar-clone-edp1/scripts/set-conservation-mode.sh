#!/usr/bin/env bash
set -euo pipefail
value="${1:-}"
file=/sys/bus/platform/devices/VPC2004:00/conservation_mode
if [[ "$value" != "0" && "$value" != "1" ]]; then
    echo "Invalid conservation mode (expected 0 or 1)" >&2
    exit 2
fi
if [[ ! -e "$file" ]]; then
    echo "Conservation mode sysfs entry was not found: $file" >&2
    exit 1
fi
if command -v pkexec >/dev/null 2>&1; then
    if printf '%s\n' "$value" | pkexec /usr/bin/tee "$file" >/dev/null; then
        cat "$file"
        exit 0
    fi
fi
# A non-interactive sudo fallback is useful on systems with an exact NOPASSWD
# rule configured for tee; never launch sudo in a way that can hang Quickshell.
if command -v sudo >/dev/null 2>&1 && sudo -n true >/dev/null 2>&1; then
    printf '%s\n' "$value" | sudo -n /usr/bin/tee "$file" >/dev/null
    cat "$file"
    exit 0
fi
echo "Could not change conservation mode. Install/use a polkit authentication agent for pkexec, or configure a narrowly scoped sudo rule." >&2
exit 1
