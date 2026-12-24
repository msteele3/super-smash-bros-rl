"""Read one frame for Counterplay Mario.

Offsets here refer to bytes in the recorder’s v121 file format.
The policy uses movement from both fighters and controls from Mario.
"""

import json
from functools import cache
from pathlib import Path
from struct import unpack_from

from ..journal import HEADER, MASK
from ..journal import OBJECTS as PAYLOAD

FMAP, VERSION = 0x50414D46, 121


def require(condition, message):
    if not condition:
        raise ValueError(message)


@cache
def labels():
    t = json.loads(Path(__file__).with_name("features.json").read_bytes())
    for k in ("fighter", "article", "situation", "terms"):
        t[k] = {int(i): name for i, name in t[k].items()}

    # Preserve distinct motion changes even for actions in the same feature class.
    for k in ("motions", "status"):
        t[k] = {i: category(value, i) for value, ids in t[k].items() for i in ids}
    return t


def category(value, number):
    if value and "#" in value:
        return f"{value}:{number}"
    return value


def _scores(raw, ready):
    valid, mask, rule, clones, *fields = unpack_from("<4I32i", raw, 344)
    require(
        valid in (0, 1)
        and bool(mask) == bool(valid)
        and not mask & ~255
        and not clones & ~mask
        and (not valid or ready),
        "Invalid scoreboard.",
    )
    board = []
    for seat in range(8):
        if mask & (1 << seat):
            stock, deaths, self_destructs, kos = fields[seat * 4 : seat * 4 + 4]
            *award, sd = unpack_from("<8iI", raw, 488 + 36 * seat)
            require(sd <= 1 and sum(award) == kos, "Invalid KO awards.")
            board.append(
                {
                    "entry": seat,
                    "rule_id": rule,
                    "remaining_stocks": stock,
                    "deaths": deaths,
                    "self_destructs": self_destructs,
                    "credited_kos": kos,
                    "ditto_slot": bool(clones & (1 << seat)),
                }
            )
    return board


def _segments(p, no, nb, nl):
    nh, nv, nn = unpack_from("<3I", p, 84)
    (
        pairs,
        _,
        queries,
        _,
        joints,
        _,
        changes,
        _,
        writes,
        extra,
        _,
        _,
        filters,
        _,
        cliffs,
        _,
    ) = unpack_from("<16I", p, 136)
    counts = (
        no,
        nb,
        nh,
        nl,
        nv,
        nn,
        pairs,
        queries,
        joints,
        changes,
        writes,
        extra,
        filters,
        cliffs,
    )
    limits = (128, 256, 384, 512, 128, 128, 256, 256, 512, 256, 128, 256, 512, 128)
    require(
        all(n <= m for n, m in zip(counts, limits)), "Recorder count exceeds schema."
    )
    strides = (2736, 312, 248, 56, 280, 656, 328, 40, 32, 144, 104, 96, 64, 152)
    starts = []
    at = PAYLOAD
    for n, stride in zip(counts, strides):
        starts.append(range(at, at + n * stride, stride))
        at += n * stride
    require(at + 8 == len(p), "Incorrect v121 packet size.")
    return starts[0], starts[1], starts[3], starts[4]


def _fighter(p, start, actor, vx, vy, shield, jumps, maximum, table, own_entry):
    (
        obj,
        kind,
        _,
        _,
        entry,
        _,
        status,
        situation,
        motion,
        x,
        y,
        _,
        lr,
        damage,
        anim,
        rate,
        _,
        _,
        stop,
    ) = actor
    identity, _, _, _ = unpack_from("<IIii", p, start + 1224)
    require(identity in (0, 1, 3, 5, 7), "Bad fighter identity.")
    name = table["fighter"].get(kind, "unknown")
    status_name = (
        category(table["exceptions"].get(name, {}).get(str(status)), status)
        if str(status) in table["exceptions"].get(name, {})
        else table["status"].get(status)
    )
    _, ground, _, _, _, _, bx, by, *_ = unpack_from("<4I8f", p, start + 112)
    timing, hit, _, _, reaction, _ = unpack_from("<I3i2f", p, start + 280)
    count, disagree, terms = unpack_from("<II256s", p, start + 304)
    names = []
    if timing & 128:
        require(count <= 256, "Too many transition terms.")
        if not disagree:
            names = [
                table["terms"][i]
                for i, b in enumerate(terms[:count])
                if i in table["terms"] and not b & 24 and b & (4 if b & 2 else 1)
            ]
    available, total, _, _, _, reserved = unpack_from("<I5i", p, start + 912)
    require(not reserved and not available & ~7, "Bad hit status.")
    final = unpack_from("<I", p, start + 1304)[0]
    b = {
        "entry": entry,
        "id": obj,
        "kind": kind,
        "kind_name": name,
        "status": status,
        "status_name": status_name,
        "motion": motion,
        "motion_name": table["motions"].get(motion),
        "position": [x, y],
        "speed": [vx, vy],
        "facing": lr,
        "damage": damage,
        "animation": anim,
        "animation_rate": rate,
        "shield_health": shield,
        "jumps_remaining": maximum - jumps if 0 <= jumps <= maximum else None,
        "situation": situation,
        "situation_name": table["situation"].get(situation),
        "sub_fighter": bool(identity & 2),
        "stopped": bool(stop),
        "passable_ground": bool(ground & 1 and ground & 2),
        "cancel_enabled": (timing & 96) == 96,
        "hit_stop_real_frame": hit if timing & 1 else None,
        "damage_reaction_frame": reaction if timing & 16 else None,
        "enabled_named_transition_terms": names,
        "transition_term_disagreements": bool(timing & 128 and disagree),
        "body_hit_state": {
            "total_status": total,
            "xlu_flag": bool(available & 2),
            "invincible_flag": bool(available & 4),
        }
        if available & 1
        else {},
        "final_smash": {"available": bool(final & 16)} if final & 2 else {},
        "slots": [],
    }
    if entry == own_entry and not identity & 2:
        valid, held = unpack_from("<II", p, start + 1008)
        if valid == 1:
            b["control"] = {"held": held}
        valid, age, _, zero, window, rapid, _, speed_limit = unpack_from(
            "<IBBHiiff", p, start + 1264
        )
        require(not zero and not valid & ~7, "Invalid tech state.")
        b["tech_input"] = {
            "guard_trigger_count": age if valid & 1 else None,
            "trigger_frames": window if valid & 2 else None,
            "no_rapid_frames": rapid if valid & 2 else None,
            "invalid_speed": speed_limit if valid & 2 else None,
            "exclusion_flag": bool(valid & 4) if valid & 2 else None,
        }
        if ground & 1:
            b["_bottom"] = (bx, by)
    return b


def _floors(raw, lines, xy):
    hits = []
    x, y = xy
    for at in lines:
        flags, ax, ay, bx, by = unpack_from("<I4f", raw, at + 12)
        if flags & 8 and ax != bx and min(ax, bx) <= x <= max(ax, bx):
            height = ay + (by - ay) * ((x - ax) / (bx - ax))
            if height <= y:
                hits.append({"y": height, "distance": y - height})
    return sorted(hits, key=lambda h: h["distance"])


def decode(raw, *, own_entry=0):
    """Decode both fighters and the controls for the selected port."""
    require(own_entry in (0, 1), "Choose a singles seat.")
    require(len(raw) >= PAYLOAD + 8, "Short fighter record.")
    magic, ver, size, flags, session, frame, timer, no, nb, nl = HEADER.unpack_from(raw)
    require(
        (magic, ver, size) == (FMAP, VERSION, len(raw))
        and unpack_from("<Q", raw, size - 8)[0] == (frame ^ MASK),
        "Invalid fighter record.",
    )
    phase = unpack_from("<I", raw, 128)[0]
    require(phase == 0, "Expected fighter end.")
    objects, boxes, lines, volumes = _segments(raw, no, nb, nl)
    ready = bool(flags & 1)
    stage = unpack_from("<i", raw, 80)[0]
    begin, collision = unpack_from("<QQ", raw, 96)
    end = unpack_from("<Q", raw, 120)[0]
    row = {
        "session": session,
        "frame": frame,
        "ready": ready,
        "stage_id": stage,
        "remaining_frames": timer,
        "object_begin_count": begin,
        "collision_pass_count": collision,
        "fighter_end_count": end,
        "entry_scoreboard": _scores(raw, ready),
        "incomplete_flags": flags & ~1,
        "banks": {},
        "article_owners": {},
        "hitboxes": [],
    }
    if not ready:
        return row
    table = labels()
    for o in objects:
        a = unpack_from("<4I4iQ9fI", raw, o)
        obj, kind, category = a[:3]
        vx, vy, shield, _, jumps, limit, *_ = unpack_from("<4f3iI", raw, o + 80)
        if category == 0:
            require(obj not in row["banks"], "Duplicate fighter ID.")
            row["banks"][obj] = _fighter(
                raw, o, a, vx, vy, shield, jumps, limit, table, own_entry
            )
        if category == 1:
            owner, _, _, valid = unpack_from("<IiiI", raw, o + 160)
            terrain = unpack_from("<I", raw, o + 584)[0]
            row["article_owners"][obj] = {
                "category": 1,
                "kind_name": table["article"].get(kind),
                "motion_name": table["motions"].get(a[8]),
                "position": list(a[9:11]),
                "animation": a[14],
                "speed": [vx, vy],
                "stopped": bool(a[18]),
                "team_owner_raw": owner if valid else None,
                "slots": [],
                "terrain_attached": (terrain & 3) == 3,
            }
    for b in boxes:
        owner, slot = unpack_from("<II", raw, b)
        radius, power = unpack_from("<ff", raw, b + 24)
        fields = unpack_from("<3i3fQihH8BII", raw, b + 248)
        row["hitboxes"].append(
            {
                "owner": owner,
                "power": power,
                "radius": radius,
                "attack_rules": {
                    "targets_fighters": bool(fields[9] & 1),
                    "flags": ["reflector"] if fields[18] & 4 else [],
                },
            }
        )
        if owner in row["banks"]:
            row["banks"][owner]["slots"].append(slot)
        if owner in row["article_owners"] and not flags & 12:
            row["article_owners"][owner]["slots"].append(slot)
    guards = set()
    for v in volumes:
        owner, kind, group = unpack_from("<3I", raw, v)
        if kind == 2 and group == 0:
            guards.add(owner)
    for obj, b in row["banks"].items():
        b["guard_active"] = not flags & (2 | 16 | 128) and obj in guards
        bottom = b.pop("_bottom", None)
        if bottom and not flags & 64:
            b["floors_below"] = _floors(raw, lines, bottom)
    return row
