"""Synthetic native packets only. No game installation or captured data."""

import io
import json
import struct
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest.mock import patch

import torch

from bot import journal
from bot.__main__ import command, drive
from bot.agent import Agent, examples
from bot.controller import Controller, pad


def raw(frame, terminal=False, ready=True):
    count = 0 if terminal else 2
    data = bytearray(776 + 2736 * count + 8)
    struct.pack_into(
        "<4IQQ4I",
        data,
        0,
        0x50414D46,
        121,
        len(data),
        int(ready),
        21,
        frame,
        600,
        count,
        0,
        0,
    )
    struct.pack_into("<4I", data, 344, 1, 3, 1, 0)
    struct.pack_into("<i", data, 360, 1)
    struct.pack_into("<i", data, 376, int(not terminal))
    struct.pack_into("<i", data, 380, int(terminal))
    for i in range(count):
        offset = 776 + 2736 * i
        struct.pack_into("<I", data, offset, 101 + i)
        struct.pack_into("<IIIii", data, offset + 4, i, 0, 0, i, 1)
        struct.pack_into("<fff", data, offset + 40, 12 * i, 0, 0)
        struct.pack_into("<ff", data, offset + 52, 1 - 2 * i, i * (frame - 1))
        struct.pack_into("<ff", data, offset + 68, i * 0.5, 0)
        struct.pack_into("<II", data, offset + 1008, 1, i + 1)
    struct.pack_into("<Q", data, len(data) - 8, frame ^ ((1 << 64) - 1))
    return bytes(data)


def game():
    return b"".join(raw(i, terminal=i == 31) for i in range(1, 32))


def cli(*args):
    with patch.object(sys, "argv", ["bot", *map(str, args)]):
        command()


class BotTest(unittest.TestCase):
    def setUp(self):
        torch.set_num_threads(1)
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.folder = self.root / "run-0000000000000015"
        self.folder.mkdir()
        (self.folder / "frame-map.registered").touch()
        (self.root / "current-run.bin").write_bytes(
            struct.pack("<QQ", 21, 21 ^ journal.MASK)
        )
        self.path = self.folder / "frame-map.bin"
        self.path.write_bytes(game())

    def test_counterplay_native(self):
        from bot.counterplay import Counterplay

        a = Counterplay(1, 7)

        def run(other):
            a.reset()
            actions = []
            for i in range(1, 33):
                data = bytearray(raw(i))
                struct.pack_into("<I", data, 776 + 2736 + 1012, other)
                _, _, row = journal.packet(io.BytesIO(data), a.observe)
                self.assertNotIn("control", a.current["banks"][102])
                actions.append(a.act(row))
            return actions

        self.assertEqual(run(0), run(31))
        self.assertIsNone(a.act({"stocks": [1, 0]}))
        b = Counterplay(2, 7)
        b.reset()
        data = bytearray(raw(1))
        _, _, row = journal.packet(io.BytesIO(data), b.observe)
        with self.assertRaisesRegex(ValueError, "Mario"):
            b.act(row)
        struct.pack_into("<I", data, 776 + 2736 + 4, 0)
        _, _, row = journal.packet(io.BytesIO(data), b.observe)
        self.assertNotIn("control", b.current["banks"][101])
        self.assertEqual(len(b.act(row)), 5)

    def test_counterplay_weights(self):
        import numpy as np

        files = list((Path(journal.__file__).parent / "counterplay").rglob("*.npz"))
        self.assertEqual(len(files), 14)
        for path in files:
            with np.load(path, allow_pickle=False) as model:
                for value in model.values():
                    self.assertIn(value.dtype.kind, "biuf")
                    self.assertTrue(np.isfinite(value).all())

    def test_partial_packet_and_validation(self):
        f = io.BytesIO(raw(1)[:-2])
        self.assertIsNone(journal.packet(f))
        self.assertEqual(f.tell(), 0)
        for damaged in (raw(1)[:-1] + b"z", b"oops" + raw(1)[4:]):
            with self.assertRaises(ValueError):
                journal.packet(io.BytesIO(damaged))
        with self.assertRaisesRegex(ValueError, "Discontinuous"):
            list(journal.match(io.BytesIO(raw(1) + raw(3)), live=False))
        with self.assertRaisesRegex(ValueError, "last stock"):
            list(journal.match(io.BytesIO(raw(1)), live=False))

    def test_export_and_imitate(self):
        out = self.root / "demo.jsonl"
        model = self.root / "imitated.pt"
        cli("export", self.path, "--out", out)
        data = list(examples(out, 1))
        self.assertEqual(len(data), 29)
        self.assertEqual(data[0][1], [0.0, 1.0, 0.0, 0.0, 0.0, 0.5, 0.0])
        self.assertEqual(next(examples(out, 0))[1], [1.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0])
        row = json.loads(out.read_text().splitlines()[0])
        self.assertNotIn("session", row)
        self.assertEqual(row["players"][1]["stick"], [0.5, 0])
        cli("imitate", out, "--port", 2, "--out", model, "--epochs", 1)
        agent = Agent(2, model)
        self.assertIsNotNone(agent.base)
        self.assertEqual(len(agent.act(row)), 3)
        self.assertIsNotNone(Agent(2, model, True).base)

    def test_existing_output_stops_before_capture(self):
        for args in (("record", "--out"), ("play", "--record"), ("train", "--out")):
            with (
                self.subTest(command=args[0]),
                patch("sys.stderr", io.StringIO()) as err,
            ):
                with self.assertRaises(SystemExit) as stop:
                    cli(*args, self.path, "--root", self.root)
                self.assertEqual(stop.exception.code, 2)
                self.assertIn("already exists", err.getvalue())
                self.assertEqual(self.path.read_bytes(), game())
                self.assertFalse((self.root / "frame-map.on").exists())
                self.assertFalse(list(self.root.glob("control*")))

    def test_empty_match_releases_controller(self):
        controller = unittest.mock.Mock()
        with self.assertRaisesRegex(ValueError, "Missing final scoreboard"):
            drive([], Agent(1), controller)
        controller.release.assert_called_once()
        controller.send.assert_not_called()

    def test_no_clobber(self):
        marker = self.root / "frame-map.on"
        marker.touch()
        with self.assertRaises(FileExistsError), journal.capture(self.root):
            pass
        self.assertTrue(marker.exists())
        controller = Controller(self.root, 1, 0.01)
        controller.marker.touch()
        with self.assertRaises(TimeoutError):
            controller.send(pad())
        self.assertFalse(controller.path.exists())

    def test_record_train_resume_play(self):
        events = []
        stop = threading.Event()

        def emulator():
            next_frame = self.root / "frame-map.on"
            armed = False
            while not stop.is_set():
                if next_frame.exists() and not armed:
                    with self.path.open("ab") as f:
                        f.write(game())
                    armed = True
                if not next_frame.exists():
                    armed = False
                marker = self.root / "control_state_1.ok.json"
                if marker.exists():
                    events.append(
                        json.loads((self.root / "control_state_1.json").read_text())
                    )
                    marker.unlink()
                time.sleep(0.001)

        thread = threading.Thread(target=emulator, daemon=True)
        thread.start()
        try:

            def run(mode, *args):
                time.sleep(0.025)
                cli(mode, "--root", self.root, "--timeout", 3, *args)
                self.assertFalse((self.root / "frame-map.on").exists())

            cli("check", "--root", self.root)
            run("record", "--out", self.root / "match.jsonl")
            self.assertFalse(events)
            self.assertFalse(list(self.root.glob("control*")))
            cli("probe", "--root", self.root, "--port", 2)
            self.assertEqual(events.pop()["buttons"], 0)
            run(
                "play",
                "--port",
                2,
                "--heuristic",
                "--record",
                self.root / "versus.jsonl",
            )
            self.assertEqual(len(list(examples(self.root / "versus.jsonl", 0))), 29)
            self.assertTrue(any(v["buttons"] for v in events))
            model = self.root / "policy.pt"
            run("train", "--port", 2, "--out", model)
            policy = Agent(2, model)
            self.assertEqual(policy.games, 1)
            self.assertGreater(float(policy.net.actor.weight.detach().abs().sum()), 0)
            resumed = self.root / "next.pt"
            run("train", "--port", 2, "--model", model, "--out", resumed)
            self.assertEqual(Agent(2, resumed).games, 2)
            run("play", "--port", 2, "--model", resumed)
            self.assertEqual(sum(not e["hold"] for e in events), 4)
            self.assertTrue(all(e["player_id"] == 1 for e in events))
            self.assertFalse((self.root / "control_state_0.json").exists())
            self.assertFalse(events[-1]["hold"])
            self.assertEqual(events[-1]["buttons"], 0)
        finally:
            stop.set()
            thread.join()

    def test_reject_missing_ko_and_wrong_stage(self):
        end = bytearray(raw(2, terminal=True))
        struct.pack_into("<i", end, 380, 0)
        with self.assertRaisesRegex(ValueError, "Unconfirmed"):
            list(journal.match(io.BytesIO(raw(1) + end), live=False))
        stage = bytearray(raw(1))
        struct.pack_into("<i", stage, 80, 12)
        with self.assertRaisesRegex(ValueError, "Battlefield"):
            journal.packet(io.BytesIO(stage))

    def test_release_on_error(self):
        actions = []

        class Pad:
            def send(self, action):
                actions.append("send")

            def release(self):
                actions.append("release")

        with self.assertRaises(ValueError):
            drive(
                journal.match(io.BytesIO(raw(1) + raw(4)), live=False), Agent(1), Pad()
            )
        self.assertEqual(actions, ["send", "release"])
