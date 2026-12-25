"""Launch one offline Counterplay Mario vs level 9 Bowser stock on Windows."""

import argparse
import json
import os
import subprocess
import time
from contextlib import closing, nullcontext
from pathlib import Path

from . import eden_profile as profile
from .__main__ import drive, save_frames
from .controller import Controller
from .journal import capture, current, match
from .menu import Menu


def check(root, temporary=False):
    if not (root / "continuous-journal.on").is_file():
        raise ValueError("Configure the recorder first. See docs/setup.md")
    if (
        (root / "incremental.on").exists()
        or (not temporary and (root / "frame-map.on").exists())
        or any(root.glob("control_state_*.ok.json"))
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
    parser.add_argument("--eden", type=Path)
    parser.add_argument("--game", type=Path)
    parser.add_argument(
        "--root", type=Path, help="Dedicated portable Eden user/sdmc/libultimate"
    )
    parser.add_argument("--record", type=Path)
    parser.add_argument("--seed", type=int, default=7)
    parser.add_argument(
        "--check", action="store_true", help="Check paths and idle state only"
    )
    group = parser.add_mutually_exclusive_group()
    group.add_argument(
        "--save-profile",
        action="store_true",
        help="Save dedicated local paths once and exit",
    )
    group.add_argument(
        "--profile",
        action="store_true",
        help="Use the local test profile, close Eden and restore settings",
    )
    parser.add_argument(
        "--test-nand",
        type=Path,
        help="Existing separate test storage for --save-profile",
    )
    a = parser.parse_args()
    if os.name != "nt":
        parser.error("Automated launch requires Windows")
    if a.profile:
        if any((a.eden, a.game, a.root, a.test_nand)):
            parser.error("Use --profile alone without path overrides")
        a.eden, a.game, a.test_nand = profile.load()
    else:
        if bool(a.test_nand) != a.save_profile:
            parser.error("Use --save-profile and --test-nand together")
        if not a.eden and os.getenv("SMASH_EDEN"):
            a.eden = Path(os.environ["SMASH_EDEN"])
        if not a.game and os.getenv("SMASH_GAME"):
            a.game = Path(os.environ["SMASH_GAME"])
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
    if a.record and a.record.resolve().is_relative_to((exe.parent / "user").resolve()):
        parser.error("Keep recordings outside the portable profile")
    if a.record and a.record.exists():
        parser.error("Use a new recording path")
    user = exe.parent / "user"
    if (user / "smash-rl-restore").exists():
        parser.error("An unfinished restoration needs attention. See docs/setup.md")
    if a.test_nand and (user.resolve() != user or root != user / "sdmc/libultimate"):
        parser.error("Use a local portable profile without redirected folders")
    check(root, temporary=bool(a.test_nand))
    lock = root / "smash-rl-launch.lock"
    if lock.exists():
        parser.error("Launcher lock exists. See docs/setup.md")
    ensure_idle()
    if a.test_nand:
        edits = profile.plan(user, a.test_nand)
        print(
            "Temporary profile checks passed. Paused flags planned:",
            sorted(p.name for p in edits if p.suffix == ".on"),
        )
    if a.check and a.save_profile:
        parser.error("Choose --check or --save-profile")
    if a.save_profile:
        profile.save((exe, game, a.test_nand.resolve()))
        print("Dedicated paths saved locally. Use python -m bot.eden --profile")
        return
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
        ensure_idle()
        check(root, temporary=a.profile)
        other = root / "control_state_1.json"

        def snapshot():
            return (
                (other.read_bytes(), other.stat().st_mtime_ns)
                if other.exists()
                else None
            )

        before = snapshot()
        with (
            profile.temporary(user, profile.plan(user, a.test_nand))
            if a.profile
            else nullcontext()
        ):
            check(root)
            child = subprocess.Popen([str(exe), str(game)], cwd=exe.parent)
            try:
                play(child, root, old, a.record, a.seed)
                if snapshot() != before or any(root.glob("control_state_*.ok.json")):
                    raise RuntimeError("Unexpected P2 write or unacknowledged input")
                print("P2 unchanged, no pending inputs", flush=True)
            finally:
                if a.profile:
                    profile.close_owned(child)
    finally:
        lock.unlink(missing_ok=True)


if __name__ == "__main__":
    try:
        main()
    except (OSError, RuntimeError, ValueError) as exc:
        raise SystemExit(
            f"Stopped. {exc} Check the Eden window and close the game before retrying."
        ) from None
