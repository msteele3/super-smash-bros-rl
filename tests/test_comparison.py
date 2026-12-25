"""Verify switching predictors and retaining partial comparisons offline."""

import json
import shutil
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace

import numpy as np

from bot.comparison import Comparison, measured, schedule
from bot.counterplay import Counterplay
from bot.counterplay.checkpoints import Predictors
from bot.counterplay.paths import OUT
from bot.eden import checked


class ComparisonTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory()))
        self.models = {k: SimpleNamespace(sha="abc") for k in ("original", "retrained")}

    def predictors(self):
        runs = []
        for pattern in ("a-current-*.npz", "w-temporal-*.npz"):
            for path in sorted((OUT / "models").glob(pattern)):
                shutil.copyfile(path, self.root / path.name)
                runs.append({"file": path.name})
        (self.root / "training.json").write_text(
            json.dumps({"smoke": False, "runs": runs})
        )

    def test_loader_and_override(self):
        self.predictors()
        original = Predictors()
        self.assertEqual(Predictors(self.root).sha, original.sha)
        path = self.root / "w-temporal-391.npz"
        with np.load(path, allow_pickle=False) as data:
            values = dict(data)
        values["b3"][0] += 1
        np.savez(path, **values)
        custom = Predictors(self.root)
        self.assertNotEqual(custom.sha, original.sha)
        player = Counterplay(1, 7, custom)
        player.reset()
        self.assertIs(player.policy.wnets, custom.world)
        self.assertIs(player.policy.anets, custom.actions)
        x = np.zeros(227, np.float32)
        self.assertAlmostEqual(
            float(player.policy.wnets[0].logits(x)[0] - original.world[0].logits(x)[0]),
            1.0,
            places=5,
        )
        values["b3"][0] = np.nan
        np.savez(path, **values)
        with self.assertRaises(ValueError):
            Predictors(self.root)

    def test_incomplete(self):
        self.predictors()
        (self.root / "a-current-392.npz").unlink()
        with self.assertRaises(ValueError):
            Predictors(self.root)
        (self.root / "training.json").write_text('{"smoke":true}')
        with self.assertRaises(ValueError):
            Predictors(self.root)

    def test_pairs(self):
        jobs = schedule(7)
        self.assertEqual(len(jobs), 12)
        self.assertEqual(len({j["opponent"] for j in jobs}), 6)
        self.assertEqual(sum(j["arm"] == "original" for j in jobs[::2]), 3)
        for a, b in zip(jobs[::2], jobs[1::2], strict=True):
            self.assertEqual((a["opponent"], a["seed"]), (b["opponent"], b["seed"]))
            self.assertNotEqual(a["arm"], b["arm"])

    def test_resume(self):
        path = self.root / "paired"
        run = Comparison(path, 7, self.models)
        for i in range(2):
            job = run.pending[i]
            run.start(job)
            with self.assertRaisesRegex(ValueError, "Unresolved"):
                Comparison(path, 7, self.models)
            run.finish(
                {
                    "job": job,
                    "stocks": [1, 0],
                    "first_frame": 5,
                    "last_frame": 10,
                    "frames": 6,
                    "sha256": "abc",
                    "level": 9,
                }
            )
            self.assertEqual(run.summary()["pairs"], i)
        again = Comparison(path, 7, self.models)
        self.assertEqual(again.pending, run.jobs[2:])
        self.assertTrue(again.summary()["identical"])
        self.models["original"].sha = "changed"
        with self.assertRaises(ValueError):
            Comparison(path, 7, self.models)

    def test_score(self):
        start = {
            "players": [{"kind": 0, "damage": 0, "held": 1}, {"kind": 7, "damage": 0}],
            "stocks": [1, 1],
            "frame": 41,
        }
        end = {"players": [], "stocks": [1, 0], "frame": 42}
        rows = [start, end]
        result = {}
        self.assertEqual(
            list(measured(checked(rows, lambda: None, "fox"), result)), rows
        )
        self.assertEqual(result["attack_button_frames"], 1)
        self.assertEqual(result["stocks"], [1, 0])
        with self.assertRaises(ValueError):
            list(checked(rows, lambda: None, "kirby"))
