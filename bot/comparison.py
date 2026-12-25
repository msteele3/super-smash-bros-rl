"""Paired offline CPU stocks. Save the plan before play and retain interrupted starts."""

import json
from pathlib import Path

OPPONENTS = {"bowser": 15, "fox": 7, "kirby": 6, "donkey": 1, "samus": 3, "pikachu": 8}


def schedule(seed):
    jobs = []
    for i, op in enumerate(OPPONENTS):
        order = ["original", "retrained"]
        if i % 2:
            order.reverse()
        for arm in order:
            jobs.append(
                {"index": len(jobs), "opponent": op, "seed": seed + i, "arm": arm}
            )
    return jobs


def save(path, data):
    with path.open("x", encoding="utf8") as stream:
        json.dump(data, stream, sort_keys=True, allow_nan=False)


class Comparison:
    def __init__(self, out, seed, models):
        self.out = Path(out)
        self.jobs = schedule(seed)
        hashes = {arm: m.sha for arm, m in models.items()}
        self.identical = hashes["original"] == hashes["retrained"]
        plan = {"schema": 1, "level": 9, "hashes": hashes, "jobs": self.jobs}
        path = self.out / "schedule.json"
        if not self.out.exists():
            self.out.mkdir(parents=True)
            save(path, plan)
        if json.loads(path.read_bytes()) != plan:
            raise ValueError("Comparison plan or weights changed")
        self.results = []
        for job in self.jobs:
            started = self.path(job, "started")
            result = self.path(job, "result")
            if result.exists():
                row = json.loads(result.read_bytes())
                if (
                    not started.exists()
                    or json.loads(started.read_bytes()) != job
                    or row["job"] != job
                    or row["sha256"] != hashes[job["arm"]]
                    or row["level"] != 9
                    or row["last_frame"] - row["first_frame"] + 1 != row["frames"]
                    or row["stocks"] not in ([1, 0], [0, 1])
                    or job["index"] != len(self.results)
                ):
                    raise ValueError("Inconsistent comparison result")
                self.results.append(row)
            elif started.exists():
                raise ValueError(
                    f"Unresolved started game {job['index']}. Keep the partial comparison."
                )
        self.pending = self.jobs[len(self.results) :]

    def path(self, job, tag):
        return self.out / f"{job['index']:02d}-{tag}.json"

    def start(self, job):
        save(self.path(job, "started"), job)

    def finish(self, row):
        save(self.path(row["job"], "result"), row)
        self.results.append(row)
        print(json.dumps(row), flush=True)

    def summary(self):
        n = len(self.results) // 2
        pairs = self.results[: 2 * n]
        wins = {
            arm: sum(r["stocks"][0] for r in pairs if r["job"]["arm"] == arm)
            for arm in ("original", "retrained")
        }
        return {
            "identical": self.identical,
            "completed": len(self.results),
            "pairs": n,
            "wins": wins,
        }


def measured(rows, result):
    peak = [0.0, 0.0]
    attacks = 0
    for i, row in enumerate(rows, 1):
        if i == 1:
            result["first_frame"] = row["frame"]
        if row["players"]:
            for slot, p in enumerate(row["players"]):
                peak[slot] = max(peak[slot], p["damage"])
            attacks += int(bool((row["players"][0]["held"] or 0) & 3))
        if not min(row["stocks"]):
            result.update(
                frames=i,
                last_frame=row["frame"],
                stocks=list(row["stocks"]),
                peak_damage=peak,
                attack_button_frames=attacks,
            )
        yield row
