"""Launch one offline Counterplay Mario vs level 9 Bowser stock on Windows."""

import argparse
import json
import os
import subprocess
import time
from contextlib import closing
from pathlib import Path

from .__main__ import drive, save_frames
from .controller import Controller
from .journal import capture, current, match
from .menu import Menu


def check(root):
    if not (root / "continuous-journal.on").is_file():
        raise ValueError("Configure the recorder first. See docs/setup.md")
    if any((root / k).exists() for k in ("frame-map.on", "incremental.on")) or any(
        root.glob("control_state_*.ok.json")
    ):
        raise ValueError("Busy profile or pending input. Use an idle test profile.")
    for path in root.glob("control_state_*.json"):
        if json.loads(path.read_bytes()).get("hold"):
            raise ValueError("Existing held input")


def fresh(child, root, old):
    end = time.monotonic() + 90
    while time.monotonic() < end and child.poll() is None:
        try:
            path = current(root)
            if path != old and path.is_file():
                return path
        except (OSError, ValueError):
            pass
        time.sleep(0.2)
    raise RuntimeError(
        "No new recording session. Check the game, recorder and profile."
    )


def checked(rows, guard):
    for i, row in enumerate(rows):
        if i % 30 == 0:
            guard()
        if not i:
            if list(row["stocks"]) != [1, 1] or [p["kind"] for p in row["players"]] != [
                0,
                15,
            ]:
                raise ValueError("Expected P1 Mario and P2 Bowser, one stock")
            print("Playing Mario vs Bowser", flush=True)
        yield row


def play(child, root, old, record, seed):
    from .counterplay import Counterplay
    from .eden_window import MenuScreen

    path = fresh(child, root, old)

    def guard():
        if child.poll() is not None or current(root) != path:
            raise RuntimeError("Eden session changed")

    player = Counterplay(1, seed)
    ctrl = Controller(root, 1, timeout=12)
    menu = Menu(MenuScreen(child.pid), ctrl, guard)
    print("New recorder session found", flush=True)
    try:
        menu.reach_roster()
        menu.configure()
        with capture(root) as stream:
            menu.pulse("PLUS")
            rows = checked(match(stream, observe=player.observe), guard)
            with closing(save_frames(rows, record) if record else rows) as source:
                drive(source, player, ctrl)
        print("P1 release acknowledged")
    finally:
        ctrl.release()


def ensure_idle():
    if (
        b"eden.exe"
        in subprocess.check_output(
            ["tasklist", "/FI", "IMAGENAME eq eden.exe", "/NH"]
        ).lower()
    ):
        raise ValueError("Close Eden before starting a dedicated session")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--eden", type=Path, default=os.getenv("SMASH_EDEN"))
    parser.add_argument("--game", type=Path, default=os.getenv("SMASH_GAME"))
    parser.add_argument(
        "--root", type=Path, help="Dedicated portable Eden user/sdmc/libultimate"
    )
    parser.add_argument("--record", type=Path)
    parser.add_argument("--seed", type=int, default=7)
    parser.add_argument(
        "--check", action="store_true", help="Check paths and idle state only"
    )
    a = parser.parse_args()
    if os.name != "nt":
        parser.error("Automated launch requires Windows")
    if not a.eden or not a.game:
        parser.error(
            "Set SMASH_EDEN and SMASH_GAME or supply --eden and --game. See docs/setup.md"
        )
    exe, game = a.eden.resolve(), a.game.resolve()
    root = (a.root or exe.parent / "user/sdmc/libultimate").resolve()
    if (
        exe.name.lower() != "eden.exe"
        or not exe.is_file()
        or not game.is_file()
        or game.suffix.lower() not in (".xci", ".nsp")
    ):
        parser.error("Point to eden.exe and your own playable game file")
    if root != (exe.parent / "user/sdmc/libultimate").resolve():
        parser.error("Use the matching portable Eden profile")
    if a.record and a.record.exists():
        parser.error("Use a new recording path")
    check(root)
    lock = root / "smash-rl-launch.lock"
    if lock.exists():
        parser.error("Launcher lock exists. See docs/setup.md")
    ensure_idle()
    if a.check:
        print("Paths and idle state checked. No game launched.")
        return
    try:
        old = current(root)
    except (OSError, ValueError):
        old = None
    # Exclusive creation prevents two launchers from racing the process check.
    with lock.open("x"):
        pass
    try:
        check(root)
        ensure_idle()
        child = subprocess.Popen([str(exe), str(game)], cwd=exe.parent)
        play(child, root, old, a.record, a.seed)
    finally:
        lock.unlink(missing_ok=True)


if __name__ == "__main__":
    try:
        main()
    except (OSError, RuntimeError, ValueError) as exc:
        raise SystemExit(
            f"Stopped. {exc} Check the Eden window and close the game before retrying."
        ) from None
