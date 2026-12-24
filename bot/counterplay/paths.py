"""Inference resources are local to this package."""

from pathlib import Path
import json

OUT = Path(__file__).resolve().parent


def read(p):
    return json.loads(Path(p).read_bytes())
