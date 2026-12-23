"""Controller options shared by the PPO selector and lightweight scouting worker."""

import numpy as np

from .controller import pad

MOVES = (
    "delegate",
    "approach",
    "fireball",
    "forward_smash",
    "up_smash",
    "nair",
    "shield",
    "hold_edge",
    "recover",
    "drop_platform",
    "up_b",
)
N = len(MOVES)
PERIOD = 10
GAMMA = 0.999
LAMBDA = 0.991


def scene(m, k, style, forecast_x=None):
    lead, anti_air, smash, fireball, edge = 8, 16, 24, 33, 51
    x, y = m["position"][:2]
    u, v = k["position"][:2]
    dx, dy = u - x, v - y
    face = m["facing"]
    side = 1 if dx >= 0 else -1
    ground = m["situation_name"] == "ground"
    off = not ground and (abs(x) > 79 or y < -3)
    ms = m["status_name"] or ""
    ks = k["status_name"] or ""
    free = not m["stopped"] and (m["damage_reaction_frame"] or 0) <= 0
    near = abs(dx) < 23
    airborne = k["situation_name"] == "air"
    dropped = ground and m.get("passable_ground") and dy < -9
    vx, vy = m["speed"]
    kx, ky = k["speed"]
    legal = [
        True,
        not off,
        not off and abs(dx) > 15,
        ground and abs(dx) < 36 and abs(dy) < 18,
        ground and abs(dx) < 25 and -6 < dy < 33,
        not off and abs(dx) < 33 and abs(dy) < 30,
        ground and near,
        ground,
        off,
        bool(dropped),
        not off and abs(dx) < 14 and 0 < dy < 24,
    ]
    safe = ground or abs(x) < 72 and y >= 0
    if off:
        hint = 8
    elif dropped:
        hint = 9
    elif not free or ms.startswith(("cliff", "catch", "throw")):
        hint = 0
    elif ground and abs(dx) < 17 and -4 < dy < 26 and (airborne or abs(dx) < 8):
        hint = 4
    elif ground and abs(dx) < 24 and abs(dy) < 14:
        hint = 3
    elif not ground and near and abs(dy) < 18:
        hint = 5
    elif style == "ledge" and ground and abs(x) < 56 and abs(dx) > 32:
        hint = 7
    elif abs(dx) > 25 and abs(dy) < 21 and (style == "ledge" or abs(dx) < 60):
        hint = 2
    else:
        hint = 1
    if style in ("ambush", "finisher", "landing", "reserve") and not off:
        projected = dx + lead * (kx - vx) if forecast_x is None else forecast_x
        charged = (m.get("final_smash") or {}).get("available")
        if dropped:
            hint = 9
        elif charged and side == face and -8 < dy < 23:
            hint = 2
            legal[2] = True
        elif ground and abs(projected) < anti_air and -4 < dy < 27:
            hint = 4
        elif ground and abs(projected) < smash and abs(dy) < 12 and side == face:
            hint = 3
        elif ground and abs(dx) < 22 and abs(dy) < 18:
            hint = 6
        elif not ground and near and abs(dy) < 21:
            hint = 5
        elif ground and abs(x) < edge and abs(dx) > 37:
            hint = 7
        elif abs(dx) > fireball and abs(dy) < 22:
            hint = 2
        else:
            hint = 1
        if style in ("finisher", "landing", "reserve") and ground and free:
            if k["guard_active"] and abs(dx) < 14 and abs(dy) < 11:
                hint = 6
            elif (
                abs(u) > 77
                and abs(u - x) < 23
                and -18 < dy < 12
                or k["damage"] > 72
                and abs(dx) < 26
                and abs(dy) < 11
                and side == face
            ):
                hint = 3
            elif k["damage"] > 60 and dy > 12 and abs(projected) < 14:
                hint = 4
        if style == "landing" and ground and free and not charged:
            motion = k["motion_name"] or ""
            descending = airborne and (ky < -0.25 or "special_air_lw" in motion)
            if descending and 4 < dy < 38 and abs(projected) < 23:
                legal[6] = True
                hint = 6
            elif motion.startswith("landing_air") and abs(dx) < 13 and abs(dy) < 11:
                legal[10] = True
                hint = 10
            elif airborne and dy > 27 and abs(dx) < 27:
                hint = 7
        if style == "reserve" and not ground and abs(x) > 62 and y < 19 and x * vx > 0:
            legal[2] = False
            legal[8] = True
            hint = 8
    if not legal[hint]:
        hint = 0
    obs = [
        x / 80,
        y / 64,
        dx / 80,
        dy / 50,
        face,
        side,
        float(ground),
        float(airborne),
        float(off),
        float(free),
        vx / 4,
        vy / 4,
        kx / 4,
        ky / 4,
        m["damage"] / 120,
        k["damage"] / 120,
        (m["jumps_remaining"] or 0) / 2,
        float(bool(k["guard_active"])),
        float(bool(m["guard_active"])),
        float((k["motion_name"] or "").startswith("attack")),
        float(ms.startswith("damage")),
        float(ks.startswith("damage")),
        float(abs(u) > 75),
        float(safe),
    ]
    return obs + [float(i == hint) for i in range(N)], legal, hint


def execute(op, age, m, k, base, style="finisher"):
    airborne_attack_only = m["situation_name"] == "air"
    x, y = m["position"][:2]
    u, v = k["position"][:2]
    side = 1 if u > x else -1
    if (
        style in ("ambush", "finisher", "landing", "reserve")
        and m["status_name"] == "cliff_wait"
    ):
        return pad(-np.sign(x), buttons=["X"])
    if style == "landing" and op == 7 and v - y > 24 and abs(u - x) < 30:
        # Stay grounded underneath a high Kirby. Clear the projected landing lane
        # while preserving room behind Mario at the stage boundary.
        away = -side if abs(x) < 57 or side * x > 0 else -np.sign(x)
        return pad(float(away) * 0.74)
    if style == "reserve" and op == 8:
        target = (80 if x >= 0 else -80) if y < -6 else (66 if x >= 0 else -66)
        steer = float(np.clip((target - x) / 10, -1, 1))
        if m["jumps_remaining"] and y < 15:
            return pad(steer, buttons=["X"] if age in (1, 2, 3, 4) else [])
        if y < -19 and (abs(x - target) < 30 or y < -42):
            return pad(steer * 0.55, 1, ["B"])
        return pad(steer)
    if style in ("finisher", "landing", "reserve"):
        if m["status_name"] in (
            "catch_pull",
            "catch_wait",
            "catch_attack",
            "catch_dash_pull",
        ):
            return pad(float(np.sign(x)) if abs(x) > 35 else -m["facing"])
        if op == 6 and k["guard_active"] and abs(u - x) < 14:
            return pad(buttons=["L"] if age < 4 else [])
        if op == 3 and abs(u) > 77 and -18 < v - y < 7:
            return pad(0, -1, ["A"]) if 2 <= age < 7 else pad()
        if (
            op == 5
            and m["situation_name"] == "air"
            and (k["motion_name"] or "").startswith("attack")
            and (v - y) > 9
        ):
            return pad(-side * 0.65)
    if op == 0:
        return base
    if op == 1:
        toward = side if abs(u - x) > 7 and (abs(x) < 71 or side * x < 0) else 0
        return pad(toward, buttons=["X"] if v - y > 18 and age < 3 else [])
    if op == 2:
        return pad(
            side * 0.35 if m["facing"] != side and age < 2 else 0,
            buttons=["B"] if 2 <= age < 5 else [],
        )
    if op in (3, 4):
        if age in (0, 1):
            return pad()
        if age < 7:
            return pad(side if op == 3 else 0, 1 if op == 4 else 0, ["A"])
        return pad()
    if op == 5:
        buttons = ["A"] if airborne_attack_only else ["X", "A"]
        return pad(side * 0.25, buttons=buttons if age in (1, 2, 3) else [])
    if op == 6:
        return pad(buttons=["ZR"])
    if op == 7:
        target = 60 if x >= 0 else -60
        return pad(float(np.sign(target - x)) * 0.8 if abs(target - x) > 4 else 0)
    if op == 8:
        inward = -1 if x >= 0 else 1
        if y < -20 and (not m["jumps_remaining"] or y < -38):
            return pad(0.45 * inward, 1, ["B"])
        return pad(inward, buttons=["X"] if (y < 6 and age in (1, 2, 3)) else [])
    if op == 9:
        return pad(0, -1 if age < 6 else 0)
    return pad(0, 1, ["B"] if age in (1, 2, 3) else [])
