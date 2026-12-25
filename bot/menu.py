"""Match sparse brightness comparisons on the English 853 x 533 reference layout."""

import random
from functools import cache
from math import hypot
from time import monotonic, sleep

import numpy as np

from .controller import pad

# name -> width, height, 384 brightness comparisons and their contrast mask.
MARKS = {
    "battlefield": (
        155,
        33,
        0x50E20835768574C52170EA7B509608C429B55364A56B452E48555A12A113B10742DB010524D2111646064E0AA041D508,
        0x7BFE5DBF6EFF7BB5FB7FDFD3F27B4FD5F8FDCA6EED638597DF5FFE73E17CDCBF44FBBDBF7DF7BD4EFBFFCF4BE7FFF34F,
    ),
    "challenges": (
        105,
        20,
        0x4CA041230349606809AA4034480802C90982C1020318C57B5807300288FA46A0098D96B9A55243C010D02490434259CC,
        0x6F7651353F3EE92C9BBF6874C9097C4B459AC3893A5AC5CB98FBB2A0FBFB2EB16A8EF6FB63FE43F19FD077F1474BFA3E,
    ),
    "characters": (
        119,
        23,
        0x1205C70184C003B5605B668481801CE2BA35AC4D2B8A32C80151204B329440111E331000C45990E10E4E6C2D14743865,
        0x3B70E484CB815EB764CA0D8089C815A86BA035474E0D00B6EDA2A8813DEE8C43626BA0CA7162B962187C492C84B40CBC,
    ),
    "cpu-token": (
        26,
        17,
        0xED2290D2129D34B11F196F0CDC5C14531B3FE951589971693D21435B48211364ACB148AE27D6B487135383B1441DB63F,
        0x5567BD84FF754DBF3AA62659C8F9BF7C5D25FFFA9B81A29E7B5BFE3D7D3B0F9B5C47FCA9FAC1CFDFFFF51EEDB367F9DF,
    ),
    "difficulty-picker": (
        52,
        17,
        0xA74058B290010A116D10E000110C028A008401009081448A460240100F23086C0C80209820A0814816D018208C164078,
        0xAF4C7AE8C07DAB8F6939E191135882CEA28C0105D48546DB4E21D4100723C8E5DED8E4D9B08ECB4F36F0BAA0CD76C364,
    ),
    "level-1": (
        17,
        21,
        0x15E0D88409028D20281C39BCCB02220ED01A965456CE29F153C84E6C90D008F65D9D36DCBD82B9E106264D86CC240CC4,
        0xDDF6DEED7C68E1A34F547395FDDF59DFEA4FF3F5CDF3E37E76BCCF79D9F37BF6B7FC76FEFC9370D6AEE74B4D1ECC09A2,
    ),
    "level-2": (
        17,
        21,
        0x35E5D1858B67896848301796C291410244929244BFEE2D79C38A8E4E911508761D9826DD2DC33AE1C71E71256D074194,
        0xCCDEFFCE7EEDFDEFEF5D7D1DF9BEDDDF7247D7F7AAF76776FEE7EF7DFBFA7BF677FDF4DCFCFF7B9E7DFF73EFDFEC47C6,
    ),
    "level-3": (
        17,
        21,
        0x16E0D184AA67992808371594C6D2C002C802925493EE2B7383908E4C10050D761D98349F2FE3BAE1441459246C064C90,
        0xDFFEFFCF7FADEFAFAF1C3F9DFDDEFFDFFACFD7F7CBF76374BEF5EE7D3BFF7FF6B7FDF6DADCDF73DEFCF573EEDFEC4EA6,
    ),
    "level-4": (
        17,
        21,
        0x35EAD9852B01CD2158572ABCCE9B022C4C189044A3C229DBDA980A6A320109F61C9A06D8CD621EC14E365505601603A2,
        0xFDD07F6D7FF9EFA68F5CE09C64F7DBFFF645B3E7EBF7EFF8F7BF2F5979637FB6F2FFD2BF8C5756DEFFF353EF53FC0FE2,
    ),
    "level-5": (
        17,
        21,
        0x36C8DBA5C86799291815159446D240264C12925497EC2BF5D4888B4C11050D361C9A34BF0DC3BEC10C1A5B443C97D1CC,
        0xFFFE7DCF5CBDEFAEBF1E7B9D7C9EBDFFFCCFF7F7CBF563F4C5F4EF79D3FF7FF6F67BF4DEDCDE73DEFD7F53CEDFFF5BE6,
    ),
    "level-6": (
        17,
        21,
        0x36E45385CB678928081511944652602644129244B7E429FDDE888AC811850D36199A169F0DE3BFC14F1A59447D1543CC,
        0xEFFEFDC6FFFDCFAEC81AFB952DFEFD7FF443D3E7F3F52DBCFAF4EFF9F17F7DF4F3A3C4DFFCDF77CCFFFF58CECFDD4DE6,
    ),
    "level-7": (
        17,
        21,
        0x35E8D9A60844ABA91A74A2B4CB03C02ECC1E900073E02FBDD1804F6CBBE089B70D1DA6BD29CEBBE906365F250D075980,
        0xFDF6D6CD7D6DC52D7D7CB99D7DDFFFFBC24BE5B2C4F1671E96F5EF799B6F7B72B7FFF4BB78DB72D69FF77BBBCF6F5FC2,
    ),
    "level-8": (
        17,
        21,
        0x17E0D384AB67896808371594C7D24026489A9254A7E42BF1CA918A4C10050D761C9A349F0DE3BEC14D1A51046C1641DC,
        0xDEFEFDCE7FFDEBEFEF1C7F957CDE3DFBF247F7E7EBF569F4F7F6EF79FA6F7FF672FFF4DED8DF77DEFCFF538EDEFC4BE4,
    ),
    "level-9": (
        17,
        21,
        0x17C051848A278968183415B4C3F24006CA02925C93ECA3F9C6908ACC52250C76DD9A349D8FE2BAC14C3A7105EC174CDD,
        0xDDFE7DCE7FFDEFEF2F1E5F9DE9DE3FFB7AC797CFBBF563D4FBF5EFFDFB5777F6F7FFF69858DF72DEFCFD63EE5EFC4FC6,
    ),
    "mario-label": (
        35,
        10,
        0x863CEF6503A1A93E94B2E00B7B42686E60409C1D63E10E8912ECA73D3A7F5F3021F1CD5B316E00852EC6A31DD8282483,
        0xFDFFA60FDFFBFD7FAEFAFFF3026ECEFADBD779793EF37EF6EFCA37FF5DFF6FFF5D46DFBFAF3FFEEF5C7FFAF7EFE3EE77,
    ),
    "p1": (
        26,
        19,
        0xCBB1C6573A37A5EC6F176064EDCBBA968E05D944AE8377AB3A0EC483E2D41748E296A59D1680CA9A81034897449A3403,
        0xE956F8FBDFA7E7FFFEBDC637F7F43EBC7FFDDD9FBFFBFFBE7EF77D7F7FFD11FFFBF2B79FD5FE6BD5DEDFBFFB7FDE7BE7,
    ),
    "random-stage": (
        130,
        33,
        0x52C06A848C219159D961867915C6F914021D9575C012DC043500C6C4B27690445611A17A81E6A84A01AAD8185E977904,
        0xF7EAEB327CF1F5C997F5CBFADFCE99DD1F4F97DFD0B7FD5DA582FFF5FA779FE6CFFD97EEADF7E8BB7FEBB99C5FBD3FFF,
    ),
    "rules": (
        167,
        23,
        0x110D5CAD1810C076564002030303564A00A91A8454B81210108E6E0D4631116581BE8184805B905487041220CC4351,
        0x413009DEB99B3F05E7743860122267F63D6BB5FA156EC1BD04AAA6E35B2335CE52DBDC38194D3BA64D4F5CE014CE3D3,
    ),
    "stages": (
        77,
        19,
        0xA23C264F89DEF72742492BC123761457D8A320452D6AD1D51D4550C7C92E306A1A4C22EF9FC846A31960B87A215F66E8,
        0x6E1A76AB9F1E7007684CDFF9C5E5AC51EAAF4771047C57FFBDC19287FB3CD6E63B9EEDED9F8A8E22F044B8DDE7E35CEA,
    ),
}


@cache
def pairs(width, height):
    rng = random.Random(124)
    return [
        (
            rng.randrange(height),
            rng.randrange(width),
            rng.randrange(height),
            rng.randrange(width),
        )
        for i in range(384)
    ]


def locate(im, key, rect):
    l, t, r, b = rect
    w, h, bits, mask = MARKS[key]
    scores = np.zeros((b - t - h + 1, r - l - w + 1), dtype=np.int16)
    sy, sx = scores.shape
    for i, (y, x, v, u) in enumerate(pairs(w, h)):
        if not (mask >> i) & 1:
            continue
        a = im[t + y : t + y + sy, l + x : l + x + sx]
        z = im[t + v : t + v + sy, l + u : l + u + sx]
        scores += (a > z) if (bits >> i) & 1 else (z > a)
    y, x = np.unravel_index(scores.argmax(), scores.shape)
    return round(100 * int(scores[y, x]) / mask.bit_count()), (
        int(l + x + w // 2),
        int(t + y + h // 2),
    )


def at(im, key, x, y):
    w, h, _, _ = MARKS[key]
    return locate(im, key, (x - 3, y - 3, x + w + 3, y + h + 3))[0] >= 84


def badge(im):
    scores = sorted(
        (locate(im, f"level-{i}", (740, 441, 761, 466))[0], i) for i in range(1, 10)
    )
    if scores[-1][0] < 80 or scores[-1][0] - scores[-2][0] < 3:
        raise ValueError(f"Unclear CPU level {scores[-2:]}")
    return scores[-1][1]


class Menu:
    def __init__(self, screen, controller, guard):
        self.screen = screen
        self.controller = controller
        self.guard = guard

    def read(self):
        self.guard()
        pixels = np.frombuffer(self.screen.read(), np.uint8).reshape(533, 853, 4)
        return pixels[:, :, :3].sum(axis=2, dtype=np.int16)

    def pulse(self, key=None, x=0, y=0, duration=0.085):
        self.guard()
        try:
            self.controller.send(pad(x, y, [key] if key else []))
            sleep(duration)
        finally:
            self.controller.release()
        sleep(0.1)

    def aim(self, x, y):
        deadline = monotonic() + 14
        last = None
        speed = 580
        while monotonic() < deadline:
            score, (cx, cy) = locate(self.read(), "p1", (0, 26, 853, 507))
            if score < 77:
                if last:
                    _, _, sx, sy, _ = last
                    self.pulse(None, -sx, -sy, 0.065)
                    last = None
                sleep(0.08)
                continue
            if last:
                px, py, sx, sy, seconds = last
                measured = ((cx - px) * sx - (cy - py) * sy) / seconds
                if measured > 40:
                    speed = min(1200, max(180, measured))
            dx, dy = x - cx, y - cy
            distance = hypot(dx, dy)
            if distance < 9:
                return
            sx, sy = 0.97 * dx / distance, -0.97 * dy / distance
            seconds = min(0.55, max(0.022, 0.8 * distance / speed))
            last = (cx, cy, sx, sy, seconds)
            self.pulse(None, sx, sy, seconds)
        raise ValueError(f"Could not aim at {x},{y}")

    def reach_roster(self):
        end = monotonic() + 100
        confirmed = False
        stage_seen = False
        backs = 0
        while monotonic() < end:
            im = self.read()
            if at(im, "characters", 232, 34):
                if not confirmed:
                    # A boot-time A press can skip the stage preview. Back out
                    # of character select and require a fresh visual confirmation.
                    if backs >= 2:
                        raise ValueError("Could not return to stage selection")
                    sleep(0.8)
                    self.pulse("B", duration=3.3 if not backs else 4.5)
                    backs += 1
                    stage_seen = False
                    sleep(0.65)
                    continue
                sleep(1)
                return
            if confirmed:
                sleep(0.2)
                continue
            if at(im, "stages", 528, 36):
                stage_seen = True
                if at(im, "battlefield", 51, 345):
                    sleep(0.2)
                    if at(self.read(), "battlefield", 51, 345):
                        print("Battlefield confirmed", flush=True)
                        self.pulse("A")
                        confirmed = True
                elif at(im, "random-stage", 78, 345):
                    self.pulse(None, 0.98, 0, 0.13)
                else:
                    self.pulse(None, -0.98, 0, 0.13)
                sleep(0.28)
            elif stage_seen:
                sleep(0.2)
            elif at(im, "challenges", 61, 37):
                self.pulse("B")
                sleep(0.8)
            else:
                self.pulse("A")
                sleep(2.0 if at(im, "rules", 64, 36) else 0.65)
        raise ValueError(
            "Expected English Normal Battlefield picker and character select"
        )

    def configure(self, kind=15):
        im = self.read()
        score, (x, _) = locate(im, "mario-label", (10, 85, 115, 107))
        cpu, (cx, cy) = locate(im, "cpu-token", (35, 60, 820, 323))
        if score < 79 or cpu < 80 or min(abs(x - i) for i in (42, 74)) > 5:
            raise ValueError(f"Expected standard roster and CPU token ({score}, {cpu})")
        # The supported fighters use the same roster index and fighter ID.
        row, col = divmod(kind, 13 if x < 58 else 12)
        bx, by = x + 64 * col, 84 + 43 * row
        self.aim(x + 20, 103)
        self.pulse("A")
        sleep(0.25)
        if abs(cx - bx) > 18 or abs(cy - by) > 15:
            self.aim(cx + 20, cy + 19)
            self.pulse("A")
            sleep(0.15)
            self.aim(bx + 20, by + 19)
            self.pulse("A")
            sleep(0.3)
        for attempt in range(3):
            level = badge(self.read())
            if level == 9:
                sleep(0.45)
                if badge(self.read()) == 9:
                    print("CPU level 9 confirmed twice", flush=True)
                    return
            for y in (470, 476, 464, 469):
                self.aim(704, y)
                if self.read()[452, 775] < 620:
                    continue
                self.pulse("A")
                sleep(0.3)
                if at(self.read(), "difficulty-picker", 579, 320):
                    break
            else:
                raise ValueError("Difficulty picker did not open")
            sleep(0.35)
            for _ in range(min(level, 9 - level)):
                self.pulse(None, 0, -0.96 if level <= 4 else 0.96, 0.09)
                sleep(0.15)
            sleep(0.3)
            self.pulse("A")
            sleep(0.55)
        raise ValueError("Could not verify level 9")
