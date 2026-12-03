#!/bin/bash
exec python3 - <<'PY'
import json
import re
import signal
import subprocess
import sys
import tempfile
import time
from datetime import datetime
from pathlib import Path


def crop_ppm(source, destination, geometry, origin, scale):
    match = re.fullmatch(r"(-?\d+),(-?\d+) (\d+)x(\d+)", geometry)
    if match is None:
        raise ValueError(f"Invalid selection geometry: {geometry}")
    x, y, width, height = map(int, match.groups())
    left, top = x - origin[0], y - origin[1]

    with source.open("rb") as frame:
        # Grim writes a three-line P6 header followed by packed RGB rows.
        if frame.readline().strip() != b"P6":
            raise ValueError("Grim did not produce a P6 image")
        frame_width, frame_height = map(int, frame.readline().split())
        if frame.readline().strip() != b"255":
            raise ValueError("Grim did not produce an 8-bit RGB image")

        if left < 0 or top < 0:
            raise ValueError("Selection starts outside the captured desktop")
        right = min(frame_width, int((left + width) * scale))
        bottom = min(frame_height, int((top + height) * scale))
        left, top = int(left * scale), int(top * scale)
        cropped_width, cropped_height = right - left, bottom - top
        if cropped_width <= 0 or cropped_height <= 0:
            raise ValueError("Selection is outside the captured desktop")

        first_pixel = frame.tell()
        row_bytes = cropped_width * 3
        with destination.open("wb") as image:
            image.write(f"P6\n{cropped_width} {cropped_height}\n255\n".encode("ascii"))
            for row in range(top, bottom):
                frame.seek(first_pixel + (row * frame_width + left) * 3)
                data = frame.read(row_bytes)
                if len(data) != row_bytes:
                    raise ValueError("Incomplete screenshot data")
                image.write(data)


def main():
    monitors = json.loads(subprocess.check_output(["hyprctl", "-j", "monitors"]))
    if not monitors:
        raise ValueError("Hyprland reported no active monitors")
    origin = (min(monitor["x"] for monitor in monitors),
              min(monitor["y"] for monitor in monitors))
    scale = max(monitor["scale"] for monitor in monitors)
    with tempfile.TemporaryDirectory(prefix="screenshot-") as temp_dir:
        desktop = Path(temp_dir) / "desktop.ppm"
        selection = Path(temp_dir) / "selection.ppm"
        subprocess.run(["grim", "-s", str(scale), "-t", "ppm", desktop], check=True)

        picker = subprocess.Popen(["hyprpicker", "-r", "-z"])
        try:
            time.sleep(0.15)
            if picker.poll() is not None:
                raise ValueError("hyprpicker stopped before selection")
            result = subprocess.run(["slurp"], capture_output=True, text=True)
        finally:
            picker.terminate()
            picker.wait()
        if result.returncode != 0 or not result.stdout.strip():
            return

        crop_ppm(desktop, selection, result.stdout.strip(), origin, scale)
        screenshot_dir = Path.home() / "Screenshots"
        screenshot_dir.mkdir(exist_ok=True)
        filename = screenshot_dir / datetime.now().strftime("satty-%Y%m%d-%H%M%S.png")
        subprocess.run(["satty", "--filename", selection, "--fullscreen",
                        "--output-filename", filename], check=True)


def stop(_signal, _frame):
    raise SystemExit(143)


signal.signal(signal.SIGTERM, stop)
try:
    main()
except (OSError, ValueError, subprocess.CalledProcessError) as error:
    sys.exit(f"Screenshot: {error}")
PY
