"""Send inputs to one libultimate controller slot."""

import json
import time
import uuid

BUTTON = {
    "PLUS": 1024,
    "A": 1,
    "B": 2,
    "X": 4,
    "Y": 8,
    "L": 64,
    "R": 128,
    "ZL": 256,
    "ZR": 512,
}


def pad(x=0.0, y=0.0, buttons=()):
    return float(x), float(y), tuple(buttons)


class Controller:
    def __init__(self, root, port, timeout=1.0):
        if port not in (1, 2):
            raise ValueError("Choose port 1 or 2")
        self.index = port - 1
        self.path = root / f"control_state_{self.index}.json"
        self.marker = root / f"control_state_{self.index}.ok.json"
        self.timeout = timeout
        self.last = None

    def wait(self):
        deadline = time.monotonic() + self.timeout
        while self.marker.exists():
            if time.monotonic() >= deadline:
                raise TimeoutError(
                    f"P{self.index + 1} did not respond. Check the controller slot and libultimate. Restart the game if an input stays held."
                )
            time.sleep(0.001)

    def send(self, action, hold=True):
        self.wait()
        if hold and self.last == action:
            return
        x, y, buttons, *right = action
        rx, ry = right or (0, 0)
        mask = sum(BUTTON[k] for k in set(buttons))
        state = {
            "id": str(uuid.uuid4()),
            "player_id": self.index,
            "update_count": 0,
            "buttons": mask,
            "l_stick_x": int(x * 32768),
            "l_stick_y": int(y * 32768),
            "r_stick_x": int(rx * 32768),
            "r_stick_y": int(ry * 32768),
            "flags": 0,
            "l_trigger": 0,
            "r_trigger": 0,
            "hold": hold,
        }
        self.path.write_text(json.dumps(state), encoding="utf8")
        self.marker.touch(exist_ok=False)
        self.last = action

    def release(self):
        if self.last is not None:
            self.send(pad(), hold=False)
            self.wait()
            self.last = None
