#!/usr/bin/env python3
"""Emit saved Wi-Fi profile metadata for Quickshell without exposing secrets."""
import json
import subprocess
import sys
from typing import List


def nmcli(args: List[str]) -> str:
    result = subprocess.run(["nmcli", *args], capture_output=True, text=True, check=False)
    if result.returncode != 0:
        return ""
    return result.stdout.strip()


def split_terse(line: str) -> list[str]:
    fields: list[str] = []
    buf: list[str] = []
    escaped = False
    for ch in line:
        if escaped:
            buf.append(ch)
            escaped = False
        elif ch == "\\":
            escaped = True
        elif ch == ":":
            fields.append("".join(buf))
            buf = []
        else:
            buf.append(ch)
    if escaped:
        buf.append("\\")
    fields.append("".join(buf))
    return fields


def scalar(value: str) -> str:
    value = (value or "").strip()
    if value in ("--", "<hidden>", "(unknown)", "unknown", "n/a"):
        return ""
    return value


def main() -> int:
    listing = nmcli(["--terse", "--escape", "yes", "--fields", "UUID,NAME,TYPE", "connection", "show"])
    profiles = []
    for line in listing.splitlines():
        fields = split_terse(line)
        if len(fields) < 3:
            continue
        uuid, name, connection_type = fields[:3]
        if connection_type not in ("wifi", "802-11-wireless") or not uuid:
            continue
        ssid = scalar(nmcli(["-g", "802-11-wireless.ssid", "connection", "show", "uuid", uuid]))
        if not ssid:
            continue

        key_mgmt = scalar(nmcli(["-g", "802-11-wireless-security.key-mgmt", "connection", "show", "uuid", uuid]))
        flags_text = scalar(nmcli(["-g", "802-11-wireless-security.psk-flags", "connection", "show", "uuid", uuid]))
        try:
            flags = int(flags_text or "0", 10)
        except ValueError:
            flags = 0

        # Try to inspect the PSK without returning it from this helper.
        # A secret-agent-owned PSK is also considered saved unless NM explicitly marks it NOT_SAVED.
        psk = scalar(nmcli(["--show-secrets", "-g", "802-11-wireless-security.psk", "connection", "show", "uuid", uuid]))
        has_inline_psk = bool(psk and psk not in ("********", "*****", "(hidden)"))
        agent_managed_psk = bool(flags & 1) and not bool(flags & 2)
        password_saved = (has_inline_psk or agent_managed_psk) and not bool(flags & 2)

        profiles.append({
            "uuid": uuid,
            "name": name or uuid,
            "ssid": ssid,
            "secured": bool(key_mgmt),
            "passwordSaved": password_saved,
        })
    # Credential values are deliberately omitted from this output.
    print(json.dumps(profiles, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
