"""Tactical policy, per-frame credit assignment and clipped PPO update."""

import numpy as np
import torch
from torch import nn
from torch.distributions import Categorical

from .options import GAMMA, LAMBDA, N


class Tactics(nn.Module):
    def __init__(
        self,
        memory_width=0,
        hint_gain=None,
        air_drift=False,
        forecast_coef=None,
        contact_fit=None,
    ):
        super().__init__()
        self.register_buffer("forecast_coef", forecast_coef)
        self.register_buffer("contact_fit", contact_fit)
        self.contact_gain = (
            nn.Parameter(torch.zeros(())) if contact_fit is not None else None
        )
        self.encoder_width = 24 + N + (3 if forecast_coef is not None else 0)
        self.encoder = nn.Sequential(
            nn.Linear(24 + N, 96), nn.Tanh(), nn.Linear(96, 64), nn.Tanh()
        )
        self.forecast_weight = (
            nn.Parameter(torch.zeros(96, 3)) if forecast_coef is not None else None
        )
        self.air_drift = air_drift
        self.actor = nn.Linear(64, N + int(air_drift))
        self.value = nn.Linear(64, 1)
        self.memory = nn.Linear(memory_width, 64, bias=False) if memory_width else None
        self.register_buffer(
            "hint_gain", None if hint_gain is None else torch.tensor(float(hint_gain))
        )
        self.use_hint = hint_gain != 0
        if self.memory is not None:
            nn.init.zeros_(self.memory.weight)
        with torch.no_grad():
            self.actor.weight.zero_()
            self.actor.bias.fill_(-0.5)
            self.actor.bias[0] = 1.1

    def forward(self, x, mask):
        hints = x[..., 24 : 24 + N]
        features = (
            x[..., : 24 + N]
            if self.use_hint
            else torch.cat([x[..., :24], torch.zeros_like(hints)], -1)
        )
        if self.forecast_coef is not None:
            first = self.encoder[0](features) + nn.functional.linear(
                x[..., 24 + N : self.encoder_width], self.forecast_weight
            )
            h = self.encoder[2](first.tanh()).tanh()
        else:
            h = self.encoder(features)
        if self.memory is not None:
            memory = (
                x[..., self.encoder_width : -1]
                if self.contact_fit is not None
                else x[..., self.encoder_width :]
            )
            h = h + self.memory(memory).tanh()
        if self.air_drift:
            hints = nn.functional.pad(hints, (0, 1))
        logits = (
            self.actor(h) + (2.35 if self.hint_gain is None else self.hint_gain) * hints
        )
        if self.contact_fit is not None:
            change = torch.zeros_like(logits)
            change[..., 5] = self.contact_gain.tanh() * x[..., -1]
            logits = logits + change
        return Categorical(logits=logits.masked_fill(~mask, -1e8)), self.value(
            h
        ).squeeze(-1)

    @classmethod
    def from_weights(cls, state):
        net = cls(
            state["memory.weight"].shape[1] if "memory.weight" in state else 0,
            float(state["hint_gain"]) if "hint_gain" in state else None,
            state["actor.bias"].numel() == N + 1,
            state.get("forecast_coef"),
            state.get("contact_fit"),
        )
        net.load_state_dict(state)
        return net


def update(net, opt, steps):
    if not steps:
        raise ValueError("Missing rollout")
    features, masks, actions, probabilities, v, r, d = map(np.array, zip(*steps))
    gae = np.zeros_like(v)
    g = nv = 0.0
    for i in reversed(range(len(v))):
        g = r[i] + GAMMA ** d[i] * nv - v[i] + (GAMMA * LAMBDA) ** d[i] * g
        gae[i] = g
        nv = v[i]
    x, mask, a, old, adv, target = map(
        torch.as_tensor,
        (
            features.astype("f"),
            masks,
            actions,
            probabilities.astype("f"),
            gae.astype("f"),
            (gae + v).astype("f"),
        ),
    )
    adv = (adv - adv.mean()) / (adv.std(unbiased=False) + 1e-6)
    with torch.no_grad():
        d, _ = net(x, mask)
        mismatch = float((d.log_prob(a) - old).abs().max())
        if mismatch > 0.002:
            raise ValueError(f"Off-policy rollout log probability mismatch {mismatch}")
    for _ in range(3):
        for idx in torch.randperm(len(x)).split(256):
            d, value = net(x[idx], mask[idx])
            ratio = (d.log_prob(a[idx]) - old[idx]).exp()
            surrogate = torch.minimum(
                ratio * adv[idx], ratio.clamp(0.85, 1.15) * adv[idx]
            )
            loss = (
                -surrogate.mean()
                + 0.5 * (value - target[idx]).square().mean()
                - 0.008 * d.entropy().mean()
            )
            if not torch.isfinite(loss):
                raise RuntimeError("Nonfinite PPO objective")
            opt.zero_grad()
            loss.backward()
            nn.utils.clip_grad_norm_(net.parameters(), 0.5)
            opt.step()
    with torch.no_grad():
        d, _ = net(x, mask)
        change = d.log_prob(a) - old
        return {
            "samples": len(x),
            "old_logp_max_error": mismatch,
            "kl": float((change.exp() - 1 - change).mean()),
            "loss": float(loss.detach()),
        }
