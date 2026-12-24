"""Locate the model files next to the policy."""

import json
from pathlib import Path

OUT = Path(__file__).resolve().parent


def read(p):
    return json.loads(Path(p).read_bytes())
