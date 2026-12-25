"""Play against Mario, record a match or train your own bot."""

import argparse
import json
import sys
from contextlib import closing
from pathlib import Path

from .controller import Controller
from .journal import capture, current, match


def save_frames(rows, path):
    """Write each frame once, then pass it on to the player."""
    n = 0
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
    for _ in save_frames(rows, path):
        pass


def drive(rows, agent, controller):
    agent.reset()
    finished = False
    try:
        for row in rows:
            action = agent.act(row)
            if not min(row["stocks"]):
                finished = True
                print(f"Player {1 if row['stocks'][0] else 2} won")
                continue
            if action is not None:
                controller.send(action)
        if not finished:
            raise ValueError("Missing final scoreboard")
    finally:
        controller.release()


def arguments():
    parser = argparse.ArgumentParser(prog="python -m bot", description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)

    def add(name, description, *, live=False, port=False):
        cmd = commands.add_parser(name, help=description, description=description)
        if live or name in ("check", "probe"):
            cmd.add_argument(
                "--root",
                required=True,
                type=Path,
                help="Path to sdmc/libultimate in the active profile",
            )
        if live:
            cmd.add_argument(
                "--timeout",
                type=int,
                default=300,
                help="Seconds to wait for the game to start (default 300)",
            )
        if port:
            cmd.add_argument(
                "--port",
                type=int,
                choices=(1, 2),
                default=1,
                help="Player to learn from (default P1)"
                if name == "imitate"
                else "Bot slot (default P1)",
            )
            cmd.add_argument(
                "--seed",
                type=int,
                default=None if name == "play" else 43,
                help="Bot seed (random by default)"
                if name == "play"
                else "Training seed (default 43)",
            )
        return cmd

    add("check", "Check the recorder without touching either controller")
    probe = add("probe", "Send a neutral input and wait for the controller to respond")
    probe.add_argument(
        "--port", type=int, choices=(1, 2), required=True, help="Slot to check"
    )

    play = add(
        "play", "Play against Counterplay Mario or your own bot", live=True, port=True
    )
    opponent = play.add_mutually_exclusive_group()
    opponent.add_argument(
        "--heuristic", action="store_true", help="Use the rule-based bot"
    )
    opponent.add_argument(
        "--model", type=Path, help="Use a checkpoint from train or imitate"
    )
    opponent.add_argument(
        "--predictors",
        type=Path,
        help="Full six-network train_predictors output directory",
    )
    play.add_argument(
        "--record", type=Path, help="Save both players to a new JSONL file"
    )

    record = add(
        "record", "Record both players without controlling either one", live=True
    )
    export = add("export", "Save the first complete match from a v121 recording")
    export.add_argument("journal", type=Path, help="Path to frame-map.bin")

    imitate = add("imitate", "Learn from one player's recorded inputs", port=True)
    imitate.add_argument(
        "recordings", type=Path, nargs="+", help="One JSONL file per game"
    )
    imitate.add_argument(
        "--epochs", type=int, default=8, help="Passes over your recordings (default 8)"
    )

    train = add("train", "Train with PPO during live games", live=True, port=True)
    train.add_argument("--games", type=int, default=1, help="Games to play (default 1)")
    train.add_argument(
        "--model", type=Path, help="Resume training or start with an imitation model"
    )
    for cmd in (record, export, imitate, train):
        cmd.add_argument(
            "--out",
            required=True,
            type=Path,
            help="New JSONL file" if cmd in (record, export) else "New checkpoint file",
        )
    args = parser.parse_args()
    for key in ("games", "epochs", "timeout"):
        if getattr(args, key, 1) < 1:
            parser.error(f"--{key} must be positive")
    output = getattr(args, "out", None) or getattr(args, "record", None)
    if output and output.exists():
        parser.error(f"{output} already exists. Choose a new filename.")
    return args


def command():
    a = arguments()
    if a.command == "probe":
        from .controller import pad

        current(a.root)
        c = Controller(a.root, a.port, timeout=3.0)
        c.send(pad(), hold=False)
        c.wait()
        print(f"Player {a.port} bridge acknowledged neutral input")
        return
    if a.command == "check":
        path = current(a.root)
        print(f"Recorder found at {path} ({path.stat().st_size:,} bytes)")
        if (a.root / "frame-map.on").exists():
            raise ValueError(
                "Recording already active. Check for another bot or recorder."
            )
        return
    if a.command == "export":
        with a.journal.open("rb") as f:
            record(match(f, live=False), a.out)
        return
    observe = None
    if a.command == "play" and not a.model and not a.heuristic:
        from .counterplay import Counterplay
        from .counterplay.checkpoints import Predictors

        agent = Counterplay(
            a.port, a.seed, Predictors(a.predictors) if a.predictors else None
        )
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
                with closing(save_frames(rows, a.record)) as recording:
                    drive(recording, agent, controller)
            else:
                drive(rows, agent, controller)
        if a.command == "train":
            stats = agent.learn()
            print(
                f"Game {agent.games} complete. Trained on {stats['samples']} decisions.",
                flush=True,
            )
            agent.save(a.out)
            print("Saved", a.out, flush=True)


if __name__ == "__main__":
    try:
        command()
    except (OSError, ValueError, RuntimeError) as e:
        sys.exit(str(e))
    except KeyboardInterrupt:
        sys.exit(130)
