"""Local-only command line for the native recorder and singles bot."""

import argparse
import json
import sys
from contextlib import closing
from pathlib import Path

from .controller import Controller
from .journal import capture, current, match


def saving(rows, path):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("x", encoding="utf8") as stream:
        for n, row in enumerate(rows, 1):
            stream.write(
                json.dumps(
                    dict(format="singles-v1", **row),
                    allow_nan=False,
                    separators=(",", ":"),
                )
                + "\n"
            )
            yield row
    print(f"Recorded {n} frames to {path}")


def record(rows, path):
    for _ in saving(rows, path):
        pass


def drive(rows, agent, controller):
    agent.reset()
    try:
        for row in rows:
            action = agent.act(row)
            if not min(row["stocks"]):
                print(f"Player {1 if row['stocks'][0] else 2} won")
                continue
            if action is not None:
                controller.send(action)
        if min(row["stocks"]):
            raise ValueError("Missing final scoreboard")
    finally:
        controller.release()


def command():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    for name, desc in [
        (
            "probe",
            "Request a neutral input on one bot port and check the acknowledgement",
        ),
        ("check", "Check recorder registration without sending buttons"),
        ("record", "Record both sides of one live match, without driving a controller"),
        ("export", "Convert the first complete match in a continuous v121 journal"),
        ("imitate", "Train from one player's recorded actions"),
        ("play", "Play against Counterplay Mario or a saved policy"),
        ("train", "Learn with PPO during live singles matches"),
    ]:
        p = sub.add_parser(name, help=desc, description=desc)
        if name in ("check", "record", "train", "play", "probe"):
            p.add_argument(
                "--root",
                type=Path,
                required=True,
                help="Local sdmc/libultimate directory",
            )
        if name in ("record", "train", "play"):
            p.add_argument(
                "--timeout",
                type=int,
                default=300,
                help="Seconds to wait for the match start",
            )
        if name in ("record", "export", "train", "imitate"):
            p.add_argument("--out", type=Path, required=True, help="New output path")
        if name in ("play", "train", "imitate"):
            p.add_argument(
                "--port",
                type=int,
                choices=[1, 2],
                default=1,
                help="Bot or demonstration port (default 1)",
            )
            p.add_argument("--seed", type=int, default=None if name == "play" else 43)
        if name in ("play", "train"):
            group = p.add_mutually_exclusive_group()
            if name == "play":
                group.add_argument(
                    "--heuristic",
                    action="store_true",
                    help="Use the simple rule-based starter instead of Counterplay",
                )
            group.add_argument("--model", type=Path, help="Existing trusted checkpoint")
        if name == "play":
            p.add_argument(
                "--record", type=Path, help="Save both sides to a fresh JSONL file"
            )
        if name == "probe":
            p.add_argument("--port", type=int, choices=[1, 2], required=True)
        if name == "train":
            p.add_argument("--games", type=int, default=1)
        if name == "export":
            p.add_argument("journal", type=Path)
        if name == "imitate":
            p.add_argument("recordings", type=Path, nargs="+")
            p.add_argument("--epochs", type=int, default=8)
    a = parser.parse_args()
    for key in ("games", "epochs", "timeout"):
        if getattr(a, key, 1) < 1:
            parser.error(f"--{key} must be positive")
    if hasattr(a, "out") and a.out.exists():
        parser.error(
            "Choose a fresh output path. To resume, pass the previous file with --model."
        )
    if a.command == "probe":
        from .controller import pad

        current(a.root)
        c = Controller(a.root, a.port, timeout=3.0)
        c.send(pad(), hold=False)
        c.wait()
        print(f"Player {a.port} bridge acknowledged neutral input")
        return
    if a.command == "check":
        print("Registered journal:", current(a.root).stat().st_size, "bytes")
        if (a.root / "frame-map.on").exists():
            raise ValueError("Capture marker already in use")
        return
    if a.command == "export":
        with a.journal.open("rb") as f:
            record(match(f, live=False), a.out)
        return
    observe = None
    if a.command == "play" and not a.model and not a.heuristic:
        from .counterplay import Counterplay

        agent = Counterplay(a.port, a.seed)
        observe = agent.observe
    elif a.command != "record":
        import torch

        from .agent import Agent, imitate

        torch.set_num_threads(1)
        torch.manual_seed(43 if a.seed is None else a.seed)
        if a.command == "imitate":
            Agent(a.port, base=imitate(a.recordings, a.port, a.epochs)).save(a.out)
            print("Saved", a.out)
            return
        agent = Agent(a.port, a.model, a.command == "train")
    if a.command != "record":
        controller = Controller(a.root, a.port)
        controller.wait()
    for game in range(getattr(a, "games", 1)):
        print(
            f"Waiting for game {game + 1}. Start Battlefield stock singles now.",
            flush=True,
        )
        with capture(a.root) as stream:
            rows = match(stream, a.timeout, observe=observe)
            if a.command == "record":
                record(rows, a.out)
                return
            if getattr(a, "record", None):
                with closing(saving(rows, a.record)) as recording:
                    drive(recording, agent, controller)
            else:
                drive(rows, agent, controller)
        if a.command == "train":
            print(agent.learn(), flush=True)
            agent.save(a.out)
            print("Saved", a.out, flush=True)


if __name__ == "__main__":
    try:
        command()
    except (OSError, ValueError, RuntimeError) as e:
        sys.exit(str(e))
    except KeyboardInterrupt:
        sys.exit(130)
