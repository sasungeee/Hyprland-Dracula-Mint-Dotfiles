#!/usr/bin/env python3
"""Set the volume of one pactl sink-input by its current index."""
import subprocess
import sys


def main():
    if len(sys.argv) != 3:
        print("usage: set-sink-input-volume.py INDEX PERCENT", file=sys.stderr)
        return 2
    try:
        index = int(sys.argv[1])
        percent = max(0, min(150, int(round(float(sys.argv[2])))))
    except ValueError:
        print("invalid index or volume", file=sys.stderr)
        return 2
    try:
        result = subprocess.run(
            ["pactl", "set-sink-input-volume", str(index), f"{percent}%"],
            text=True, capture_output=True, timeout=5, check=False,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        print(str(exc), file=sys.stderr)
        return 1
    if result.returncode:
        print(result.stderr.strip() or result.stdout.strip() or "pactl failed", file=sys.stderr)
    return result.returncode


if __name__ == "__main__":
    raise SystemExit(main())
