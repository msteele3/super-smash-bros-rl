"""Play one offline level 9 CPU or compare two Counterplay ensembles on Windows."""

import argparse
import json
import os
import shutil
import subprocess
import time
from contextlib import closing, nullcontext
from pathlib import Path

from . import eden_profile as profile
from .__main__ import drive, save_frames
from .comparison import OPPONENTS, Comparison, measured
from .controller import Controller
from .counterplay.checkpoints import Predictors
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


def checked(rows, guard, opponent="bowser"):
    for i, row in enumerate(rows):
        if i % 30 == 0:
            guard()
        if not i:
            if list(row["stocks"]) != [1, 1] or [p["kind"] for p in row["players"]] != [
                0,
                OPPONENTS[opponent],
            ]:
                raise ValueError(f"Expected P1 Mario and CPU {opponent}, one stock")
            print(f"Playing Mario vs {opponent}", flush=True)
        yield row


def play(child, root, old, record, job, predictors, comparison, verify):
    from .counterplay import Counterplay
    from .eden_window import MenuScreen

    path = fresh(child, root, old)

    def guard():
        if child.poll() is not None or current(root) != path:
            raise RuntimeError("Eden session changed")

    op = job["opponent"]
    print("Game", job, flush=True)
    player = Counterplay(1, job["seed"], predictors)
    result = {"job": job, "sha256": predictors.sha, "level": 9}
    ctrl = Controller(root, 1, timeout=12)
    menu = Menu(MenuScreen(child.pid), ctrl, guard)
    print("Recorder session verified", flush=True)
    try:
        menu.reach_roster()
        menu.configure(OPPONENTS[op])
        with capture(root) as stream:
            if comparison:
                comparison.start(job)
            menu.pulse("PLUS")
            rows = measured(
                checked(match(stream, observe=player.observe), guard, op), result
            )
            with closing(save_frames(rows, record) if record else rows) as source:
                drive(source, player, ctrl)
        print("P1 release acknowledged")
    finally:
        ctrl.release()
    guard()
    verify()
    if comparison:
        comparison.finish(result)
    return path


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
        "--predictors", type=Path, help="Full train_predictors output directory"
    )
    parser.add_argument(
        "--opponent",
        choices=tuple(OPPONENTS),
        help="Single stock only (default bowser)",
    )
    parser.add_argument(
        "--compare",
        type=Path,
        help="Directory for six paired matches against the bundled ensemble",
    )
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
    if a.compare and (not a.predictors or not a.profile or a.opponent or a.record):
        parser.error(
            "--compare requires --profile and --predictors, without --opponent or --record"
        )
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
    if a.compare and a.compare.resolve().is_relative_to(user.resolve()):
        parser.error("Keep comparison results outside the portable profile")
    chosen = Predictors(a.predictors)
    models = {chosen.label: chosen}
    if a.compare:
        models["original"] = Predictors()
        if models["original"].sha == chosen.sha:
            print("Identical predictors. Measuring repeatability only.", flush=True)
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

        def verify():
            if snapshot() != before or any(root.glob("control_state_*.ok.json")):
                raise RuntimeError("Unexpected P2 write or unacknowledged input")
            print("P2 unchanged, no pending inputs", flush=True)

        comparison = Comparison(a.compare, a.seed, models) if a.compare else None
        jobs = (
            comparison.pending
            if comparison
            else [
                {
                    "arm": chosen.label,
                    "opponent": a.opponent or "bowser",
                    "seed": a.seed,
                    "index": 0,
                }
            ]
        )
        if not jobs:
            print(json.dumps(comparison.summary()))
            return
        with (
            profile.temporary(user, profile.plan(user, a.test_nand))
            if a.profile
            else nullcontext()
        ):
            check(root)
            child = subprocess.Popen([str(exe), str(game)], cwd=exe.parent)
            try:
                session = None
                for job in jobs:
                    if comparison and (
                        (comparison.out / "stop").exists()
                        or shutil.disk_usage(root).free < 2**30
                    ):
                        print("Stopped between games", flush=True)
                        break
                    if session is not None and current(root) != session:
                        raise RuntimeError("Eden session changed")
                    session = play(
                        child,
                        root,
                        old,
                        a.record,
                        job,
                        models[job["arm"]],
                        comparison,
                        verify,
                    )
                if comparison:
                    print(json.dumps(comparison.summary()), flush=True)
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
