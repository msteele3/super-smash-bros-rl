"""Read fighter state and scores from the recorder’s v121 frame log."""

import math
import struct
import time
import zlib
from contextlib import contextmanager

HEADER = struct.Struct("<IIIIQQIIII")
SCORE = 192 + 8 + 144
OBJECTS = SCORE + 432
STRIDE = 2736
MASK = (1 << 64) - 1


def hash40(name):
    return len(name) << 32 | zlib.crc32(name.encode())


MOTIONS = {
    hash40(name): name
    for name in (
        "cliff_wait",
        "cliff_catch",
        "guard",
        "guard_on",
        "guard_damage",
        "catch_pull",
        "catch_wait",
        "catch_attack",
        "catch_dash_pull",
        "attack_air_hi",
        "attack_air_n",
        "attack_air_f",
        "attack_air_b",
        "attack_air_lw",
        "attack_11",
        "attack_s4_s",
        "attack_hi4",
        "attack_lw4",
        "special_air_lw",
        "special_lw_to_air",
        "landing_air_n",
        "landing_air_f",
        "landing_air_b",
        "landing_air_hi",
        "landing_air_lw",
    )
}


def fighter(data, start):
    def read(fmt, offset):
        return struct.unpack_from("<" + fmt, data, start + offset)

    kind, category = read("II", 4)
    entry, _, status, situation, motion = read("iiiiQ", 16)
    if category or entry not in (0, 1) or read("I", 1224)[0] & 2:
        return None
    x, y, _, facing, damage, _, _, lx, ly = read("9f", 40)
    stopped, vx, vy = read("Iff", 76)
    used, limit = read("ii", 96)
    valid, held = read("II", 1008)
    rx, ry = read("ff", 1056)
    (reaction,) = read("f", 296)
    if not all(
        math.isfinite(v)
        for v in (x, y, facing, damage, lx, ly, vx, vy, rx, ry, reaction)
    ):
        raise ValueError("Nonfinite fighter data")
    name = MOTIONS.get(motion & 0xFFFFFFFFFF, "")
    return entry, {
        "kind": kind,
        "position": [x, y],
        "facing": facing,
        "damage": damage,
        "speed": [vx, vy],
        "situation_name": {0: "ground", 1: "cliff", 2: "air"}.get(situation, "other"),
        "status": status,
        "status_name": "damage" if reaction > 0 else name,
        "motion_name": name,
        "stopped": bool(stopped),
        "damage_reaction_frame": reaction,
        "guard_active": name.startswith("guard"),
        "passable_ground": bool(read("I", 116)[0] & 2),
        "jumps_remaining": max(0, limit - used),
        "held": held if valid else None,
        "stick": [lx, ly],
        "sub_stick": [rx, ry],
    }


def packet(stream, observe=None):
    """Read a committed packet or rewind on a partial tail."""
    start = stream.tell()
    raw = stream.read(HEADER.size)
    if len(raw) != HEADER.size:
        stream.seek(start)
        return None
    magic, version, size, flags, session, frame, _, count, boxes, lines = HEADER.unpack(
        raw
    )
    if (
        magic != 0x50414D46
        or version != 121
        or count > 128
        or boxes > 256
        or lines > 512
        or not OBJECTS + count * STRIDE + 8 <= size <= 1024 * 1024
    ):
        raise ValueError(f"Invalid native v121 packet at byte {start}")
    data = raw + stream.read(size - len(raw))
    if len(data) < size:
        stream.seek(start)
        return None
    if struct.unpack_from("<Q", data, size - 8)[0] != frame ^ MASK:
        raise ValueError("Invalid frame trailer")
    if struct.unpack_from("<I", data, 128)[0]:
        raise ValueError("Open frame-map.bin to read fighter updates.")
    valid, entries, rule, copies = struct.unpack_from("<4I", data, SCORE)
    (stage,) = struct.unpack_from("<i", data, 80)
    if not flags & 1:
        return session, frame, None
    if not valid:
        return session, frame, None
    if stage != 0 or rule != 1 or entries != 3 or copies:
        raise ValueError(
            "Select two-player stock singles on Battlefield, without items"
        )
    if flags & (2 | 16):
        raise ValueError("Incomplete fighter capture")
    stocks = [struct.unpack_from("<i", data, SCORE + 16 + i * 16)[0] for i in (0, 1)]
    if min(stocks) < 0:
        raise ValueError("Invalid stock counts")
    deaths = [struct.unpack_from("<i", data, SCORE + 20 + i * 16)[0] for i in (0, 1)]
    if observe is not None and min(stocks):
        observe(data)
    actors = {}
    for i in range(count):
        result = fighter(data, OBJECTS + i * STRIDE)
        if result is None:
            continue
        entry, body = result
        if entry in actors:
            raise ValueError("Ambiguous fighter identity")
        actors[entry] = body
    return (
        session,
        frame,
        {
            "frame": frame,
            "stocks": stocks,
            "deaths": deaths,
            "players": [actors[0], actors[1]] if len(actors) == 2 else [],
        },
    )


def current(root):
    ref = (root / "current-run.bin").read_bytes()
    if len(ref) != 16:
        raise ValueError("Create continuous-journal.on and restart the game.")
    session, check = struct.unpack("<QQ", ref)
    folder = root / f"run-{session:016x}"
    if session ^ check != MASK or not (folder / "frame-map.registered").is_file():
        raise ValueError("Check that the recorder loaded and created a new run folder.")
    return folder / "frame-map.bin"


@contextmanager
def capture(root):
    """Start at the end of the current file so earlier matches stay out of this one."""
    path = current(root)
    marker = root / "frame-map.on"
    with path.open("rb", buffering=0) as stream:
        stream.seek(0, 2)
        marker.touch(exist_ok=False)
        try:
            yield stream
        finally:
            marker.unlink(missing_ok=True)


def match(stream, timeout=300, live=True, observe=None):
    """Read one game through the final score, even if the losing fighter disappears."""
    previous = None
    deadline = time.monotonic() + timeout
    while True:
        if live and time.monotonic() > deadline:
            raise TimeoutError(
                "Timed out waiting for the match. Check the game and the path in --root."
            )
        event = packet(stream, observe)
        if event is None:
            if not live:
                raise ValueError("No complete game with a last stock in this journal")
            time.sleep(0.002)
            continue
        session, frame, row = event
        if previous is None:
            if (
                not row
                or not row["players"]
                or min(row["stocks"]) == 0
                or any(row["deaths"])
            ):
                continue
            if (
                any(p["damage"] != 0 for p in row["players"])
                or row["stocks"][0] != row["stocks"][1]
            ):
                continue
        else:
            if (session, frame) != (previous[0], previous[1] + 1):
                raise ValueError("Discontinuous session or frame sequence")
            if not row:
                raise ValueError("Game ended without a verified last stock")
            if any(
                old - new not in (0, 1) for old, new in zip(previous[2], row["stocks"])
            ):
                raise ValueError("Inconsistent stock transition")
            if min(row["stocks"]) == 0:
                if max(row["stocks"]) == 0:
                    raise ValueError(
                        "Both fighters lost their last stock on the same frame."
                    )
                loser = row["stocks"].index(0)
                if (
                    row["deaths"][loser] != previous[3][loser] + 1
                    or row["stocks"][1 - loser] != previous[2][1 - loser]
                ):
                    raise ValueError("Unconfirmed last stock")
                yield row
                return
        previous = (session, frame, row["stocks"], row["deaths"])
        deadline = time.monotonic() + min(10, timeout)
        yield row
