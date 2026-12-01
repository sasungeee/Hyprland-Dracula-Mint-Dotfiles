#!/usr/bin/env python3
"""Return the currently active and available power-profiles-daemon profiles."""
import json
import os
from pathlib import Path
import re
import shutil
import subprocess


def run(args):
    try:
        result = subprocess.run(args, text=True, capture_output=True, timeout=3, check=False)
        return result.returncode, result.stdout.strip(), result.stderr.strip()
    except (OSError, subprocess.TimeoutExpired) as exc:
        return 127, "", str(exc)


if not shutil.which("powerprofilesctl"):
    print(json.dumps({"profile": "unavailable", "available": [], "error": "powerprofilesctl not found"}))
    raise SystemExit(0)

get_code, current, get_error = run(["powerprofilesctl", "get"])
list_code, listed, list_error = run(["powerprofilesctl", "list"])
profiles = []
for profile in ("power-saver", "balanced", "performance"):
    if re.search(r"(?im)^\s*(?:[*-]\s*)?" + re.escape(profile) + r"\b", listed):
        profiles.append(profile)
if not profiles:
    # Some releases print an inline list instead of one profile per line.
    profiles = [profile for profile in ("power-saver", "balanced", "performance")
                if re.search(r"\b" + re.escape(profile) + r"\b", listed, re.IGNORECASE)]
if not profiles and get_code == 0 and current in ("power-saver", "balanced", "performance"):
    profiles = [current]
if current == "power-saver":
    runtime = Path(os.environ.get("XDG_RUNTIME_DIR") or f"/run/user/{os.getuid()}")
    try:
        state = json.loads((runtime / "quickshell-max-saver" / "state.json").read_text())
        if state.get("active"):
            current = "max-saver"
    except (OSError, ValueError):
        pass
print(json.dumps({
    "profile": current if get_code == 0 and current else "unavailable",
    "available": profiles,
    "error": get_error or list_error,
}, separators=(",", ":")))
