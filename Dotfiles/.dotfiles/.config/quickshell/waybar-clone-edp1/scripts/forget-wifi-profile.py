#!/usr/bin/env python3
"""Delete all saved NetworkManager Wi-Fi profiles matching one exact SSID."""
import subprocess
import sys


def run(args):
    return subprocess.run(["nmcli", *args], capture_output=True, text=True, check=False)


def split_terse(line):
    fields, buf, escaped = [], [], False
    for ch in line:
        if escaped:
            buf.append(ch); escaped = False
        elif ch == "\\":
            escaped = True
        elif ch == ":":
            fields.append("".join(buf)); buf = []
        else:
            buf.append(ch)
    if escaped:
        buf.append("\\")
    fields.append("".join(buf))
    return fields


def main():
    if len(sys.argv) < 2 or not sys.argv[1]:
        print("No Wi-Fi network selected", file=sys.stderr)
        return 2
    target = sys.argv[1]
    listing = run(["--terse", "--escape", "yes", "--fields", "UUID,TYPE", "connection", "show"])
    if listing.returncode != 0:
        print(listing.stderr.strip() or "Could not list NetworkManager profiles", file=sys.stderr)
        return listing.returncode or 1
    matches = []
    for line in listing.stdout.splitlines():
        fields = split_terse(line)
        if len(fields) < 2 or fields[1] not in ("wifi", "802-11-wireless"):
            continue
        uuid = fields[0]
        result = run(["-g", "802-11-wireless.ssid", "connection", "show", "uuid", uuid])
        ssid = result.stdout.strip() if result.returncode == 0 else ""
        if ssid == target:
            matches.append(uuid)
    if not matches:
        print(f"No saved Wi-Fi profile found for: {target}", file=sys.stderr)
        return 1
    for uuid in matches:
        result = run(["connection", "delete", "uuid", uuid])
        if result.returncode != 0:
            print(result.stderr.strip() or f"Could not delete profile {uuid}", file=sys.stderr)
            return result.returncode or 1
    print(f"Removed {len(matches)} saved Wi-Fi profile(s).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
