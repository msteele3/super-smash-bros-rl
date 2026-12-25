"""Train Counterplay's movement and move-outcome predictors from published examples."""

import argparse
import hashlib
import itertools
import json
import math
import subprocess
from pathlib import Path

import numpy as np
import torch
from torch import nn
from torch.nn import functional as F

from .counterplay.networks import Runtime, inputs
from .counterplay.samples import ACTIONS, HORIZONS

DATASET = "msteele3/smash-counterplay-data"
MANIFEST = "c11798a6eaf8f12033b62f4bc894043c62c746868d858d5032d14b547199c785"
REVISION = "a880e19dfaee103c0355239ad8218aa33eb8da9e"


def checked(path, expected):
    if hashlib.sha256(path.read_bytes()).hexdigest() != expected:
        raise ValueError(f"Dataset checksum mismatch for {path.name}")


def prepare(root, download, smoke):
    if download:
        patterns = (
            ["manifest.json", "tensors/fit-000.npz", "tensors/dev-000.npz"]
            if smoke
            else ["manifest.json", "tensors/fit-*.npz", "tensors/dev-*.npz"]
        )
        command = [
            "hf",
            "download",
            DATASET,
            "--repo-type",
            "dataset",
            "--revision",
            REVISION,
            "--local-dir",
            str(root),
        ]
        for item in patterns:
            command.extend(["--include", item])
        subprocess.run(command, check=True)
    path = root / "manifest.json"
    checked(path, MANIFEST)
    info = json.loads(path.read_bytes())
    if tuple(info["actions"]) != ACTIONS or tuple(info["horizons"]) != HORIZONS:
        raise ValueError("Unexpected task definitions")
    return info


def load(root, info, task, split, smoke):
    names = sorted(n for n in info["files"] if n.startswith("tensors/" + split + "-"))
    blocks = []
    for name in names[:1] if smoke else names:
        checked(root / name, info["files"][name]["sha256"])
        with np.load(root / name, allow_pickle=False) as z:
            blocks.append(tuple(z[task + k] for k in "xym"))
    x, y, m = (np.concatenate(parts) for parts in zip(*blocks, strict=True))
    if not smoke and len(x) != info["splits"][split][task]:
        raise ValueError("Incomplete split")
    x = inputs(x, "current" if task == "a" else "temporal")
    return (
        torch.from_numpy(x),
        torch.from_numpy(y.astype("f")),
        torch.from_numpy(weights(task, y, m)),
    )


def weights(task, y, m):
    opponent = m[:, 2].astype(int)
    counts = np.bincount(opponent)
    w = np.clip((counts.mean() / counts[opponent]) ** 0.68, 0.32, 3.1)
    if task == "a":
        move = y[:, 0].astype(int)
        counts = np.bincount(move)
        w *= np.clip((counts.mean() / counts[move]) ** 0.42, 0.34, 5.0)
        w *= np.where(y[:, -1] == 3, 1.0, 0.62)
    else:
        w *= np.where((m[:, 3] > 0) & (opponent == 3), 0.12, 1.0)
    return (w / w.mean()).astype("f")


def network(task):
    dims = [227, 192, 192, 96, 52 if task == "w" else len(ACTIONS) * 6]
    layers = []
    for i, (a, b) in enumerate(itertools.pairwise(dims)):
        if i:
            layers.append(nn.ReLU())
        layers.append(nn.Linear(a, b))
    return nn.Sequential(*layers)


def loss(task, z, y):
    z = z.float()
    if task == "w":
        loc = F.smooth_l1_loss(z[:, :10], y[:, :10], reduction="none", beta=0.135).mean(
            -1
        )
        e = F.binary_cross_entropy_with_logits(z[:, 10:], y[:, 10:], reduction="none")
        return (
            1.7 * loc
            + e.mean(-1)
            + 0.75 * e[:, :5].mean(-1)
            + 0.25 * e[:, 10:15].mean(-1)
        )
    v = z.reshape(-1, len(ACTIONS), 6)[
        torch.arange(len(y), device=y.device), y[:, 0].long()
    ]
    e = F.binary_cross_entropy_with_logits(v[:, :5], y[:, 1:6], reduction="none")
    return (
        e.mean(-1)
        + 0.30 * e[:, 0]
        + 0.15 * e[:, 2]
        + 0.4 * F.smooth_l1_loss(v[:, 5], y[:, 6], beta=0.4, reduction="none")
    )


@torch.no_grad()
def export(net, path, probe):
    arrays = {"depth": np.array(4)}
    for i, layer in enumerate(net[::2]):
        arrays[f"w{i}"] = layer.weight.cpu().numpy().T.copy()
        arrays[f"b{i}"] = layer.bias.cpu().numpy().copy()
    with path.open("xb") as f:
        np.savez_compressed(f, **arrays)
    x = probe[:256].float().cpu()
    np.testing.assert_allclose(
        Runtime(path).logits(x.numpy()), net.cpu()(x).numpy(), rtol=3e-4, atol=2e-4
    )


def fit(task, train, dev, seed, epochs, out, device):
    torch.manual_seed(seed)
    model = network(task).to(device)
    x, y, w = train
    vx, vy, vw = dev
    batch, lr = (4096, 0.0025) if task == "w" else (1536, 0.00175)
    gpu = device.type == "cuda"
    opt = torch.optim.AdamW(model.parameters(), lr=lr, weight_decay=0.012, fused=gpu)
    steps = epochs * math.ceil(len(x) / batch)
    # OneCycleLR has a zero-length warmup interval for exactly ten steps.
    schedule = torch.optim.lr_scheduler.OneCycleLR(
        opt,
        max_lr=lr,
        total_steps=steps,
        pct_start=0.1 if steps != 10 else 0.2,
        div_factor=8,
        final_div_factor=18,
    )
    best = math.inf
    history = []
    for epoch in range(epochs):
        model.train()
        for ix in torch.randperm(len(x), device=device).split(batch):
            opt.zero_grad(set_to_none=True)
            with torch.autocast(
                device_type=device.type,
                dtype=torch.bfloat16,
                enabled=gpu and torch.cuda.is_bf16_supported(),
            ):
                logits = model(x[ix].float())
            objective = (loss(task, logits, y[ix]) * w[ix]).mean()
            objective.backward()
            opt.step()
            schedule.step()
        model.eval()
        with torch.no_grad():
            scores = torch.cat([model(part.float()) for part in vx.split(8192)])
            value = (loss(task, scores, vy) * vw).mean().item()
        if not math.isfinite(value):
            raise ValueError("Nonfinite development loss")
        history.append(value)
        print(
            f"{task} seed {seed} epoch {epoch + 1}/{epochs} dev {value:.6f}", flush=True
        )
        if value < best:
            best = value
            state = {k: v.detach().cpu().clone() for k, v in model.state_dict().items()}
    model.load_state_dict(state)
    variant = "temporal" if task == "w" else "current"
    path = out / f"{task}-{variant}-{seed}.npz"
    export(model, path, vx)
    return {
        "file": path.name,
        "best_epoch": history.index(best) + 1,
        "dev": history,
        "fit_rows": len(x),
        "dev_rows": len(vx),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, default=Path("local/counterplay-data"))
    parser.add_argument(
        "--download",
        action="store_true",
        help="Fetch checked examples using the hf CLI",
    )
    parser.add_argument("--out", type=Path, required=True, help="New output directory")
    parser.add_argument(
        "--device",
        choices=["cpu", "cuda"],
        default="cuda" if torch.cuda.is_available() else "cpu",
    )
    parser.add_argument("--task", choices=["world", "attack", "both"], default="both")
    parser.add_argument("--seeds", type=int, nargs="+", default=[391, 392, 393])
    parser.add_argument(
        "--epochs", type=int, help="Override 23 world and 32 attack epochs"
    )
    parser.add_argument(
        "--smoke",
        action="store_true",
        help="First shard per split, one seed, one epoch",
    )
    a = parser.parse_args()
    if (
        a.out.exists()
        or (a.epochs is not None and a.epochs < 1)
        or len(set(a.seeds)) != len(a.seeds)
    ):
        parser.error("Use a fresh output directory, positive epochs and distinct seeds")
    info = prepare(a.data, a.download, a.smoke)
    a.out.mkdir(parents=True)
    device = torch.device(a.device)
    results = []
    for task in {"both": "wa", "world": "w", "attack": "a"}[a.task]:
        train, dev = [
            tuple(t.to(device) for t in load(a.data, info, task, split, a.smoke))
            for split in ("fit", "dev")
        ]
        epochs = 1 if a.smoke else a.epochs or (23 if task == "w" else 32)
        for seed in a.seeds[:1] if a.smoke else a.seeds:
            results.append(fit(task, train, dev, seed, epochs, a.out, device))
        del train, dev
    report = {
        "dataset": DATASET,
        "revision": REVISION,
        "smoke": a.smoke,
        "device": device.type,
        "runs": results,
    }
    (a.out / "training.json").write_text(
        json.dumps(report, indent=2, allow_nan=False), encoding="utf8"
    )


if __name__ == "__main__":
    main()
