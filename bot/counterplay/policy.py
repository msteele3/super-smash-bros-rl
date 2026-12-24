"""Forecast-guided Mario controller with explicit state-dependent options and interruptible movement."""

from .paths import OUT
import random
from .motor import sign, limit, guard, valid, RouteMotor, pad
from .networks import Runtime
from .signals import Window, CLASSES
from .samples import AID
from .reach import Reach
from .prior import Prior
from .awareness import Swings, Windows, missile
from .rival_landing import Landing
from .rival import Rival
from .rival_grab import Catch
from .rival_glide import Glide
from .rival_rise import Rise
from .rival_meter import Meter

DEFAULTS = dict(
    world=["temporal-391", "temporal-392", "temporal-393"],
    actions=["current-391", "current-392", "current-393"],
    danger=0.21,
    guard_time=6,
    guard_long=20,
    grab_bonus=0.05,
    smash_bonus=0.05,
    air_bonus=0.05,
    pace=1.0,
    threshold=0.065,
    initiative=1.0,
    mix=0.04,
    spacing=1.0,
    keep_center=0.0,
    fire=0.19,
    anti_air=0.05,
    risk=0.47,
    diversity=0.065,
    avoid_bait=0.0,
    evade=True,
    evade_net=0.49,
    coach=0.112,
    stale=0.18,
    routes=True,
    conversion=0.17,
    windows=True,
    drills=True,
    volley=True,
    fire_risk=0.10,
    tech=True,
    reach_limit=23.25,
    fast_cape=True,
    rhythm=False,
)


def mean_net(models, x):
    out = models[0].predict(x)
    for other in models[1:]:
        out += other.predict(x)
    return out / len(models) if len(models) > 1 else out


def grounded(m):
    return m["situation_name"] == "ground"


def has(m, s):
    return bool((m.get("control") or {}).get("held", 0) & s)


def ledge(p):
    return (
        abs(p["position"][0]) > 76
        or p["position"][1] < -3
        or (p["status_name"] or "").startswith("cliff")
    )


def fast_cape(row, m, arrival, ident):
    """At high projectile speed the normal distance band is too close to react."""
    if ident is None or not 9.25 <= arrival <= 17.5:
        return False
    article = row["article_owners"][ident]
    vx, vy = article["speed"]
    dx = (article["position"][0] - m["position"][0]) * m["facing"]
    dy = article["position"][1] - m["position"][1]
    if not (
        abs(vx) > 2.3 and 37 <= dx <= 56 and -0.8 < dy < 15 and -3 < dy + vy * 4 < 18
    ):
        return False
    if article.get("terrain_attached"):
        return False
    return any(
        box["owner"] == ident
        and box["power"] >= 5.0
        and "reflector" in (box.get("attack_rules") or {}).get("flags", ())
        for box in row["hitboxes"]
    )


class Agent:
    hold_unchanged = rich_state = final_state = True

    def __init__(self, config):
        self.c = DEFAULTS | config
        self.wnets = [Runtime(OUT / "models" / f"w-{f}.npz") for f in self.c["world"]]
        self.anets = [Runtime(OUT / "models" / f"a-{f}.npz") for f in self.c["actions"]]
        self.reach = Swings() if self.c["drills"] else Reach()
        self.windows = Windows() if self.c["windows"] else None
        self.coach = Prior() if self.c["coach"] else None
        self.rival = Rival()
        self.catching = Catch()
        self.rise = Rise()
        self.cadence = None
        if self.c["rhythm"]:
            from .cadence import Cadence

            self.cadence = Cadence()

    def setup(self, seed, job):
        self.opening_seed = seed
        self.rng = random.Random(seed)
        return self

    def begin_episode(self, entry):
        if entry != 0:
            raise ValueError("Use P1")
        self.exchange = Approach(self.opening_seed)
        self.neutral = Neutral(self.opening_seed)
        self.w = Window()
        self.motor = RouteMotor(self.c["routes"])
        self.last_hit = -200
        self.last_taken = -200
        self.last_fire = -500
        self.last_type = ""
        self.prev = (0.0, 0.0)
        self.was_m = ""
        self.was_k = ""
        self.last_attack = ""
        self.episode_start = None
        self.prev_air = False
        self.carry = (0.0, -100)
        self.jump_until = -1
        self.side = -1
        self.delay_fire = -1
        self.trace = []
        self.target = None
        self.trigger_frame = -1
        self.turn_until = -1
        self.evade_at = -200
        self.evade_side = 0
        self.seen_intent = -200
        self.sequence = ""
        self.streak = 0
        self.misses = 0
        self.last_cape = -200
        self.projectile = None
        self.projectile_seen = -200
        self.landing = Landing()
        self.platform_try = -200
        self.platform_age = 0
        self.platform_exit = 0
        self.rival.begin(self.motor)
        self.glide = Glide(7.0, 11.75)
        self.rise.reset()
        self.meter = Meter()
        if self.cadence:
            self.cadence.begin()

    def act(self, row):
        by = {v["entry"]: v for v in row["banks"].values() if not v.get("sub_fighter")}
        m, k = by[0], by[1]
        t = row["frame"]
        if self.episode_start is None:
            self.episode_start = t
        a, b = self.w.observe(m, k, row["article_owners"])
        ms = m["status_name"] or ""
        ks = k["status_name"] or ""
        mm = m["motion_name"] or ""
        engine = self.motor
        self.rival.observe(t, a, b, m, k, engine)
        if (
            engine.last > self.seen_intent
            and engine.last_name
            and engine.last_name not in ("dodge", "jump", "shield")
        ):
            repeat = (
                self.sequence == engine.last_name
                and engine.last - self.seen_intent < 135
            )
            self.streak = 1 + self.streak if repeat else 1
            self.misses = (
                1 + self.misses if repeat and self.last_hit < self.seen_intent else 0
            )
            self.seen_intent = engine.last
            self.sequence = engine.last_name
        if b["dmg"] > self.prev[1] + 0.1:
            self.last_hit = t
            self.last_type = mm
        if a["dmg"] > self.prev[0] + 0.1:
            self.last_taken = t
            engine.commit = None
            engine.shield_until = -1
            self.evade_side = 0
        self.neutral.observe(t, a, b, engine)
        self.exchange.observe(t, self.episode_start, a, b, engine)
        self.prev = (a["dmg"], b["dmg"])
        if ms == "guard_damage":
            engine.block_hit = t
        if ms != self.was_m and ms.startswith("guard"):
            engine.count["start." + ms] += 1
        if mm.startswith(("special_n", "special_air_n")):
            self.last_fire = t
        if mm.startswith("attack"):
            self.last_attack = mm
        self.was_m = ms
        self.was_k = ks
        if a["sit"] != 0 or not a["through"]:
            if t - self.platform_try in (1, 2, 3, 4) and self.platform_age >= 13:
                engine.count["platform.left"] += 1
            self.platform_try = -200
            self.platform_age = 0
            self.platform_exit = 0
        dx = b["x"] - a["x"]
        dy = b["y"] - a["y"]
        side = sign(dx)
        d = abs(dx)
        c = self.c
        x = a["x"]
        y = a["y"]
        ground = a["sit"] == 0
        inside = abs(x) < 66 or dx * x < 0
        inbound = (
            (b["projx"] - x) * side > 0
            and b["projvx"] * side < -0.7
            and -8 < b["projy"] - y < 24
        )
        if inbound:
            self.projectile_seen = t
        avoid = self.meter.step(row, m, k, engine)
        if avoid is not None:
            return avoid
        if c["evade"] and a["sit"] == 2 and not a["stop"] and a["stun"] <= 0:
            if self.evade_side and t - self.evade_at < 5:
                if ms.startswith("escape_air"):
                    engine.count["evade_seen"] += 1
                    self.evade_side = 0
                    return pad(-sign(x))
                return pad(self.evade_side, buttons=["ZR"])
            if (
                74 <= abs(x) < 107
                and 3 < y < 72
                and (abs(x) < 97 or y > 16)
                and d < 57
                and abs(dy) < 48
                and a["terms"] & 512
                and engine.commit is None
                and t - engine.last > 4
                and t - self.evade_at > 53
                and t - engine.jump_t > 5
                and t - engine.special_t > 5
                and not ms.startswith(("escape", "cliff", "fall_special"))
            ):
                warn = mean_net(self.wnets, self.w.feature())
                when = self.reach.now(a, b, k, self.w.kc, warn)
                # Delay until a likely impact is inside the invulnerable window.
                # For moves without usable trajectories, require higher neural confidence.
                if 4 <= when <= 11 or (when == 99 and warn[11] > c["evade_net"]):
                    self.evade_side = -sign(x)
                    self.evade_at = t
                    engine.commit = None
                    engine.shield_until = -1
                    engine.count["evade_reach" if when < 99 else "evade_risk"] += 1
                    engine.log.append((t, "dodge", "inward", when, self.evade_side))
                    return pad(self.evade_side, buttons=["ZR"])
        recover = engine.return_control(t, m, k)
        if recover is not None:
            return recover
        if self.cadence:
            early = self.catching.single(t, m, k, engine, self.cadence)
            if early is not None:
                return early
            action = self.cadence.follow(t, m, k, engine)
            if action is not None:
                return action
        grab_cmd = engine.handle_capture(t, m, k)
        if grab_cmd is not None:
            return grab_cmd
        if c["tech"] and not ground:
            tech = self.landing.respond(
                t,
                m,
                k,
                engine,
                self.w.history[-2][0] if len(self.w.history) > 1 else None,
            )
            if tech is not None:
                return tech
        ours = CLASSES[self.w.mc]
        opp = CLASSES[self.w.kc]
        hurt = a["stun"] > 0 or ours == "grabbed"
        if hurt:
            engine.commit = None
            if a["stun"] < 4 and abs(x) < 69:
                return pad()
            return pad(
                -sign(x) if abs(x) > 24 else -side * 0.7, 0.35 if a["vy"] < 0 else 0
            )
        cover = self.rival.defense(t, m, k, a, b, engine)
        if cover is not None:
            return cover
        if ours == "knockdown":
            return (
                pad((1 if x < 0 else -1) * 0.9, buttons=["ZR"])
                if d < 23
                else pad(0, 1.0)
            )
        if engine.commit is not None:
            return engine.continue_cmd(t, m)
        # Shieldstun and hitlag are not new action opportunities.
        if a["stop"]:
            keep = self.glide.pause(t, a, b, self)
            if keep is not None:
                return keep
            return pad(buttons=["ZR"]) if guard(m) else pad()
        if not ground and (self.rise.active or b["stun"] > 10):
            follow = self.rise.follow(
                t, m, k, a, b, self, lambda: mean_net(self.wnets, self.w.feature())
            )
            if follow is not None:
                return follow
        if (
            not ground
            and mm in ("attack_air_hi", "attack_air_n", "attack_air_b")
            and self.last_type == mm
            and self.last_hit > self.last_taken
        ):
            start_fall = engine.descend(t, m, a, b, side, d, dy, self.last_hit)
            if start_fall is not None:
                return start_fall
        if (
            mm.startswith(("attack_11", "attack_12"))
            and t - self.last_hit < 18
            and d < 15
        ):
            return pad(buttons=["A"])
        release = self.neutral.hold(t, ms)
        if release is not None:
            return release
        opening_hold = self.exchange.hold(t, self.episode_start, ms)
        if opening_hold is not None:
            return opening_hold
        if t < self.jump_until and (ground or ms == "jump_squat"):
            return pad(0.9 * self.side, buttons=["X"])
        flags = a["terms"]
        in_guard = guard(m)
        if not in_guard and (
            not flags
            or not flags & (0x7FF)
            or ms in ("jump_squat", "guard_off", "pass", "fall_special")
        ):
            return self.locked(t, a, b, mm, ms)
        if ground and not (
            flags & (1 | 4 | 8 | 16 | 64 | 128 | 1024 | 16384) or in_guard
        ):
            return pad()
        if not ground and not (flags & (2 | 512)):
            return self.locked(t, a, b, mm, ms)
        # Forecasting runs only where Mario can act.
        features = self.w.feature()
        forecast = mean_net(self.wnets, features)
        forecast = self.rival.forecast(features, forecast, a, b, engine)
        engine.count["forecasts"] += 1
        # Forecast target displacement, in coordinates oriented from Mario to the opponent.
        v = forecast[:10].reshape(5, 2)
        dx4, dy4 = d + float(v[0, 0]) * 9.2, dy + float(v[0, 1]) * 9.2
        dx8, dy8 = d + float(v[1, 0]) * 16.4, dy + float(v[1, 1]) * 16.4
        dx12, dy12 = d + float(v[2, 0]) * 23.6, dy + float(v[2, 1]) * 23.6
        dx18, dy18 = d + float(v[3, 0]) * 34.4, dy + float(v[3, 1]) * 34.4
        risk4, risk8, risk12, risk18 = map(float, forecast[10:14])
        risk26 = float(forecast[14])
        grab8 = float(forecast[21])
        guard8 = float(forecast[31])
        free12 = float(forecast[47])
        danger = max(risk4, risk8, 0.68 * risk12)
        front = a["face"] == side
        punish = (
            t - engine.block_hit <= 19
            or b["stun"] > 4
            or opp in ("land", "guard_off", "knockdown")
        )
        chain = t - self.last_hit < 45 and self.last_hit > self.last_taken
        danger_grab = (opp == "catch" or grab8 > 0.27) and d < 23 and abs(dy) < 13
        safe_block = (
            ground and (flags & 4 or in_guard) and a["shield"] > 9 and not danger_grab
        )
        anticipate_cast = c["volley"] and (
            inbound
            or (
                opp == "neutral_b"
                and b["face"] == -side
                and t - self.projectile_seen < 480
                and b["anim"] < 32
            )
        )
        if c["drills"] and d < 61 and abs(dy) < 48 and not b["stop"] and b["stun"] <= 0:
            contact = self.reach.now(a, b, k, self.w.kc, forecast)
            if contact <= 10:
                engine.count["read_swing"] += 1
                danger = max(danger, 0.34 if contact < 7 else 0.235)
        if row["article_owners"] and row["hitboxes"] and ground:
            arrival, reflect, ident = missile(row, m, k)
            if not reflect and c["fast_cape"] and c["volley"]:
                reflect = fast_cape(row, m, arrival, ident)
            if (
                c["volley"]
                and reflect
                and d > 40
                and not in_guard
                and not a["final"]
                and not danger_grab
                and t - self.last_cape > 48
                and t - engine.last > 6
                and (ident != self.projectile or t - self.last_cape > 100)
                and valid(m, "cont_special_s")
            ):
                self.last_cape = t
                self.projectile = ident
                if abs(row["article_owners"][ident]["position"][0] - x) >= 38:
                    engine.count["fast_projectile"] += 1
                return engine.start("cape", t, m, a["face"], "projectile", arrival)
            if arrival < 8.5 and safe_block:
                engine.count["read_projectile"] += 1
                danger = max(danger, 0.34)
        future = (
            self.windows.observe(features, b)
            if self.windows and d < 51 and abs(dy) < 55
            else None
        )
        if future is not None:
            guard8 = max(guard8, float(future[2, 1]))
        if (
            safe_block
            and danger > c["danger"]
            and (
                not in_guard
                or t - engine.shield_start < c["guard_long"]
                or danger > 0.5
            )
        ):
            if not in_guard and t > engine.shield_until:
                engine.shield_start = t
                engine.count["forecast_guard"] += 1
            engine.shield_until = max(engine.shield_until, t + c["guard_time"])
            return pad(buttons=["ZR"])
        if in_guard and t - engine.block_hit < 3 and not danger_grab:
            return pad(buttons=["ZR"])
        if t < engine.shield_until and not danger_grab and ground and not punish:
            return pad(buttons=["ZR"])
        if (
            danger_grab
            and ground
            and (flags & 8192)
            and (risk4 > 0.18 or d <= 13)
            and not in_guard
        ):
            return engine.start("dodge", t, m, side, "grab evasion")
        if (
            not ground
            and flags & 512
            and danger > 0.42
            and abs(x) < 65
            and y > 6
            and not danger_grab
            and t - engine.last > 10
        ):
            # Dodging into the floor leaves Mario unable to shield on landing.
            if a["vy"] < -0.9 and y < 10 and risk8 < 0.5:
                return pad(-side if abs(x) < 54 or side * x > 0 else 0.0)
            return engine.start("dodge", t, m, side, "air defense", danger)
        if (
            a["final"]
            and front
            and d < 57
            and -7 < dy < 23
            and flags & 256
            and not in_guard
        ):
            return engine.start("fire", t, m, side, "meter")
        if t - engine.last < 6 and not in_guard:
            return self.locked(t, a, b, mm, ms)
        shoot = self.neutral.finish(
            t,
            m,
            engine,
            a,
            b,
            flags,
            side,
            d,
            dx12,
            dx18,
            risk26,
            danger,
            inbound,
            anticipate_cast,
            in_guard,
        )
        if shoot is not None:
            return shoot
        first = self.exchange.choose(
            t,
            self.episode_start,
            a,
            b,
            m,
            engine,
            flags,
            side,
            d,
            dx12,
            dx18,
            risk26,
            danger,
            anticipate_cast,
            inbound,
            in_guard,
        )
        if first is not None:
            return first
        wants_grab = guard(k) or guard8 > 0.27
        high = b["dmg"] >= 83
        imminent = opp in (
            "s4",
            "hi4",
            "lw4",
            "smash_hold",
            "air_f",
            "air_n",
            "air_b",
            "air_lw",
            "dash_attack",
            "side_b",
            "up_b",
            "down_b",
            "jab",
            "hi3",
            "s3",
            "lw3",
        )
        align = abs(dy) < 10 and abs(dy8) < 13
        up_close = abs(dx8) < 15 and -5 < dy8 < 24
        recovering = ledge(k)
        # Confirm or block before ranking discretionary attacks.
        if ground and in_guard:
            if (
                front
                and d < 11.5
                and abs(dy) < 8
                and flags & 8
                and not b["intangible"]
                and (wants_grab or (not high and b["sit"] == 0))
            ):
                return engine.start("grab", t, m, side, "shield punish")
            if (
                flags & 16
                and up_close
                and abs(dx8) < 12
                and (punish or high or dy > 9)
                and danger < 0.38
            ):
                return engine.start("hi4", t, m, side, "shield punish")
            if (
                flags & 128
                and d < 11
                and -4 < dy < 18
                and not wants_grab
                and danger < 0.31
            ):
                return engine.start("air_n", t, m, side, "shield exit")
            if (
                t - engine.shield_start > 14
                and d < 25
                and flags & 128
                and (danger_grab or danger > 0.25)
            ):
                return self.jump(t, m, side if inside else -side, "exit")
            if ms == "guard_damage":
                return pad(buttons=["ZR"])
            return pad()
        if (
            ground
            and a["through"]
            and dy < -12
            and d < 58
            and b["vy"] < 1
            and t - engine.last > 9
        ):
            # A down input during a dash can leave Mario crouched on the
            # platform. Allow the normal drop, then re-arm from neutral.
            if t - self.platform_try > 4:
                self.platform_age = 0
                self.platform_exit = 0
            self.platform_try = t
            self.platform_age += 1
            if self.platform_age == 13:
                engine.count["platform.release"] += 1
            if 13 <= self.platform_age < 26:
                return pad()
            if self.platform_age == 26:
                engine.count["platform.retry"] += 1
            if self.platform_age >= 37:
                if not self.platform_exit:
                    self.platform_exit = (
                        -sign(x) if abs(x) >= 49 else side if d > 22 else -side
                    )
                    engine.count["platform.exit"] += 1
                # Only on the platform branch. Ordinary defense, hitstun
                # and recovery all take priority. Do not walk offstage.
                if x * self.platform_exit > 63:
                    self.platform_exit = -sign(x)
                return pad(0.88 * self.platform_exit)
            return pad(0.0, -1.0)
        if (
            ground
            and front
            and abs(dy) < 8
            and d < 13
            and wants_grab
            and flags & (8 | 16384)
            and not b["intangible"]
        ):
            return engine.start("grab", t, m, side, "punish shield")
        if not (inbound or recovering or in_guard or chain):
            landing = (
                self.landing.estimate(m, self.w.history[-2][0])
                if (
                    not ground
                    and a["vy"] < -0.36
                    and d < 19
                    and len(self.w.history) >= 2
                )
                else None
            )
            opening = engine.setup_route(
                t,
                m,
                a,
                b,
                side,
                d,
                dy,
                dx8,
                dy8,
                flags,
                opp,
                punish,
                danger,
                imminent,
                landing,
            )
            if opening is not None:
                return opening
        if (
            c["routes"]
            and chain
            and ground
            and front
            and 0 <= dy < 7
            and d < 13
            and b["stun"] >= 6
            and not b["intangible"]
        ):
            if d < 8.5 and flags & 1 and b["stun"] < 11 and b["dmg"] < 72:
                return engine.start("11", t, m, side, "jab after landing")
            if flags & (8 | 16384) and b["sit"] == 0 and d < 10.8 and b["stun"] > 8:
                return engine.start("grab", t, m, side, "landing catch")
            if (
                flags & 4096
                and 6 < d < 14
                and dy < 4
                and b["dmg"] < 72
                and b["stun"] > 7
            ):
                return engine.start("lw3", t, m, side, "landing tilt")
        rising = dy8 - (8.0 if ground else limit(a["vy"] * 7.0 - 2.0, -11.0, 15.0))
        attainable = ground or rising < c["reach_limit"]
        wait_dodge = future is not None and float(future[0, 1 if ground else 0]) > 0.42
        if (
            chain
            and dy > 7
            and 0 < dy8 < 39
            and rising < 26
            and attainable
            and abs(dx8) < 14
            and d <= 17
            and b["stun"] > 3
            and not wait_dodge
        ):
            if (ground and flags & 128 or not ground and flags & 2) and (
                inside or d < 8
            ):
                return engine.start(
                    "air_hi",
                    t,
                    m,
                    side,
                    "confirm",
                    carry=0.48 if c["routes"] and dx8 > 10 else 0.0,
                )
        if not ground and x * side > 0 and abs(x) > 72 and y < 4:
            return pad(-sign(x))
        rhythm = self.cadence
        context = None
        finish = None
        if rhythm:
            if b["dmg"] >= 70 and d < 37 and abs(dy) < 43:
                finish = rhythm.finisher.predict(a, b, side)
                engine.count["close_predictions"] += 1
            if ground and recovering and not inbound:
                slide = self.rival.edge(t, m, k, a, b, engine, side, d, dy, danger)
                if slide is not None:
                    return slide
                response = rhythm.edge(t, m, k, a, b, forecast, side, engine)
                if response is not None:
                    return response
            wait = rhythm.quiet(
                t, danger, punish or chain or d < 9 or imminent or recovering
            )
            if wait is not None:
                return wait
            if (
                not (punish or chain or recovering)
                and d < 80
                and abs(dy) < 65
                and abs(x) < 73
            ):
                context = rhythm.net.predict(features)
                engine.count["tempo_predictions"] += 1
        space_fire = not rhythm or (
            t - self.last_fire > 105
            and (d > 49 or context is not None and context[8] > 0.13)
        )
        if (
            self.rival.allow_fire
            and self.exchange.finished
            and space_fire
            and ground
            and d > 33
            and (flags & 256)
            and not recovering
            and front
            and not anticipate_cast
            and (abs(dy) < 10 or -31 < dy < 0)
        ):
            if (
                t - self.last_fire > 47
                and abs(dx12) > 28
                and abs(dx18) > 26
                and risk18 < 0.14
                and risk26 < c["fire_risk"]
            ):
                new_shot = self.neutral.prepare(
                    t,
                    self.episode_start,
                    engine,
                    a,
                    b,
                    m,
                    side,
                    d,
                    dx12,
                    dx18,
                    danger,
                    risk26,
                    flags,
                    imminent,
                    anticipate_cast,
                    chain,
                    punish,
                    in_guard,
                    recovering,
                )
                if new_shot is not None:
                    return new_shot
                return engine.start("fire", t, m, side, "space")
        if d > 53 and not recovering and dy < 18:
            return self.advance(t, m, k, a, b, side, ground, dx8, dy8, danger)
        scores = mean_net(self.anets, features)
        catch = self.catching.prefer(
            t,
            a,
            b,
            m,
            engine,
            side,
            d,
            dy,
            dx8,
            dy8,
            opp,
            ground,
            imminent,
            chain,
            punish,
            danger,
            front,
            recovering,
            inbound,
            wants_grab,
            features,
            forecast,
            scores,
        )
        if catch is not None:
            return catch
        style = self.coach.bonus(features) if self.coach else None
        engine.count["rankings"] += 1
        candidates = []

        def offer(name, adj=0.0, scale=1.0, facing=side):
            if not scale:
                return
            if name == "fire" and (
                not self.exchange.finished or not self.rival.allow_fire
            ):
                return
            pred = scores[AID[name]]
            ph, clean, ouch, win, loss, net = map(float, pred)
            # Penalize unsupported knockout attempts and recent repetitions.
            prior = min(1.0, max(0.0, ph))
            power = {
                "s4": 1.48,
                "hi4": 1.36,
                "lw4": 1.07,
                "fire": 0.58,
                "grab": 0.9,
                "11": 0.68,
                "upb": 0.86,
                "air_hi": 0.9,
                "air_lw": 1.02,
                "air_n": 0.78,
                "air_f": 1.19,
                "air_b": 1.05,
                "hi3": 0.73,
                "lw3": 0.75,
            }.get(name, 0.9)
            base = (
                prior * power * 0.78
                + 0.2 * clean
                + 0.13 * win
                + 0.38 * net
                - c["risk"] * ouch
                - 0.12 * loss
            )
            penalty = c["diversity"] * (
                name == engine.last_name and t - engine.last < 105
            )
            if (
                name in ("hi4", "s4")
                and not (imminent or punish or chain or high or recovering or in_guard)
                and b["dmg"] < 75
                and not b["final"]
                and prior < 0.50
            ):
                penalty += min(0.24, (0.50 - prior) * 0.84)
            if (
                self.sequence == name
                and t - self.seen_intent < 135
                and self.last_hit < self.seen_intent
                and not chain
            ):
                penalty += c["stale"] * min(2.2, 0.38 + self.misses)
            if future is not None and name != "fire":
                window = {
                    "s4": 4,
                    "hi4": 2,
                    "lw4": 1,
                    "air_f": 4,
                    "grab": 1,
                    "dash": 1,
                    "s3": 1,
                    "hi3": 1,
                    "lw3": 1,
                }.get(name, 0)
                if ground and name.startswith("air_") and name != "air_f":
                    window = 1
                unavailable = float(future[0, window])
                if unavailable > 0.68:
                    engine.count["pass_invulnerable"] += 1
                    return
                penalty += 0.74 * max(0.0, unavailable - 0.11)
            if name == "air_hi":
                if rising > 29 or rising < -6 or not attainable:
                    return
                penalty += 0.051 * max(0.0, rising - 19.0) + 0.041 * max(
                    0.0, 2.0 - rising
                )
            if name == "fire" and (
                anticipate_cast
                or risk26 >= c["fire_risk"]
                or abs(dx18) < 26
                or not ground
                and (d < 42 or risk26 > 0.055)
            ):
                return
            vote = 0.0 if style is None else c["coach"] * float(style[AID[name]])
            if rhythm:
                if name == "fire" and (
                    t - self.last_fire <= 87
                    or context is not None
                    and context[8] < 0.056
                    and d < 43
                ):
                    return
                if b["final"]:
                    if name == "hi4" and (d > 16 or dy < -8):
                        return
                    if name == "air_f" and d > 14:
                        return
                vote += rhythm.prefer(context, name, high)
                vote += rhythm.finisher.influence(
                    finish, AID[name], prior, b["dmg"], b["final"]
                )
                if (
                    name == self.sequence
                    and self.streak >= 2
                    and not chain
                    and t - self.seen_intent < 110
                ):
                    penalty += 0.22
            vote += self.rival.value(
                name, a, b, d, dy, ph, ouch, chain, danger, wants_grab, imminent
            )
            value = (
                base * scale
                + float(adj)
                - penalty
                + vote
                + self.rng.uniform(-c["mix"], c["mix"])
            )
            candidates.append((value, name, facing, prior, ouch))

        if ground:
            if (
                abs(dx18) < 27
                and -8 < dy18 < 13
                and d < 34
                and dx18 > 5
                and abs(dy) < 22
                and flags & 64
            ):
                bonus = (
                    c["smash_bonus"]
                    + 0.09 * high
                    + 0.08 * punish
                    - 0.17 * imminent
                    - 0.18 * wants_grab
                )
                offer("s4", bonus - 0.25 * risk18 - 0.09 * abs(dx18 - 17) / 10)
            if abs(dx12) < 16 and -5 < dy12 < 24 and d < 27 and flags & 16:
                bonus = (
                    c["smash_bonus"]
                    + 0.16 * high
                    + 0.1 * punish
                    + 0.09 * (dy > 6 or not front)
                    - 0.2 * wants_grab
                    - 0.13 * risk12
                )
                offer("hi4", bonus - 0.12 * (abs(dx12) > 12))
            if flags & 32 and abs(dx8) < 15 and -6 < dy8 < 7 and d < 20:
                offer("lw4", 0.07 * high + 0.07 * (not front or recovering) - 0.1)
            if (
                flags & (8 | 16384)
                and front
                and align
                and d < (19 if flags & 16384 else 14)
                and -1 < dx8 < 16
                and not b["intangible"]
            ):
                close_catch = (
                    b["sit"] == 0 and 1 < dx8 < 12.8 and abs(dy8) < 7 and d < 14
                )
                offer(
                    "grab",
                    c["grab_bonus"]
                    + 0.16 * punish
                    + 0.39 * wants_grab
                    - 0.07 * high
                    - 0.12 * imminent
                    + c["conversion"] * close_catch * (1.3 if b["dmg"] < 65 else 0.45),
                    0.85,
                )
            if (
                flags & 1024
                and front
                and d < 31
                and d > 11
                and abs(dy8) < 8
                and dx8 < 28
                and dx8 >= 8
                and inside
            ):
                offer("dash", 0.04 * punish - 0.12 * high - 0.13 * imminent, 0.55)
            if flags & 1 and front and d < 11 and abs(dy4) < 9 and not wants_grab:
                offer(
                    "11",
                    0.09
                    + 0.08 * imminent
                    - 0.08 * high
                    + c["conversion"] * (d < 8 and not high),
                    0.9,
                )
            if (
                flags & 2048
                and d < 12
                and -2 < dy4 < 20
                and (dy > 3 or not front or chain)
                and not high
            ):
                offer(
                    "hi3",
                    0.09 + 0.08 * chain + c["conversion"] * (dy4 > 2 and 0 < dx8 < 11),
                    0.73,
                )
            if flags & 4096 and front and 5 < d < 16 and abs(dy4) < 6 and not high:
                offer(
                    "lw3",
                    -0.04
                    + 0.09 * chain
                    + c["conversion"] * (dy4 < 4 and 6 < dx8 < 13.5),
                    0.77,
                )
            if flags & 32768 and front and 6 < d < 17 and abs(dy4) < 9:
                offer(
                    "s3",
                    -0.03 + 0.05 * high + 0.65 * c["conversion"] * (8 < dx8 < 17),
                    0.78,
                )
            if (
                flags & 256
                and d < 8.5
                and -1 < dy4 < 13
                and abs(x) < 50
                and (imminent or chain or punish)
                and front
            ):
                offer("upb", -0.095 + 0.07 * imminent, 0.63)
            if (
                flags & 128
                and d < 22
                and abs(dx8) < 18
                and -6 < dy8 < 37
                and not wants_grab
            ):
                if 7 < dy8 < 36 and abs(dx8) < 15:
                    offer(
                        "air_hi", c["anti_air"] + 0.11 * chain + 0.04 * (not high), 0.88
                    )
                if dy8 < 17 and abs(dx8) < 14:
                    offer("air_n", c["air_bonus"] + 0.1 * imminent - 0.04 * high)
                if dy8 < 10 and -3 < dy and d < 14:
                    offer("air_lw", 0.11 * chain - 0.06, 0.7)
                if not front and dy8 < 22 and abs(dx8) > 4:
                    offer("air_b", 0.06, 0.87)
            if (
                flags & 256
                and front
                and d > 22
                and abs(dx18) > 21
                and t - self.last_fire > 35
                and -25 < dy < 12
                and danger < 0.12
            ):
                offer("fire", c["fire"] - 0.12 * imminent - 0.19 * (d < 29))
        elif flags & 2 and d < 32 and -31 < dy < 35 and abs(dx8) < 28:
            vy = a["vy"]
            rise = limit(vy * 5.0 - 2.0, -13.0, 13.0)
            target_y = dy8 - rise
            target_x = dx8 - a["vx"] * side * 5
            if -14 < target_y < 15 and abs(target_x) < 17:
                offer("air_n", c["air_bonus"] + 0.11 * imminent)
            if 2 < target_y < 30 and abs(target_x) < 16:
                offer("air_hi", c["anti_air"] + 0.16 * chain + 0.04)
            if -22 < target_y < 8 and abs(target_x) < 16:
                offer("air_lw", 0.03 + 0.08 * chain, 0.89)
            if -12 < target_y < 14 and not front and abs(target_x) < 22:
                offer("air_b", 0.12 + 0.06 * high)
            if (
                -20 < target_y < 6
                and front
                and 6 < target_x < 26
                and (y > 12 or recovering)
                and dy18 < 0
            ):
                offer("air_f", 0.07 * recovering - 0.07)
        if (
            not ground
            and flags & 256
            and d > 28
            and front
            and -35 < dy < 4
            and t - self.last_fire > 39
            and abs(x) < 63
            and y > 9
            and a["vy"] < 1.4
        ):
            offer("fire", c["fire"] - 0.04)
        if candidates and not (
            b["intangible"] and opp in ("roll", "air_dodge", "cliff") and b["anim"] < 10
        ):
            preference = getattr(self, "preference", None)
            if preference is not None and not (
                recovering
                or imminent
                or wants_grab
                or chain
                or punish
                or in_guard
                or danger >= 0.12
            ):
                val, move, dr, ph, ouch = preference.choose(
                    candidates, m, k, c["threshold"]
                )
            else:
                val, move, dr, ph, ouch = max(candidates)
            if val > c["threshold"] - 0.08 * punish - 0.06 * chain and (
                not wants_grab or move == "grab" or val > 0.32
            ):
                if rhythm and not imminent and danger < 0.16 and not wants_grab:
                    wait = rhythm.wait(
                        t,
                        context,
                        move,
                        ph,
                        ground,
                        x,
                        side,
                        d,
                        dy8,
                        engine,
                        move == self.sequence
                        and t - self.seen_intent < 120
                        and self.last_hit < self.seen_intent,
                    )
                    if wait is not None:
                        return wait
                if move == "fire":
                    new_shot = self.neutral.prepare(
                        t,
                        self.episode_start,
                        engine,
                        a,
                        b,
                        m,
                        side,
                        d,
                        dx12,
                        dx18,
                        danger,
                        risk26,
                        flags,
                        imminent,
                        anticipate_cast,
                        chain,
                        punish,
                        in_guard,
                        recovering,
                    )
                    if new_shot is not None:
                        return new_shot
                shuffle = self.neutral.temper(
                    t,
                    self.episode_start,
                    engine,
                    rhythm,
                    a,
                    b,
                    move,
                    ph,
                    danger,
                    side,
                    d,
                    dx8,
                    imminent,
                    punish,
                    chain,
                    wants_grab,
                    recovering,
                    anticipate_cast,
                )
                if shuffle is not None:
                    return shuffle
                self.trace.append(
                    (
                        t,
                        move,
                        round(ph, 3),
                        round(ouch, 3),
                        round(danger, 3),
                        round(dx8, 1),
                        round(dy8, 1),
                    )
                )
                drift = (
                    0.46
                    if c["routes"]
                    and ground
                    and move == "air_hi"
                    and 10 < dx8 < 18
                    and inside
                    else 0.0
                )
                return engine.start(move, t, m, dr, "rank", val, carry=drift)
        if (
            safe_block
            and d < 21
            and abs(dy) < 21
            and (imminent or danger > 0.12)
            and not wants_grab
        ):
            if t - engine.shield_start > 7:
                engine.shield_start = t
            engine.shield_until = t + 4
            return pad(buttons=["ZR"])
        if ground and d < 11 and not front and not wants_grab:
            return pad(side * 0.6)
        if (
            ground
            and flags & 128
            and (dy8 > 24 or 16 < dy8 and d < 24)
            and d < 44
            and t - engine.last > 9
        ):
            return self.jump(t, m, side if inside else -side, "juggle")
        return self.advance(t, m, k, a, b, side, ground, dx8, dy8, danger)

    def jump(self, t, m, side, reason):
        self.jump_until = t + 5
        self.side = side
        self.motor.log.append((t, "jump", reason, 0.0, side))
        self.motor.count["intent.jump"] += 1
        return pad(0.9 * side, buttons=["X"])

    def advance(self, t, m, k, a, b, side, ground, dx8, dy8, danger):
        x, y = a["x"], a["y"]
        d = abs(b["x"] - x)
        if not ground:
            return self.drift(t, a, b)
        if ledge(k) and abs(b["x"]) > 74:
            edge = sign(b["x"]) * 62
            if abs(x - edge) > 6:
                return pad(
                    sign(edge - x) if abs(x - edge) > 18 else 0.69 * sign(edge - x)
                )
            return pad()
        if abs(x) > 68 and side * x > 0:
            return pad(-0.57 * side if abs(x) > 75 else 0.0)
        if d > 25 * self.c["spacing"] or dy8 > 23 and d > 17:
            return pad(side)
        if d < 8 or dx8 < 6:
            if a["face"] != side:
                return pad(side * 0.53)
            if abs(x) < 48:
                return pad(-side * 0.54)
            return pad()
        if d > 13 and dx8 > 10:
            return pad(side * (0.72 if d < 22 else 0.94))
        return pad()

    def drift(self, t, a, b):
        x = a["x"]
        dx = b["x"] - x
        direction = sign(dx)
        if (
            x * direction > 0
            and 56.0 < abs(x) < 70.0
            and a["sit"] == 2
            and a["y"] > 3.0
            and not (
                abs(dx) < 12
                and a["y"] > b["y"] + 13
                and a["vy"] < 0
                and self.last_taken > self.last_hit
            )
        ):
            coast = self.glide.coast(t, a, b, self)
            if coast is not None:
                return coast
        if abs(x) > 64 and x * direction > 0:
            return pad(-sign(x) * 0.95)
        if (
            a["y"] > b["y"] + 13
            and abs(dx) < 12
            and a["vy"] < 0
            and self.last_taken > self.last_hit
        ):
            return pad(-sign(x) if abs(x) > 46 else -direction)
        return self.glide.steer(t, a, b, self)

    def locked(self, t, a, b, mm, ms):
        if a["sit"] == 2:
            if ms == "fall_special" or mm.startswith(("special_air_hi", "special_hi")):
                return pad(-sign(a["x"]) if abs(a["x"]) > 36 else 0.0)
            return self.drift(t, a, b)
        return pad()


# Discrete opening policy. Preserve the seeded mapping from random bins to actions.
# Each class specifies jump, full hop, direction and fireball timing.
OPENINGS = (
    (0, 1, -1, 0),
    (0, 1, 0, 0),
    (0, 1, 1, 0),
    (1, 0, -1, 0),
    (1, 0, -1, 25),
    (1, 0, -1, 26),
    (1, 0, -1, 27),
    (1, 0, -1, 28),
    (1, 0, -1, 29),
    (1, 0, -1, 30),
    (1, 0, 0, 0),
    (1, 0, 0, 14),
    (1, 0, 1, 0),
    (1, 0, 1, 30),
    (1, 1, -1, 40),
    (1, 1, 0, 40),
    (1, 1, 1, 0),
    (1, 1, 1, 18),
    (1, 1, 1, 19),
    (1, 1, 1, 23),
    (1, 1, 1, 24),
    (1, 1, 1, 25),
    (1, 1, 1, 26),
    (1, 1, 1, 27),
    (1, 1, 1, 28),
    (1, 1, 1, 29),
    (1, 1, 1, 30),
    (1, 1, 1, 31),
    (1, 1, 1, 32),
    (1, 1, 1, 33),
    (1, 1, 1, 34),
    (1, 1, 1, 35),
    (1, 1, 1, 36),
    (1, 1, 1, 37),
    (1, 1, 1, 38),
    (1, 1, 1, 39),
    (1, 1, 1, 40),
)
OPENING_BINS = (
    1,
    12,
    11,
    0,
    6,
    9,
    16,
    29,
    3,
    0,
    14,
    1,
    8,
    36,
    9,
    0,
    0,
    12,
    10,
    9,
    10,
    12,
    36,
    9,
    6,
    16,
    1,
    0,
    13,
    26,
    36,
    12,
    9,
    1,
    0,
    16,
    15,
    16,
    12,
    14,
    11,
    5,
    8,
    16,
    10,
    11,
    12,
    12,
    16,
    3,
    18,
    12,
    1,
    13,
    11,
    12,
    1,
    5,
    9,
    11,
    16,
    36,
    11,
    6,
    27,
    16,
    4,
    16,
    9,
    16,
    0,
    16,
    0,
    1,
    9,
    36,
    0,
    0,
    10,
    30,
    1,
    36,
    16,
    9,
    9,
    12,
    24,
    36,
    24,
    0,
    24,
    12,
    12,
    9,
    9,
    0,
    35,
    0,
    31,
    10,
    14,
    9,
    12,
    3,
    8,
    0,
    0,
    26,
    20,
    12,
    11,
    12,
    36,
    0,
    2,
    12,
    30,
    9,
    9,
    9,
    1,
    21,
    0,
    12,
    16,
    12,
    5,
    3,
    12,
    6,
    11,
    0,
    16,
    25,
    22,
    0,
    14,
    12,
    10,
    0,
    16,
    16,
    28,
    10,
    9,
    4,
    14,
    25,
    11,
    10,
    23,
    12,
    9,
    0,
    0,
    9,
    0,
    12,
    3,
    1,
    28,
    2,
    10,
    22,
    36,
    20,
    9,
    36,
    4,
    3,
    12,
    0,
    24,
    23,
    12,
    2,
    1,
    3,
    12,
    23,
    9,
    12,
    4,
    11,
    7,
    12,
    5,
    10,
    4,
    10,
    9,
    23,
    0,
    10,
    3,
    2,
    10,
    15,
    28,
    29,
    9,
    15,
    6,
    12,
    27,
    14,
    9,
    11,
    33,
    0,
    0,
    36,
    9,
    9,
    12,
    30,
    4,
    2,
    0,
    1,
    19,
    34,
    9,
    10,
    9,
    18,
    31,
    10,
    10,
    36,
    1,
    0,
    8,
    10,
    3,
    22,
    36,
    3,
    12,
    12,
    9,
    12,
    9,
    10,
    21,
    9,
    2,
    0,
    18,
    36,
    16,
    10,
    21,
    30,
    9,
    9,
    34,
    9,
    1,
    23,
    36,
    0,
    12,
    29,
    9,
    36,
    12,
    0,
    36,
    8,
    10,
    0,
    10,
    16,
    10,
    23,
    9,
    21,
    24,
    12,
    9,
    0,
    10,
    0,
    12,
    6,
    24,
    0,
    16,
    14,
    9,
    2,
    34,
    11,
    7,
    12,
    0,
    9,
    9,
    14,
    0,
    1,
    4,
    10,
    3,
    10,
    22,
    26,
    36,
    9,
    0,
    30,
    12,
    12,
    10,
    9,
    0,
    23,
    12,
    9,
    3,
    12,
    13,
    0,
    0,
    12,
    36,
    36,
    34,
    9,
    12,
    26,
    27,
    9,
    26,
    25,
    0,
    12,
    36,
    4,
    12,
    23,
    0,
    12,
    14,
    17,
    12,
    12,
    35,
    22,
    32,
    12,
    12,
    32,
    10,
    17,
    12,
    10,
    1,
    9,
    12,
    12,
    11,
    4,
    16,
    0,
    11,
    9,
)


class FirstExchange:
    def __init__(self, seed):
        # Keep the sampler independent of any later randomized move choice.
        choice = random.Random(seed ^ 0x332111)
        self.jump, self.full, self.heading, self.release = OPENINGS[
            choice.choice(OPENING_BINS)
        ]
        self.attempt = False
        self.airborne = False
        self.finished = False

    def observe(self, t, first, a, b, engine):
        if self.finished:
            return
        if (
            t - first >= 95
            or engine.last >= first
            or a["dmg"] > 0.05
            or b["dmg"] > 0.05
            or abs(a["x"]) > 63
            or a["y"] < -1
            or b["y"] < -2
            or abs(b["x"]) > 72
            or abs(a["x"] - b["x"]) < 27
            or a["linked"]
            or b["linked"]
        ):
            self.finished = True
            return
        if a["sit"] == 2:
            self.airborne = True

    def hold(self, t, first, ms):
        if self.finished or not self.jump or not self.attempt or self.airborne:
            return None
        if t - first > 7:
            return None
        if ms == "jump_squat":
            return pad(buttons=["X"]) if self.full else pad()
        if ms in ("wait", "walk", "dash", "run") and t - first <= 4:
            return pad(buttons=["X"])

    def choose(
        self,
        t,
        first,
        a,
        b,
        m,
        engine,
        flags,
        side,
        d,
        dx12,
        dx18,
        risk,
        danger,
        cast_threat,
        inbound,
        guarding,
    ):
        if self.finished:
            return None
        age = t - first
        if (
            guarding
            or inbound
            or cast_threat
            or danger > 0.095
            or risk > 0.128
            or d < 35
            or dx12 < 28
            or dx18 < 26
            or a["stun"] > 0
            or a["stop"]
            or b["stop"]
        ):
            self.finished = True
            engine.count["opening.threat_or_range_exit"] += 1
            return None
        if not self.jump:
            # Grounded non-cast starts let the original spacing policy move
            # immediately. It can offer any attack other than the opening shot.
            if not self.attempt:
                engine.count["opening.ground"] += 1
                self.attempt = True
            return None
        if age <= 3 and a["sit"] == 0 and flags & 128 and not self.attempt:
            self.attempt = True
            engine.count["opening.cast" if self.release else "opening.approach"] += 1
            engine.count["opening.full" if self.full else "opening.short"] += 1
            engine.log.append((t, "jump", "opening", self.release, side))
            return pad(buttons=["X"])
        if not self.attempt or not self.airborne or a["sit"] != 2:
            return None
        # After a spontaneous interruption the opening is never restarted.
        if age > max(24, self.release + 6):
            return None
        if self.release and age >= self.release:
            dy = a["y"] - b["y"]
            if (
                d > 40
                and 32 < dx18
                and -3 < dy < 54
                and a["face"] == side
                and flags & 256
                and risk < 0.095
                and danger < 0.055
                and abs(a["x"]) < 60
            ):
                self.finished = True
                return engine.start("fire", t, m, side, "opening")
        if not self.release and age >= 19:
            return None
        if abs(a["x"]) > 54 and side * a["x"] < 0:
            return pad(side * 0.8)
        if self.heading < 0:
            return pad(-0.76 * side if age <= 19 and abs(a["x"]) < 52 else 0.44 * side)
        if self.heading == 0:
            return pad(0.46 * side)
        if self.release and d < 52:
            return pad(0.2 * side)
        return pad(0.90 * side)


class Approach(FirstExchange):
    def __init__(self, seed):
        super().__init__(seed)
        rng = random.Random(seed ^ 0x124934)
        u = rng.random()
        self.mode = (
            "sample"
            if u < 0.42
            else "walk"
            if u < 0.60
            else "drop"
            if u < 0.78
            else "space"
            if u < 0.91
            else "run"
        )
        self.offset = rng.randint(6, 12) if self.mode == "walk" else 0
        self.registered = False
        if self.mode in ("run", "drop"):
            self.jump = self.release = 0

    def hold(self, t, first, ms):
        if self.mode == "walk" and t < first + self.offset:
            return None
        return super().hold(t, first + self.offset, ms)

    def observe(self, t, first, a, b, engine):
        super().observe(t, first, a, b, engine)
        if self.mode == "drop" and (a["sit"] == 2 or t - first > 7 or abs(a["x"]) > 52):
            self.finished = True

    def choose(
        self,
        t,
        first,
        a,
        b,
        m,
        engine,
        flags,
        side,
        d,
        dx12,
        dx18,
        risk,
        danger,
        cast_threat,
        inbound,
        guarding,
    ):
        if self.finished:
            return None
        if not self.registered:
            self.registered = True
            engine.count["approach." + self.mode] += 1
        age = t - first
        if self.mode == "space":
            self.finished = True
            return None
        if self.mode in ("drop", "walk") and (self.mode == "drop" or age < self.offset):
            if (
                guarding
                or inbound
                or cast_threat
                or danger > 0.07
                or risk > 0.115
                or d < 44
                or dx12 < 34
                or dx18 < 32
                or a["stun"] > 0
                or a["stop"]
                or b["stop"]
                or a["sit"] != 0
                or abs(a["x"]) > 53
            ):
                self.finished = True
                return None
            if self.mode == "drop":
                if not a["through"] or age > 6 or a["y"] < 12:
                    self.finished = True
                    return None
                return pad(0.0, -1.0)
            return pad(0.56 * side)
        return super().choose(
            t,
            first + self.offset,
            a,
            b,
            m,
            engine,
            flags,
            side,
            d,
            dx12,
            dx18,
            risk,
            danger,
            cast_threat,
            inbound,
            guarding,
        )


class Neutral:
    """Sparse choices between exchanges. Never postpone a confirm or defense."""

    def __init__(self, seed):
        self.random = random.Random(seed ^ 0x3BA872)
        self.start = None
        self.cool = -1000
        self.waited = -1000
        self.level = 0.0

    def prepare(
        self,
        t,
        first,
        engine,
        a,
        b,
        m,
        side,
        d,
        dx12,
        dx18,
        danger,
        risk26,
        flags,
        imminent,
        inbound,
        chain,
        punish,
        guarding,
        recovering,
    ):
        # The rival can be offstage while Mario is still well inside the lip.
        # Above a distant recovering opponent a short hop can cover their return.
        # Save immediate throws and casts at close range or through hitstun.
        if (
            t - first < 120
            or self.start is not None
            or t - self.cool < 190
            or not flags & 128
            or a["sit"] != 0
            or not 0 <= a["y"] <= 26
            or abs(a["x"]) > 57
            or a["face"] != side
            or d < 41
            or d > 119
            or dx12 < 37
            or dx18 < 31
            or not -14 <= b["y"] - a["y"] <= 21
            or b["stun"] > 0
            or a["final"]
            or b["final"]
            or a["stop"]
            or b["stop"]
            or imminent
            or inbound
            or chain
            or (punish and d < 51)
            or guarding
            or (recovering and (d < 54 or dx18 < 41 or b["y"] < -9))
            or danger > 0.07
            or risk26 > 0.088
            or t - engine.last < 18
        ):
            return None
        self.cool = t
        if self.random.random() > 0.79:
            return None
        self.start = t
        self.level = a["y"]
        self.delay = self.random.randint(13, 19)
        self.full = b["y"] - a["y"] > 10 and self.random.random() < 0.58
        self.drift = 0.47 if d > 63 else 0.18
        engine.count["neutral.jump_shot"] += 1
        engine.log.append((t, "jump", "aerial shot", self.delay, side))
        return pad(buttons=["X"])

    def observe(self, t, a, b, engine):
        if self.start is None:
            return
        if (
            engine.last >= self.start
            or a["stop"]
            or a["stun"] > 0
            or a["linked"]
            or a["final"]
            or b["final"]
            or abs(a["x"]) > 62
            or a["y"] < self.level - 1
            or t - self.start > 25
            or (t - self.start > 7 and a["sit"] != 2)
        ):
            self.start = None
            engine.count["neutral.interrupted"] += 1

    def hold(self, t, ms):
        if self.start is None:
            return None
        age = t - self.start
        if ms == "jump_squat" and age < 8:
            return pad(buttons=["X"]) if self.full else pad()
        if age < 4 and ms in ("wait", "walk", "dash", "run", "turn"):
            return pad(buttons=["X"])

    def finish(
        self,
        t,
        m,
        engine,
        a,
        b,
        flags,
        side,
        d,
        dx12,
        dx18,
        risk26,
        danger,
        inbound,
        anticipate,
        guarding,
    ):
        if self.start is None:
            return None
        if (
            a["face"] != side
            or d < 36
            or dx12 < 29
            or dx18 < 25
            or risk26 > 0.108
            or danger > 0.074
            or inbound
            or anticipate
            or guarding
            or a["stun"] > 0
            or a["stop"]
            or b["stop"]
            or b["linked"]
        ):
            self.start = None
            engine.count["neutral.cancelled"] += 1
            return None
        age = t - self.start
        if (
            age >= self.delay
            and a["sit"] == 2
            and flags & 256
            and -4 < a["y"] - b["y"] < 45
            and abs(a["x"]) < 61
        ):
            self.start = None
            engine.count["neutral.aerial_cast"] += 1
            return engine.start("fire", t, m, side, "aerial shot")
        if age > self.delay + 4 or (a["sit"] == 0 and age >= 4):
            self.start = None
            engine.count["neutral.cancelled"] += 1
            return None
        return pad(self.drift * side)

    def temper(
        self,
        t,
        first,
        engine,
        rhythm,
        a,
        b,
        move,
        ph,
        danger,
        side,
        d,
        dx8,
        imminent,
        punish,
        chain,
        wants_grab,
        recovering,
        inbound,
    ):
        # Pause only at a low-confidence grounded smash with no punish or
        # defense pending. Choose a direction once, abort on risk via quiet().
        if (
            not rhythm
            or t - first < 95
            or move not in ("s4", "hi4")
            or ph >= 0.455
            or b["dmg"] >= 75
            or imminent
            or punish
            or chain
            or wants_grab
            or recovering
            or inbound
            or danger > 0.08
            or t - self.waited < 49
            or d < 12
            or d > 29
            or abs(a["x"]) > 55
            or a["sit"] != 0
            or b["stun"] > 0
            or a["final"]
            or b["final"]
            or b["boxes"]
            or b["stop"]
        ):
            return None
        self.waited = t
        rhythm.pace_dir = (
            side * 0.56
            if dx8 > 17
            else -side * 0.50
            if dx8 < 12 and abs(a["x"]) < 44
            else 0.0
        )
        count = self.random.randint(4, 8)
        rhythm.until = t + count
        rhythm.veto = t
        engine.count["neutral.step"] += 1
        return pad(rhythm.pace_dir)
