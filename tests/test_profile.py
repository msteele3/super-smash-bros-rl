"""Portable test profile checks with synthetic files only."""

import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from bot import eden
from bot import eden_profile as profile


class ProfileTests(unittest.TestCase):
    def setUp(self):
        tmp = self.enterContext(TemporaryDirectory())
        self.base = Path(tmp).resolve()
        self.user = self.base / "portable/user"
        self.nand = self.base / "test storage"
        for k in ("system", "user"):
            (self.nand / k).mkdir(parents=True)
        self.root = self.user / "sdmc/libultimate"
        self.root.mkdir(parents=True)
        (self.root / "continuous-journal.on").touch()
        self.flag = self.root / "frame-map.on"
        self.flag.touch()
        self.cfg = self.user / "config/qt-config.ini"
        self.speed = self.user / f"config/custom/{profile.TITLE}.ini"
        self.speed.parent.mkdir(parents=True)
        self.cfg.write_bytes(
            b"nand_directory\\default=false\r\nnand_directory="
            + (self.user / "nand").as_posix().encode()
            + b"\r\nspeed_limit=100\r\nuse_speed_limit=true\r\n"
        )
        self.speed.write_bytes(b"speed_limit=400\r\nturbo_speed_limit=200\r\n")
        plugins = profile.plugin_dir(self.user)
        plugins.mkdir(parents=True)
        for name in ("liblibultimate_plugin.nro", "libnn_hid_hook.nro"):
            (plugins / name).touch()
        self.recorder = plugins / "frame_map.nro"
        self.recorder.write_bytes(b"old")
        build = self.base / "build.nro"
        build.write_bytes(bytes(16) + b"NRO0")
        self.enterContext(patch.object(profile, "BUILD", build))
        self.enterContext(
            patch.object(
                profile, "location", return_value=self.base / "local/eden.json"
            )
        )

    def snapshot(self):
        return {p: p.read_bytes() for p in self.user.rglob("*") if p.is_file()}

    def test_round_trip(self):
        paths = (self.base / "eden.exe", self.base / "game.xci", self.nand)
        profile.save(paths)
        self.assertEqual(profile.load(), paths)
        with self.assertRaises(FileExistsError):
            profile.save(paths)

    def test_restore_after_interrupt(self):
        original = self.snapshot()
        edits = profile.plan(self.user, self.nand)
        self.assertEqual(self.snapshot(), original)
        with self.assertRaises(KeyboardInterrupt), profile.temporary(self.user, edits):
            eden.check(self.root)
            self.assertIn(self.nand.as_posix().encode(), self.cfg.read_bytes())
            self.assertEqual(
                self.speed.read_bytes(), b"speed_limit=100\r\nturbo_speed_limit=200\r\n"
            )
            self.assertEqual(self.recorder.read_bytes(), profile.BUILD.read_bytes())
            (self.root / "control_state_0.json").write_bytes(b"test")
            raise KeyboardInterrupt
        self.assertEqual(self.snapshot(), original)

    def test_reject_unsafe_inputs(self):
        with self.assertRaises(ValueError):
            profile.plan(self.user, self.user)
        with self.assertRaises(ValueError):
            profile.plan(self.user, self.base / "missing")
        self.flag.write_bytes(b"keep")
        with self.assertRaises(ValueError):
            profile.plan(self.user, self.nand)
        self.flag.write_bytes(b"")
        (self.root / "unknown.on").touch()
        with self.assertRaises(ValueError):
            profile.plan(self.user, self.nand)
        (self.root / "control_state_0.ok.json").touch()
        with self.assertRaises(ValueError):
            eden.check(self.root, temporary=True)

    def test_partial_setup_rolls_back(self):
        original = self.snapshot()
        edits = profile.plan(self.user, self.nand)
        apply = profile.replace

        def fail(path, data):
            if path == self.recorder:
                raise OSError("write failure")
            apply(path, data)

        with (
            patch.object(profile, "replace", fail),
            self.assertRaises(OSError),
            profile.temporary(self.user, edits),
        ):
            self.fail("Should fail before launch")
        self.assertEqual(self.snapshot(), original)
