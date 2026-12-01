#!/usr/bin/env python3
"""Switch the system profile and manage the extra settings used by Max Saver."""

import fcntl
import json
import os
from pathlib import Path
import re
import subprocess
import sys


PROFILES = ("max-saver", "power-saver", "balanced", "performance")
RUNTIME = Path(os.environ.get("XDG_RUNTIME_DIR") or f"/run/user/{os.getuid()}")
STATE_DIR = RUNTIME / "quickshell-max-saver"
STATE_PATH = STATE_DIR / "state.json"
PANEL = "eDP-1"
HARDWARE_ERRORS = (OSError, subprocess.SubprocessError, ValueError, KeyError)


def run(*command):
    result = subprocess.run(command, capture_output=True, text=True, timeout=3)
    if result.returncode:
        raise OSError(result.stderr.strip() or result.stdout.strip() or command[0])
    return result.stdout.strip()


def load_state():
    try:
        return json.loads(STATE_PATH.read_text())
    except FileNotFoundError:
        return {"active": False, "changes": {}}


def save_state(state):
    temporary = STATE_PATH.with_suffix(".tmp")
    temporary.write_text(json.dumps(state))
    temporary.replace(STATE_PATH)


def panel_value():
    monitors = json.loads(run("hyprctl", "-j", "monitors"))
    return next((monitor for monitor in monitors if monitor["name"] == PANEL), None)


def current_mode(monitor):
    return f'{monitor["width"]}x{monitor["height"]}@{monitor["refreshRate"]:.2f}Hz'


def set_mode(monitor, mode):
    if not re.fullmatch(r"\d+x\d+@\d+(\.\d+)?Hz", mode):
        raise ValueError(mode)
    position = f'{int(monitor["x"])}x{int(monitor["y"])}'
    scale = float(monitor["scale"])
    transform = int(monitor.get("transform", 0))
    code = (
        f'hl.monitor({{ output = "{PANEL}", mode = "{mode[:-2]}", '
        f'position = "{position}", scale = "{scale}", transform = {transform} }})'
    )
    eval_hyprland(code)


def eval_hyprland(code):
    reply = run("hyprctl", "eval", code)
    if reply not in ("", "ok"):
        raise OSError(reply)


def read_effect(option):
    return json.loads(run("hyprctl", "-j", "getoption", option))["bool"]


def set_effect(option, enabled):
    value = "true" if enabled else "false"
    eval_hyprland(f'hl.config({{ ["{option}"] = {value} }})')


def read_brightness(device_class, device):
    return int(run("brightnessctl", "-c", device_class, "-d", device, "get"))


def set_brightness(device_class, device, value):
    run("brightnessctl", "-q", "-c", device_class, "-d", device, "-n", "0", "set", str(value))


BACKLIGHTS = {
    "яркость экрана": ("backlight", "intel_backlight"),
    "подсветка клавиатуры": ("leds", "platform::kbd_backlight"),
}
SCREEN_BRIGHTNESS = "яркость экрана"
SCREEN_BRIGHTNESS_LIMIT = 20
EFFECTS = {
    "анимации": "animations.enabled",
    "размытие": "decoration.blur.enabled",
}
REFRESH = "частота экрана"


def apply_change(state, name, before, after, write):
    if before == after:
        return
    # Persist the original value before writing hardware so interrupted switches
    # can still be recovered from either bar.
    state["changes"][name] = {"before": before, "after": after}
    save_state(state)
    write(after)


def limit_screen_brightness(state):
    device = BACKLIGHTS[SCREEN_BRIGHTNESS]
    current = read_brightness(*device)
    maximum = int(run("brightnessctl", "-c", device[0], "-d", device[1], "max"))
    target = max(1, maximum * SCREEN_BRIGHTNESS_LIMIT // 100)
    saved = state["changes"].get(SCREEN_BRIGHTNESS)
    if current <= target or (saved and current != saved["after"]):
        return
    original = saved["before"] if saved else current
    try:
        apply_change(state, SCREEN_BRIGHTNESS, original, target, lambda value: set_brightness(*device, value))
    except HARDWARE_ERRORS:
        # A failed upgrade must retain the original setting and the last cap.
        if saved and read_brightness(*device) == current:
            state["changes"][SCREEN_BRIGHTNESS] = saved
            save_state(state)
        raise


def activate(state):
    warnings = []
    try:
        limit_screen_brightness(state)
    except HARDWARE_ERRORS:
        warnings.append(SCREEN_BRIGHTNESS)

    keyboard = "подсветка клавиатуры"
    device = BACKLIGHTS[keyboard]
    try:
        apply_change(state, keyboard, read_brightness(*device), 0, lambda value: set_brightness(*device, value))
    except HARDWARE_ERRORS:
        warnings.append(keyboard)

    for name, option in EFFECTS.items():
        try:
            apply_change(state, name, read_effect(option), False, lambda value: set_effect(option, value))
        except HARDWARE_ERRORS:
            warnings.append(name)

    try:
        monitor = panel_value()
        if monitor:
            original = current_mode(monitor)
            lower = next(
                (mode for mode in monitor.get("availableModes", ())
                 if re.fullmatch(r"1920x1200@48(?:\.\d+)?Hz", mode)),
                None,
            )
            if original.startswith("1920x1200@60."):
                if lower:
                    rate = float(lower.split("@", 1)[1][:-2])
                    target = f"1920x1200@{rate:.2f}Hz"
                    apply_change(state, REFRESH, original, target, lambda mode: set_mode(monitor, mode))
                else:
                    warnings.append(REFRESH)
    except HARDWARE_ERRORS:
        warnings.append(REFRESH)

    state["active"] = True
    save_state(state)
    return warnings


def restore(state):
    warnings = []
    for name, change in state["changes"].copy().items():
        try:
            before, after = change["before"], change["after"]
            if name in BACKLIGHTS:
                device = BACKLIGHTS[name]
                if read_brightness(*device) == after:
                    set_brightness(*device, before)
            elif name in EFFECTS:
                option = EFFECTS[name]
                if state.get("hyprland") == os.environ.get("HYPRLAND_INSTANCE_SIGNATURE"):
                    if read_effect(option) == after:
                        set_effect(option, before)
            elif name == REFRESH and state.get("hyprland") == os.environ.get("HYPRLAND_INSTANCE_SIGNATURE"):
                monitor = panel_value()
                if monitor is None:
                    warnings.append(name)
                    continue
                if current_mode(monitor) == after:
                    set_mode(monitor, before)
            del state["changes"][name]
        except HARDWARE_ERRORS:
            warnings.append(name)
    state["active"] = False
    if state["changes"]:
        save_state(state)
    else:
        STATE_PATH.unlink(missing_ok=True)
    return warnings


def switch(profile):
    STATE_DIR.mkdir(mode=0o700, exist_ok=True)
    with (STATE_DIR / "lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        state = load_state()
        use_max = profile == "max-saver"
        run("powerprofilesctl", "set", "power-saver" if use_max else profile)
        if use_max and state["active"]:
            try:
                limit_screen_brightness(state)
            except HARDWARE_ERRORS:
                print(f"Не удалось изменить: {SCREEN_BRIGHTNESS}", file=sys.stderr)
            return
        warnings = restore(state) if state["changes"] or state["active"] else []
        if use_max and not warnings:
            state["hyprland"] = os.environ.get("HYPRLAND_INSTANCE_SIGNATURE")
            warnings = activate(state)
            if warnings:
                print("Не удалось изменить: " + ", ".join(warnings), file=sys.stderr)
        elif warnings:
            print("Не удалось восстановить: " + ", ".join(warnings), file=sys.stderr)
            if use_max:
                raise SystemExit(1)


if __name__ == "__main__":
    if len(sys.argv) != 2 or sys.argv[1] not in PROFILES:
        raise SystemExit("Usage: max-saver.py {max-saver|power-saver|balanced|performance}")
    try:
        switch(sys.argv[1])
    except HARDWARE_ERRORS as error:
        raise SystemExit(str(error))
