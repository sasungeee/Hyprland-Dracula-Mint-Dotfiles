#!/usr/bin/env bash
set -u
file=/sys/bus/platform/devices/VPC2004:00/conservation_mode
if [[ -r "$file" ]]; then
    value=$(cat "$file" 2>/dev/null || true)
    [[ "$value" == "0" || "$value" == "1" ]] && printf '%s\n' "$value" || printf 'unavailable\n'
else
    printf 'unavailable\n'
fi
