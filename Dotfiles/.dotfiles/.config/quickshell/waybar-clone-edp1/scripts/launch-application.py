#!/usr/bin/env python3
"""Launch an XDG desktop application according to its Desktop Entry metadata.

DBusActivatable entries use the session-bus activation path. Other entries
are started directly from their Exec command with Desktop Entry field codes
expanded before execution.
"""
import configparser
import os
import shlex
import shutil
import subprocess
import sys
from pathlib import Path

FIELD_REPLACEMENTS = {"%c": None, "%k": None, "%%": "%"}
FILE_CODES = {"%f", "%F", "%u", "%U"}


def desktop_entry(path: Path):
    parser = configparser.ConfigParser(interpolation=None, strict=False, delimiters=("=" ,))
    parser.optionxform = str
    with path.open("r", encoding="utf-8", errors="replace") as handle:
        parser.read_file(handle)
    if "Desktop Entry" not in parser:
        raise ValueError("Desktop file has no [Desktop Entry] section")
    entry = parser["Desktop Entry"]
    if entry.get("Type", "Application").strip() != "Application":
        raise ValueError("Selected entry is not an application")
    return entry


def expand_exec(exec_line: str, name: str, icon: str, desktop_path: str):
    raw = shlex.split(exec_line, posix=True)
    argv = []
    for token in raw:
        if token == "%i":
            if icon:
                argv.extend(["--icon", icon])
            continue
        if token in FILE_CODES:
            # No files/URLs are being passed from the launcher.
            continue
        out = ""
        i = 0
        while i < len(token):
            if token[i] != "%" or i + 1 >= len(token):
                out += token[i]
                i += 1
                continue
            code = token[i:i + 2]
            if code == "%c":
                out += name
            elif code == "%k":
                out += desktop_path
            elif code == "%%":
                out += "%"
            elif code in FILE_CODES:
                # Field codes for file arguments are omitted when no files
                # were supplied to the launcher.
                pass
            else:
                # Unknown field codes are ignored rather than passed literally.
                pass
            i += 2
        if out:
            argv.append(out)
    return argv


def terminal_prefix(env):
    configured = env.get("TERMINAL", "").strip()
    candidates = [configured, "kitty", "konsole", "foot", "alacritty", "xterm"]
    for candidate in candidates:
        if not candidate:
            continue
        parts = shlex.split(candidate)
        if parts and (Path(parts[0]).is_file() or shutil.which(parts[0])):
            return parts + ["-e"]
    raise RuntimeError("The application requires a terminal, but no terminal emulator was found")


def main():
    if len(sys.argv) != 2:
        raise SystemExit("usage: launch-application.py /path/to/application.desktop")
    path = Path(sys.argv[1]).expanduser().resolve()
    entry = desktop_entry(path)
    name = entry.get("Name", path.stem).strip()
    icon = entry.get("Icon", "").strip()
    env = os.environ.copy()
    working_dir = entry.get("Path", "").strip()
    cwd = working_dir if working_dir and Path(working_dir).is_dir() else str(Path.home())

    # The Desktop Entry specification requires D-Bus activation when this
    # flag is set. This is important for applications (including KDE apps)
    # whose normal launcher uses their session-bus service rather than Exec.
    dbus_activatable = entry.get("DBusActivatable", "false").strip().lower() == "true"
    gio = shutil.which("gio")
    if dbus_activatable and gio:
        argv = [gio, "launch", str(path)]
    else:
        exec_line = entry.get("Exec", "").strip()
        if not exec_line:
            raise ValueError("Desktop entry has no Exec command and D-Bus activation is unavailable")
        argv = expand_exec(exec_line, name, icon, str(path))
        if not argv:
            raise ValueError("Could not build an executable command from the desktop entry")
        if entry.get("Terminal", "false").strip().lower() == "true":
            argv = terminal_prefix(env) + argv

    log_dir = Path(os.environ.get("XDG_CACHE_HOME", Path.home() / ".cache"))
    log_dir.mkdir(parents=True, exist_ok=True)
    log_path = log_dir / "quickshell-launcher.log"
    with log_path.open("a", encoding="utf-8") as log:
        log.write(f"\n[{name}] {argv!r}\n")
        subprocess.Popen(
            argv,
            cwd=cwd,
            env=env,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=log,
            start_new_session=True,
            close_fds=True,
        )


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print(f"Application launch failed: {exc}", file=sys.stderr)
        sys.exit(1)
