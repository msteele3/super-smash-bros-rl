"""Offline checks for the launcher. No game or window required."""

import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import Mock, patch

import numpy as np

from bot import eden, menu
from bot.controller import pad


class LauncherTests(unittest.TestCase):
    def test_idle(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            with self.assertRaises(ValueError):
                eden.check(root)
            (root / "continuous-journal.on").touch()
            eden.check(root)
            for marker in (
                "frame-map.on",
                "incremental.on",
                "control_state_0.ok.json",
                "control_state_1.ok.json",
            ):
                path = root / marker
                path.touch()
                with self.assertRaises(ValueError):
                    eden.check(root)
                path.unlink()
            (root / "control_state_0.json").write_text('{"hold":true}')
            with self.assertRaises(ValueError):
                eden.check(root)

    def test_existing_process(self):
        with (
            patch.object(eden.subprocess, "check_output", return_value=b"Eden.exe 107"),
            self.assertRaises(ValueError),
        ):
            eden.ensure_idle()

    def test_fresh_session(self):
        with TemporaryDirectory() as tmp:
            old = Path(tmp) / "previous"
            new = Path(tmp) / "new"
            old.touch()
            new.touch()
            child = Mock()
            child.poll.return_value = None
            with (
                patch.object(eden, "current", side_effect=[old, ValueError(), new]),
                patch.object(eden.time, "sleep"),
            ):
                self.assertEqual(eden.fresh(child, Path(tmp), old), new)

    def test_match_gate(self):
        guard = Mock()
        row = {"players": [{"kind": 0}, {"kind": 15}], "stocks": [1, 1]}
        self.assertEqual(list(eden.checked([row], guard)), [row])
        for wrong in (
            dict(row, players=row["players"][::-1]),
            dict(row, stocks=[3, 3]),
        ):
            with self.assertRaises(ValueError):
                list(eden.checked([wrong], guard))

    def test_menu_release_on_interrupt(self):
        port = Mock()
        m = menu.Menu(None, port, Mock())
        with (
            patch.object(menu, "sleep", side_effect=KeyboardInterrupt),
            self.assertRaises(KeyboardInterrupt),
        ):
            m.pulse("A")
        port.send.assert_called_once_with(pad(buttons=["A"]))
        port.release.assert_called_once()

    def test_ambiguous_badge(self):
        with self.assertRaises(ValueError):
            menu.badge(np.zeros((533, 853), np.int16))
        with (
            patch.object(menu, "locate", return_value=(98, (0, 0))),
            self.assertRaises(ValueError),
        ):
            menu.badge(None)

    def test_menu_flow(self):
        screen = Mock()
        ctrl = Mock()
        m = menu.Menu(screen, ctrl, Mock())
        m.read = Mock(
            side_effect=[
                "characters",
                "rules",
                "random-stage",
                "battlefield",
                "battlefield",
                "characters",
            ]
        )
        with (
            patch.object(menu, "sleep"),
            patch.object(
                menu,
                "at",
                side_effect=lambda im, key, x, y: (
                    im == key
                    or (key == "stages" and im in ("random-stage", "battlefield"))
                ),
            ),
            patch.object(menu, "monotonic", return_value=0),
        ):
            m.reach_roster()
        self.assertEqual(ctrl.send.call_count, 4)
        ctrl.send.assert_called_with(pad(buttons=["A"]))
        self.assertEqual(ctrl.release.call_count, 4)
