"""Load a complete predictor ensemble from a local train_predictors run."""

import hashlib
import json
import re
import zipfile
from pathlib import Path

import numpy as np

from .networks import Runtime
from .paths import OUT


def filenames(folder):
    manifest = folder / "training.json"
    if not manifest.is_file() or manifest.stat().st_size > 1_000_000:
        raise ValueError(
            "Point --predictors at a full training directory with training.json"
        )
    report = json.loads(manifest.read_bytes())
    if (
        not isinstance(report, dict)
        or report.get("smoke") is not False
        or not isinstance(report.get("runs"), list)
    ):
        raise ValueError("A full training run is required, not a smoke test")
    runs = report["runs"]
    names = [r.get("file") for r in runs if isinstance(r, dict)]
    if (
        len(runs) != 6
        or len(names) != 6
        or not all(
            isinstance(n, str)
            and re.fullmatch(r"(w-temporal|a-current)-[0-9]+\.npz", n)
            for n in names
        )
    ):
        raise ValueError(
            "Train both tasks with three distinct seeds in the same directory"
        )
    seeds = [
        n.removeprefix("w-temporal-").removesuffix(".npz")
        for n in names
        if n.startswith("w-")
    ]
    if len(set(seeds)) != 3 or set(names) != {
        f"{task}-{seed}.npz" for task in ("w-temporal", "a-current") for seed in seeds
    }:
        raise ValueError(
            "Movement and attack predictors must have three matching seeds"
        )
    return seeds


def checked_model(path, width):
    if path.is_symlink() or not path.is_file() or path.stat().st_size > 1_000_000:
        raise ValueError(f"Missing or invalid predictor {path.name}")
    expected = {"depth.npy"} | {f"{key}{i}.npy" for i in range(4) for key in "wb"}
    try:
        with zipfile.ZipFile(path) as archive:
            if (
                sorted(archive.namelist()) != sorted(expected)
                or sum(z.file_size for z in archive.infolist()) > 1_000_000
            ):
                raise ValueError("Invalid predictor members")
        model = Runtime(path)
    except (
        zipfile.BadZipFile,
        EOFError,
        KeyError,
        TypeError,
        ValueError,
        OverflowError,
    ) as exc:
        raise ValueError(f"Invalid predictor {path.name}") from exc
    dims = (227, 192, 192, 96, width)
    if len(model.layers) != 4:
        raise ValueError("Unexpected predictor depth")
    for (w, b), n, m in zip(model.layers, dims[:-1], dims[1:], strict=True):
        if (
            w.shape != (n, m)
            or b.shape != (m,)
            or w.dtype != np.float32
            or b.dtype != np.float32
            or not np.isfinite(w).all()
            or not np.isfinite(b).all()
        ):
            raise ValueError(f"Invalid layer in {path.name}")
    return model


class Predictors:
    """Read once before launch. All six models load together or the run stops."""

    def __init__(self, directory=None):
        folder = Path(directory) if directory is not None else OUT / "models"
        seeds = filenames(folder) if directory is not None else ["391", "392", "393"]
        self.world = [checked_model(folder / f"w-temporal-{s}.npz", 52) for s in seeds]
        self.actions = [checked_model(folder / f"a-current-{s}.npz", 96) for s in seeds]
        digest = hashlib.sha256()
        for model in self.world + self.actions:
            for w, b in model.layers:
                digest.update(w.tobytes())
                digest.update(b.tobytes())
        self.sha = digest.hexdigest()
        self.label = "retrained" if directory is not None else "original"
        print(f"{self.label} predictors SHA256 {self.sha}", flush=True)
