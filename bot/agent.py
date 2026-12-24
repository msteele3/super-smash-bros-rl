"""Train a bot from recorded games or let it learn by playing."""

import json
from uuid import uuid4

import torch
from torch import nn

from .controller import pad
from .options import GAMMA, PERIOD, N, execute, scene
from .ppo import Tactics, update

# Mapped Attack, Special, Jump, Guard and Grab. These are not HID button IDs.
BUTTONS = ("A", "B", "X", "ZR", "L")
FORMAT = "singles-v1"


def base_model():
    return nn.Sequential(
        nn.Linear(24 + N, 128),
        nn.Tanh(),
        nn.Linear(128, 64),
        nn.Tanh(),
        nn.Linear(64, 7),
    )


def examples(path, index):
    """Pair the state at t with the selected player's observed input at t+1."""
    prev = None
    with path.open(encoding="utf8") as stream:
        for line in stream:
            row = json.loads(line)
            if row.get("format") != FORMAT:
                raise ValueError(f"Unknown demonstration format in {path}")
            if prev is not None and row["frame"] != prev["frame"] + 1:
                raise ValueError(
                    f"Gap in the recording at frame {row['frame']} in {path}"
                )
            if min(row["stocks"]) == 0:
                if prev is None or stream.readline():
                    raise ValueError("Expected one complete match per file")
                return
            if prev and prev["players"] and row["players"]:
                m, k = prev["players"][index], prev["players"][1 - index]
                label = row["players"][index]
                if label["held"] is not None:
                    x, _, _ = scene(m, k, "finisher")
                    bits = [float(bool(label["held"] & 1 << i)) for i in range(5)]
                    yield x, bits + label["stick"]
            prev = row
    raise ValueError(f"Recording ends before the last stock in {path}")


def imitate(paths, port, epochs):
    net = base_model()
    opt = torch.optim.Adam(net.parameters(), lr=0.002)
    for epoch in range(epochs):
        seen = 0
        for path in paths:
            pairs = list(examples(path, port - 1))
            if not pairs:
                raise ValueError(f"No controller labels in {path}")
            seen += len(pairs)
            x, y = (torch.tensor(a, dtype=torch.float32) for a in zip(*pairs))
            for indices in torch.randperm(len(pairs)).split(256):
                pred = net(x[indices])
                target = y[indices]
                loss = nn.functional.binary_cross_entropy_with_logits(
                    pred[:, :5], target[:, :5]
                )
                loss += nn.functional.mse_loss(pred[:, 5:].tanh(), target[:, 5:])
                if not torch.isfinite(loss):
                    raise ValueError("Invalid demonstration data")
                opt.zero_grad()
                loss.backward()
                opt.step()
        print(f"Epoch {epoch + 1} completed on {seen} examples")
    return net.eval()


class Agent:
    def __init__(self, port, model=None, training=False, base=None):
        self.index = port - 1
        self.training = training
        self.base = base
        self.net = Tactics()
        self.games = 0
        self.tactical = training
        if model:
            data = torch.load(model, map_location="cpu", weights_only=True)
            if data["format"] != FORMAT:
                raise ValueError("Unsupported checkpoint")
            if data["base"] is not None:
                self.base = base_model()
                self.base.load_state_dict(data["base"])
            if data["policy"] is not None:
                self.tactical = True
                self.net.load_state_dict(data["policy"])
                self.games = data["games"]
        if training:
            self.opt = torch.optim.Adam(self.net.parameters(), lr=0.0005)
            if model and data.get("optimizer"):
                self.opt.load_state_dict(data["optimizer"])
        self.reset()

    def reset(self):
        self.last = None
        self.steps = []
        self.prev = None

    def save(self, path):
        path.parent.mkdir(exist_ok=True, parents=True)
        temp = path.with_name(uuid4().hex + ".tmp")
        try:
            torch.save(
                {
                    "format": FORMAT,
                    "games": self.games,
                    "base": self.base.state_dict() if self.base is not None else None,
                    "policy": self.net.state_dict() if self.tactical else None,
                    "optimizer": self.opt.state_dict() if self.training else None,
                },
                temp,
            )
            temp.replace(path)
        finally:
            temp.unlink(missing_ok=True)

    def reward(self, row):
        if self.steps:
            score = 0.0
            for i in (0, 1):
                sign = 1 if i != self.index else -1
                if row["stocks"][i] < self.prev["stocks"][i]:
                    score += sign * 3
                elif row["players"] and self.prev["players"]:
                    score += (
                        sign
                        * 0.005
                        * max(
                            0,
                            row["players"][i]["damage"]
                            - self.prev["players"][i]["damage"],
                        )
                    )
            step = self.steps[-1]
            step[5] += score * GAMMA ** step[6]
            step[6] += 1
        self.prev = row

    @torch.no_grad()
    def act(self, row):
        self.reward(row)
        if not row["players"] or not min(row["stocks"]):
            return pad()
        m, k = row["players"][self.index], row["players"][1 - self.index]
        x, mask, hint = scene(m, k, "finisher")
        base = pad()
        if self.base is not None:
            pred = self.base(torch.tensor(x, dtype=torch.float32))
            base = pad(
                *pred[5:].tanh(),
                buttons=[name for i, name in enumerate(BUTTONS) if pred[i] > 0],
            )
            if not self.tactical:
                return base
        t = row["frame"]
        if self.last is None or t - self.last >= PERIOD or mask[8] != self.off:
            self.last = t
            self.off = mask[8]
            self.op = hint
            if self.tactical:
                dist, value = self.net(
                    torch.tensor(x, dtype=torch.float32),
                    torch.tensor(mask, dtype=torch.bool),
                )
                action = dist.sample() if self.training else dist.probs.argmax()
                self.op = int(action)
                if self.training:
                    self.steps.append(
                        [
                            x,
                            mask,
                            self.op,
                            float(dist.log_prob(action)),
                            float(value),
                            0.0,
                            0,
                        ]
                    )
        return execute(self.op, t - self.last, m, k, base, "finisher")

    def learn(self):
        if not self.training or not self.prev or min(self.prev["stocks"]) != 0:
            raise ValueError("Only completed live games can update PPO")
        stats = update(self.net, self.opt, self.steps)
        self.games += 1
        self.reset()
        return stats
