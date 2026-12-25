"""Run the demo Mario policy (pass21) on either port."""

import secrets

from .frames import decode
from .policy import Agent


class Counterplay:
    def __init__(self, port, seed=None, predictors=None):
        self.entry = port - 1
        self.seed = seed
        self.policy = Agent({"rhythm": True})
        if predictors is not None:
            self.policy.wnets = predictors.world
            self.policy.anets = predictors.actions

    def reset(self):
        seed = self.seed if self.seed is not None else secrets.randbelow(2147483599) + 1
        self.policy.setup(seed, {}).begin_episode(0)
        self.current = None
        print(f"Counterplay Mario on P{self.entry + 1}, seed {seed}", flush=True)

    def observe(self, packet):
        self.current = decode(packet, own_entry=self.entry)

    def act(self, row):
        if not min(row["stocks"]) or not row["players"]:
            return None
        state = self.current
        if state is None or state["frame"] != row["frame"]:
            raise ValueError("Missing native Counterplay observation")
        self.current = None
        # The original policy uses seat zero for Mario. Object IDs stay unchanged.
        if self.entry:
            for body in state["banks"].values():
                body["entry"] = 1 - body["entry"]
        own = next(
            b
            for b in state["banks"].values()
            if b["entry"] == 0 and not b["sub_fighter"]
        )
        if own["kind"] != 0 or row["stocks"] != [1, 1] or "control" not in own:
            raise ValueError(
                "Counterplay requires one stock and Mario on the selected port"
            )
        action = self.policy.act(state)
        if action == "idle":
            return (0, 0, (), 0, 0)
        return (*action["left"], tuple(action["buttons"]), *action["right"])
