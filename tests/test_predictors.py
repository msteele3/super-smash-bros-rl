"""Offline regression checks using generated examples only."""

import hashlib
import tempfile
import unittest
from pathlib import Path

import numpy as np
import torch

from bot import train_predictors as trainer


class PredictorTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))

    def test_load_and_checksum(self):
        name = "tensors/fit-000.npz"
        f = self.root / name
        f.parent.mkdir()
        np.savez(
            f,
            ax=np.ones((4, 227), dtype="f2"),
            ay=np.zeros((4, 8), dtype="f2"),
            am=np.zeros((4, 5), dtype="u4"),
        )
        info = {
            "files": {name: {"sha256": hashlib.sha256(f.read_bytes()).hexdigest()}},
            "splits": {"fit": {"a": 4}},
        }
        x, _, w = trainer.load(self.root, info, "a", "fit", False)
        self.assertFalse(x[:, 93:153].any())
        self.assertTrue(x[:, 153:].all())
        self.assertAlmostEqual(w.mean().item(), 1.0)
        f.write_bytes(b"changed")
        with self.assertRaisesRegex(ValueError, "checksum"):
            trainer.load(self.root, info, "a", "fit", False)

    def test_shapes_gradients_and_export(self):
        for task, n, width in (("w", 52, 52), ("a", 8, 96)):
            model = trainer.network(task)
            x = torch.randn(8, 227)
            if task == "a":
                x[:, 93:153] = 0
            z = model(x)
            self.assertEqual(z.shape, (8, width))
            value = trainer.loss(task, z, torch.zeros(8, n))
            value.mean().backward()
            self.assertTrue(
                all(torch.isfinite(p.grad).all() for p in model.parameters())
            )
            path = self.root / f"{task}-example.npz"
            trainer.export(model, path, x)
            with self.assertRaises(FileExistsError):
                trainer.export(model, path, x)

    def test_only_attempted_action_gets_gradient(self):
        y = torch.zeros(2, 8)
        y[:, 0] = 7
        z = torch.zeros(2, 96, requires_grad=True)
        trainer.loss("a", z, y).sum().backward()
        active = z.grad.reshape(2, 16, 6).abs().sum((0, 2)).nonzero().flatten().tolist()
        self.assertEqual(active, [7])
