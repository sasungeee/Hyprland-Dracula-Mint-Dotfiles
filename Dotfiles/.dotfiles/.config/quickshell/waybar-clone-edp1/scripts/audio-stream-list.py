#!/usr/bin/env python3
"""List all active PulseAudio-compatible playback streams as JSON."""
import json
import re
import subprocess


def run(args):
    try:
        result = subprocess.run(args, text=True, capture_output=True, timeout=4, check=False)
        return result.returncode, result.stdout.strip()
    except (OSError, subprocess.TimeoutExpired):
        return 127, ""


def properties(item):
    value = item.get("properties", item.get("Properties", {}))
    if isinstance(value, list):
        merged = {}
        for entry in value:
            if isinstance(entry, dict):
                merged.update(entry)
        value = merged
    return value if isinstance(value, dict) else {}


def volume_percent(item):
    volume = item.get("volume", item.get("Volume", {}))
    values = []
    if isinstance(volume, dict):
        for channel in volume.values():
            if isinstance(channel, dict):
                raw = channel.get("value_percent", channel.get("value-percent", ""))
                if raw:
                    match = re.search(r"([0-9]+(?:\.[0-9]+)?)", str(raw))
                    if match:
                        values.append(float(match.group(1)))
                elif isinstance(channel.get("value"), (int, float)):
                    values.append(float(channel["value"]) * 100.0 / 65536.0)
    if values:
        return max(0, min(150, round(sum(values) / len(values))))
    return 100


def main():
    code, output = run(["pactl", "--format=json", "list", "sink-inputs"])
    if code != 0:
        code, output = run(["pactl", "-f", "json", "list", "sink-inputs"])
    try:
        items = json.loads(output) if code == 0 and output else []
    except json.JSONDecodeError:
        items = []

    streams = []
    for item in items if isinstance(items, list) else []:
        if not isinstance(item, dict):
            continue
        props = properties(item)
        index = item.get("index", item.get("Index"))
        if index is None:
            continue
        app = str(props.get("application.name") or "").strip()
        binary = str(props.get("application.process.binary") or "").strip()
        app_id = str(props.get("application.id") or "").strip()
        media = str(props.get("media.name") or props.get("media.title") or "").strip()
        node_name = str(props.get("node.name") or "").strip()
        name = app or binary or app_id or media or node_name or f"Application {index}"
        if "telegram" in " ".join((app, binary, app_id, node_name)).lower():
            name = "Telegram"
        streams.append({
            "index": int(index),
            "name": name,
            "volume": volume_percent(item),
            "muted": bool(item.get("mute", item.get("Mute", False))),
        })

    # Stable order, with applications named by the server rather than node IDs.
    streams.sort(key=lambda stream: (stream["name"].lower(), stream["index"]))
    print(json.dumps(streams, ensure_ascii=False, separators=(",", ":")))


if __name__ == "__main__":
    main()
