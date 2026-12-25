"""One locally designated, already provisioned portable Eden test installation."""

import json
import os
import re
import shutil
import subprocess
from contextlib import contextmanager
from pathlib import Path

TITLE = "01006A800016E000"
BUILD = Path(__file__).resolve().parents[1] / "recorder/build/frame_map.nro"
FLAGS = {
    "absolute-calls.on",
    "collision-map.on",
    "contact-history.on",
    "frame-map.on",
    "joint-poses.on",
    "shape-tests.on",
}
FILES = ("eden", "game", "test_nand")


def location():
    return Path(os.environ["LOCALAPPDATA"]) / "SmashRL/eden.json"


def save(paths):
    path = location()
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("x", encoding="utf8") as f:
        json.dump(dict(zip(FILES, map(str, paths), strict=True)), f, indent=2)


def load():
    path = location()
    if not path.is_file():
        raise ValueError("No dedicated profile saved. See docs/setup.md")
    data = json.loads(path.read_text(encoding="utf8"))
    if (
        not isinstance(data, dict)
        or set(data) != set(FILES)
        or not all(isinstance(p, str) and Path(p).is_absolute() for p in data.values())
    ):
        raise ValueError("Invalid local profile paths")
    return tuple(Path(data[k]) for k in FILES)


def plugin_dir(user):
    return user / f"sdmc/atmosphere/contents/{TITLE}/romfs/skyline/plugins"


def plan(user, nand):
    """Build a reversible edit list without changing the profile."""
    user = user.resolve()
    nand = nand.resolve()
    root = user / "sdmc/libultimate"
    plugins = plugin_dir(user)
    cfg = user / "config/qt-config.ini"
    speed = user / f"config/custom/{TITLE}.ini"
    plugin = plugins / "frame_map.nro"
    if (
        not all((nand / k).is_dir() for k in ("system", "user"))
        or nand.is_relative_to(user)
        or user.is_relative_to(nand)
    ):
        raise ValueError(
            "Choose an existing separate test NAND outside the portable profile"
        )
    if not all(
        (plugins / k).is_file()
        for k in ("liblibultimate_plugin.nro", "libnn_hid_hook.nro")
    ):
        raise ValueError("Missing controller bridge or HID hook. See docs/setup.md")
    if not BUILD.is_file() or BUILD.read_bytes()[16:20] != b"NRO0":
        raise ValueError(
            "Build the recorder first with python recorder/build.py --fetch"
        )
    if shutil.disk_usage(user).free < 2**30:
        raise ValueError("Keep at least 1 GiB free for the journal")
    flags = set()
    for p in root.glob("*.on"):
        if p.name == "continuous-journal.on":
            continue
        if p.name not in FLAGS or p.stat().st_size:
            raise ValueError("Unsupported or nonempty recorder flag: " + p.name)
        flags.add(p)
    pad = root / "control_state_0.json"
    for p in [cfg, speed, plugin, pad, *flags]:
        if p.resolve() != p or (
            p.exists() and (not p.is_file() or p.stat().st_nlink != 1)
        ):
            raise ValueError("Expected a regular local profile file: " + p.name)
    raw = cfg.read_bytes()
    source = (user / "nand").as_posix().encode()
    if (
        raw.splitlines().count(b"nand_directory=" + source) != 1
        or b"nand_directory\\default=false" not in raw.splitlines()
        or raw.count(source) != 1
    ):
        raise ValueError(
            "Expected an explicit portable user/nand path in qt-config.ini"
        )
    if (
        b"speed_limit=100" not in raw.splitlines()
        or b"use_speed_limit=true" not in raw.splitlines()
    ):
        raise ValueError("Set global speed to 100% with speed limiting on")
    updates = {
        cfg: raw.replace(source, nand.as_posix().encode()),
        plugin: BUILD.read_bytes(),
        pad: pad.read_bytes() if pad.exists() else None,
    }
    if speed.exists():
        custom = speed.read_bytes()
        if b"use_speed_limit=false" in custom.splitlines():
            raise ValueError("Enable speed limiting for Ultimate")
        updates[speed] = re.sub(
            rb"(?m)^speed_limit=\d+(?=\r?$)", b"speed_limit=100", custom
        )
    updates.update(dict.fromkeys(flags))
    return updates


def replace(path, data):
    if data is None:
        path.unlink(missing_ok=True)
    elif not path.exists() or path.read_bytes() != data:
        path.write_bytes(data)


@contextmanager
def temporary(user, updates):
    # Keep a recoverable copy until all files are restored. No game or save data.
    backup = user / "smash-rl-restore"
    backup.mkdir()
    originals = {}
    for path in updates:
        original = backup / path.relative_to(user)
        if path.exists():
            original.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(path, original)
            originals[path] = original
        else:
            originals[path] = None
    try:
        for path, data in updates.items():
            replace(path, data)
        yield
    finally:
        failures = []
        for path, original in originals.items():
            try:
                if original is None:
                    path.unlink(missing_ok=True)
                else:
                    shutil.copy2(original, path)
                    if path.read_bytes() != original.read_bytes():
                        failures.append(path.name)
            except OSError:
                failures.append(path.name)
        if failures:
            raise RuntimeError(
                "Backup retained. Check restoration for " + ", ".join(failures)
            )
        for original in originals.values():
            if original:
                original.unlink()
        for folder in sorted(
            backup.rglob("*"), key=lambda p: len(p.parts), reverse=True
        ):
            if folder.is_dir():
                folder.rmdir()
        backup.rmdir()
        print("Temporary profile restored", flush=True)


def close_owned(child):
    """Request normal shutdown of just our window before restoring its profile."""
    if child.poll() is not None:
        return
    import ctypes
    from ctypes import wintypes as w

    api = ctypes.windll.user32

    @ctypes.WINFUNCTYPE(w.BOOL, w.HWND, w.LPARAM)
    def visit(hwnd, _):
        owner = w.DWORD()
        api.GetWindowThreadProcessId(w.HWND(hwnd), ctypes.byref(owner))
        if owner.value == child.pid and api.IsWindowVisible(w.HWND(hwnd)):
            title = ctypes.create_unicode_buffer(512)
            api.GetWindowTextW(w.HWND(hwnd), title, len(title))
            if title.value.startswith("Eden |"):
                api.PostMessageW(w.HWND(hwnd), 0x10, 0, 0)
                return False
        return True

    api.EnumWindows(visit, 0)
    while child.poll() is None:
        try:
            child.wait(timeout=12)
        except (subprocess.TimeoutExpired, KeyboardInterrupt):
            print(
                "Close the launched Eden window to finish restoring the test profile.",
                flush=True,
            )
