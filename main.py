#!/usr/bin/env python3
"""
The Sky Waited For This Exact Second
------------------------------------
One frame, one joke: the laundry has *just* gone out, one hand is still
on the last clothespin -- and that is precisely when the first fat
raindrops arrive, directly over the clothesline and nowhere else.
Sunny sky at the edges, one rude storm cloud in the middle.

Pure Python 3 standard library.  A tiny software renderer (supersampled
2x, then box-downscaled for clean edges) plus a hand-rolled PNG encoder
(zlib + struct).  No PIL, no assets, no fonts, no text.

Run:  python3 main.py            -> writes /output/entry.png
      python3 main.py out.png    -> writes to the given path (local test)
"""

import math
import os
import struct
import sys
import zlib

W = H = 1024          # final image size
SS = 2                # supersampling factor for anti-aliased edges
CW, CH = W * SS, H * SS

# ---------------------------------------------------------------- palette
INK      = (38, 45, 64)      # outlines
SKY_TOP  = (74, 163, 235)
SKY_BOT  = (196, 232, 250)
SUN      = (255, 205, 55)
SUN_PALE = (255, 236, 160)
CLOUD_W  = (255, 255, 255)
STORM    = (72, 78, 102)
STORM_HI = (105, 112, 140)
RAIN     = (43, 156, 245)
RAIN_HI  = (190, 228, 255)
GRASS_T  = (96, 186, 92)
GRASS_B  = (52, 140, 66)
GRASS_SH = (58, 128, 74)
FENCE    = (226, 196, 152)
FENCE_SH = (196, 168, 128)
WOOD     = (146, 98, 58)
WOOD_DK  = (110, 70, 40)
RED      = (232, 62, 72)
RED_WET  = (198, 54, 68)
WHITE    = (250, 250, 246)
TOWEL_WET = (168, 195, 216)
TEAL     = (18, 166, 166)
JEANS    = (52, 96, 196)
JEANS_WET = (36, 66, 146)
YELLOW   = (255, 190, 36)
YELLOW_WET = (222, 144, 26)
PINK     = (244, 114, 182)
SKIN     = (243, 178, 132)
SKIN_SH  = (224, 148, 104)
HAIR     = (74, 44, 34)
OWNER_TOP = (14, 149, 148)
OWNER_TOP_DK = (10, 116, 118)
PANTS    = (44, 52, 92)
BASKET   = (198, 146, 84)
BASKET_DK = (158, 110, 58)
BLUSH    = (248, 150, 140)
MOUTH    = (122, 36, 44)


class Canvas:
    """RGB pixel buffer with flat-shaded cartoon primitives."""

    def __init__(self, w, h):
        self.w, self.h = w, h
        self.buf = bytearray(w * h * 3)

    # -- low level ------------------------------------------------------
    def _span(self, y, x0, x1, color):
        if y < 0 or y >= self.h:
            return
        x0 = max(0, x0)
        x1 = min(self.w - 1, x1)
        if x1 < x0:
            return
        i = (y * self.w + x0) * 3
        n = x1 - x0 + 1
        self.buf[i:i + n * 3] = bytes(color) * n

    @staticmethod
    def _s(v):
        return int(round(v * SS))

    # -- shapes (coordinates are in final-image space) ------------------
    def vgradient(self, y0, y1, c_top, c_bot):
        y0s, y1s = self._s(y0), self._s(y1)
        for y in range(y0s, min(y1s, self.h)):
            t = (y - y0s) / max(1, (y1s - y0s))
            c = tuple(int(c_top[k] + (c_bot[k] - c_top[k]) * t)
                      for k in range(3))
            self._span(y, 0, self.w - 1, c)

    def rect(self, x0, y0, x1, y1, color):
        for y in range(self._s(y0), self._s(y1) + 1):
            self._span(y, self._s(x0), self._s(x1), color)

    def ellipse(self, cx, cy, rx, ry, color):
        cx, cy, rx, ry = self._s(cx), self._s(cy), self._s(rx), self._s(ry)
        for y in range(cy - ry, cy + ry + 1):
            t = (y - cy) / ry if ry else 0.0
            if abs(t) > 1:
                continue
            dx = int(rx * math.sqrt(max(0.0, 1.0 - t * t)))
            self._span(y, cx - dx, cx + dx, color)

    def circle(self, cx, cy, r, color):
        self.ellipse(cx, cy, r, r, color)

    def polygon(self, pts, color):
        pts = [(self._s(x), self._s(y)) for x, y in pts]
        ys = [p[1] for p in pts]
        for y in range(min(ys), max(ys) + 1):
            nodes = []
            for i in range(len(pts)):
                x0, y0 = pts[i]
                x1, y1 = pts[(i + 1) % len(pts)]
                if y0 == y1:
                    continue
                if min(y0, y1) <= y < max(y0, y1):
                    nodes.append(x0 + (y - y0) * (x1 - x0) / (y1 - y0))
            nodes.sort()
            for i in range(0, len(nodes) - 1, 2):
                self._span(y, int(math.ceil(nodes[i])),
                           int(math.floor(nodes[i + 1])), color)

    def line(self, x0, y0, x1, y1, width, color):
        dist = math.hypot(x1 - x0, y1 - y0)
        steps = max(1, int(dist * SS / max(1.0, width * SS * 0.35)))
        r = width / 2.0
        for i in range(steps + 1):
            t = i / steps
            self.circle(x0 + (x1 - x0) * t, y0 + (y1 - y0) * t, r, color)

    def polyline(self, pts, width, color, close=False):
        seq = list(pts) + ([pts[0]] if close else [])
        for a, b in zip(seq, seq[1:]):
            self.line(a[0], a[1], b[0], b[1], width, color)

    def outlined_polygon(self, pts, fill, width=6, outline=INK):
        self.polygon(pts, fill)
        self.polyline(pts, width, outline, close=True)

    def outlined_ellipse(self, cx, cy, rx, ry, fill, width=6, outline=INK):
        self.ellipse(cx, cy, rx + width / 2, ry + width / 2, outline)
        self.ellipse(cx, cy, rx, ry, fill)

    def rounded_rect(self, x0, y0, x1, y1, r, color):
        self.rect(x0 + r, y0, x1 - r, y1, color)
        self.rect(x0, y0 + r, x1, y1 - r, color)
        for cx, cy in ((x0 + r, y0 + r), (x1 - r, y0 + r),
                       (x0 + r, y1 - r), (x1 - r, y1 - r)):
            self.circle(cx, cy, r, color)

    def outlined_rounded_rect(self, x0, y0, x1, y1, r, fill, width=6):
        self.rounded_rect(x0 - width / 2, y0 - width / 2,
                          x1 + width / 2, y1 + width / 2, r + width / 2, INK)
        self.rounded_rect(x0, y0, x1, y1, r, fill)

    # -- output ---------------------------------------------------------
    def downscale(self):
        """Box-filter SS x SS blocks down to the final size."""
        out = bytearray(W * H * 3)
        src, sw = self.buf, self.w
        for y in range(H):
            r0 = (2 * y) * sw * 3
            r1 = (2 * y + 1) * sw * 3
            o = y * W * 3
            for x in range(W):
                i = x * 6
                j = o + x * 3
                out[j]     = (src[r0 + i]     + src[r0 + i + 3] +
                              src[r1 + i]     + src[r1 + i + 3]) >> 2
                out[j + 1] = (src[r0 + i + 1] + src[r0 + i + 4] +
                              src[r1 + i + 1] + src[r1 + i + 4]) >> 2
                out[j + 2] = (src[r0 + i + 2] + src[r0 + i + 5] +
                              src[r1 + i + 2] + src[r1 + i + 5]) >> 2
        return out


def write_png(path, pixels):
    def chunk(tag, data):
        c = struct.pack(">I", len(data)) + tag + data
        return c + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    raw = bytearray()
    stride = W * 3
    for y in range(H):
        raw.append(0)                       # filter: none
        raw += pixels[y * stride:(y + 1) * stride]
    png = (b"\x89PNG\r\n\x1a\n"
           + chunk(b"IHDR", struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0))
           + chunk(b"IDAT", zlib.compress(bytes(raw), 9))
           + chunk(b"IEND", b""))
    folder = os.path.dirname(os.path.abspath(path))
    os.makedirs(folder, exist_ok=True)
    with open(path, "wb") as fh:
        fh.write(png)
    return len(png)


# ---------------------------------------------------------------- helpers
def raindrop(cv, cx, cy, size, tilt=-6):
    """One fat teardrop, tip up, round belly down."""
    pts = []
    for i in range(25):
        t = i / 24.0 * 2 * math.pi
        # narrow at the top, fat round belly at the bottom
        x = math.sin(t) * size * 0.62 * (1.0 - 0.45 * max(0.0, -math.cos(t)))
        y = -math.cos(t) * size
        if y < 0:                            # stretch the tip upward
            y *= 1.55
            x *= 0.55
        pts.append((cx + x + tilt * (-y) / (size * 2.0), cy + y))
    cv.polygon(pts, RAIN)
    cv.polyline(pts, 4, (28, 96, 168), close=True)
    cv.ellipse(cx - size * 0.22, cy + size * 0.35,
               size * 0.16, size * 0.30, RAIN_HI)


def splash(cv, cx, cy, scale=1.0):
    """Little crown where a drop has just landed."""
    for dx, dy in ((-26, -16), (-13, -26), (0, -30), (13, -26), (26, -16)):
        cv.line(cx, cy, cx + dx * scale, cy + dy * scale, 5, RAIN)
        cv.circle(cx + dx * scale, cy + dy * scale, 5.5 * scale, RAIN)
    cv.ellipse(cx, cy + 3, 24 * scale, 6 * scale, RAIN)


def clothespin(cv, x, y):
    cv.outlined_rounded_rect(x - 8, y - 20, x + 8, y + 16, 6,
                             (240, 205, 130), width=4)
    cv.line(x, y - 18, x, y + 12, 3, WOOD_DK)


def cloud(cv, cx, cy, scale, base, hi):
    for dx, dy, r in ((-150, 18, 62), (-88, -22, 82), (0, -42, 98),
                      (92, -20, 84), (156, 20, 60), (0, 26, 88)):
        cv.circle(cx + dx * scale, cy + dy * scale, r * scale, base)
    cv.ellipse(cx, cy + 34 * scale, 205 * scale, 46 * scale, base)
    for dx, dy, r in ((-88, -34, 58), (6, -56, 68), (96, -32, 56)):
        cv.circle(cx + dx * scale, cy + dy * scale, r * scale, hi)


# ------------------------------------------------------------------- scene
def draw():
    cv = Canvas(CW, CH)

    # sky + sun that was shining a second ago
    cv.vgradient(0, 1024, SKY_TOP, SKY_BOT)
    for ang in range(0, 360, 30):
        a = math.radians(ang)
        cv.line(108 + 78 * math.cos(a), 108 + 78 * math.sin(a),
                108 + 112 * math.cos(a), 108 + 112 * math.sin(a),
                13, SUN_PALE)
    cv.outlined_ellipse(108, 108, 62, 62, SUN, width=6)
    cv.circle(88, 92, 10, SUN_PALE)
    cloud(cv, 922, 96, 0.42, CLOUD_W, (240, 248, 255))   # innocent cloud
    cloud(cv, 92, 300, 0.34, CLOUD_W, (240, 248, 255))

    # fence + bushes
    cv.rect(0, 688, 1024, 868, FENCE)
    for y in (688, 748, 808, 868):
        cv.line(0, y, 1024, y, 5, FENCE_SH)
    for x in range(42, 1024, 86):
        cv.line(x, 688, x, 868, 4, FENCE_SH)
    # the storm's shadow sits exactly over the line, nowhere else
    cv.polygon([(210, 688), (820, 688), (880, 868), (150, 868)], FENCE_SH)
    for y in (748, 808):
        cv.line(170, y, 860, y, 5, (172, 144, 106))
    for bx, br in ((40, 74), (150, 58), (905, 66), (990, 80)):
        cv.circle(bx, 862, br, (46, 132, 66))
        cv.circle(bx - br * 0.4, 862 - br * 0.45, br * 0.55, (66, 158, 82))

    # grass
    cv.vgradient(852, 1024, GRASS_T, GRASS_B)
    cv.ellipse(512, 946, 360, 62, GRASS_SH)              # cloud shadow
    for gx in range(24, 1024, 34):                       # grass tufts
        hgt = 20 + (gx * 7) % 16
        cv.line(gx, 1018, gx - 7, 1018 - hgt, 5, (44, 128, 58))
        cv.line(gx + 8, 1018, gx + 15, 1018 - hgt, 5, (44, 128, 58))
    for fx, fy, fc in ((70, 930, PINK), (128, 972, YELLOW), (936, 940, PINK),
                       (982, 982, WHITE), (52, 986, WHITE)):
        for dx, dy in ((-9, 0), (9, 0), (0, -9), (0, 9)):
            cv.circle(fx + dx, fy + dy, 7, fc)
        cv.circle(fx, fy, 5, SUN)

    # clothesline posts
    for px in (96, 928):
        cv.outlined_rounded_rect(px - 15, 292, px + 15, 892, 10, WOOD, 6)
        cv.line(px - 34, 330, px + 34, 330, 14, WOOD_DK)  # crossbar
        cv.line(px, 330, px, 880, 4, WOOD_DK)
    # sagging line
    line_pts = [(96 + 832 * t / 40.0,
                 318 + 46 * math.sin(math.pi * t / 40.0)) for t in range(41)]
    cv.polyline(line_pts, 6, INK)

    def line_y(x):
        return 318 + 46 * math.sin(math.pi * (x - 96) / 832.0)

    # ---- laundry: still bright and dry, except where the drops landed
    # red T-shirt
    shirt = [(168, 348), (216, 330), (257, 354), (298, 330), (346, 348),
             (326, 414), (306, 400), (306, 548), (208, 548), (208, 400),
             (188, 414)]
    cv.outlined_polygon(shirt, RED, 7)
    cv.ellipse(257, 346, 30, 15, RED_WET)                # collar
    cv.ellipse(234, 396, 28, 20, RED_WET)                # wet patch spreading
    cv.ellipse(264, 412, 18, 20, RED_WET)
    cv.line(242, 410, 240, 440, 8, RED_WET)              # short drip streaks
    cv.line(270, 426, 272, 452, 7, RED_WET)
    cv.circle(257, 500, 13, WHITE)                       # cheerful print
    # white towel with teal stripes
    cv.outlined_rounded_rect(362, 356, 486, 592, 12, WHITE, 7)
    for sy in (396, 436, 540):
        cv.rect(368, sy, 480, sy + 20, TEAL)
    cv.ellipse(402, 468, 26, 20, TOWEL_WET)              # wet patch spreading
    cv.ellipse(434, 480, 24, 22, TOWEL_WET)
    cv.ellipse(418, 496, 20, 16, TOWEL_WET)
    cv.line(406, 486, 404, 522, 7, TOWEL_WET)            # drip streaks
    cv.line(438, 496, 440, 528, 7, TOWEL_WET)
    cv.ellipse(458, 402, 20, 15, TOWEL_WET)
    # blue jeans
    jeans = [(508, 352), (614, 352), (622, 626), (574, 626), (562, 478),
             (550, 626), (502, 626)]
    cv.outlined_polygon(jeans, JEANS, 7)
    cv.rect(508, 352, 614, 388, JEANS_WET)
    cv.line(561, 392, 561, 470, 5, JEANS_WET)
    cv.ellipse(532, 512, 24, 32, JEANS_WET)              # wet leg
    cv.line(532, 536, 531, 566, 8, JEANS_WET)
    cv.rect(504, 596, 548, 620, JEANS_WET)
    cv.rect(576, 596, 620, 620, JEANS_WET)
    # yellow dress
    dress = [(636, 338), (670, 362), (698, 362), (732, 338), (718, 430),
             (746, 556), (622, 556), (650, 430)]
    cv.outlined_polygon(dress, YELLOW, 7)
    cv.rect(648, 424, 720, 448, (244, 128, 44))
    cv.ellipse(684, 486, 28, 22, YELLOW_WET)             # wet spot spreading
    cv.line(684, 502, 683, 532, 8, YELLOW_WET)
    cv.circle(656, 500, 9, WHITE)
    cv.circle(714, 524, 9, WHITE)
    # a pair of socks, still blissfully dry-ish
    for sx, sc in ((800, PINK), (852, TEAL)):
        sock = [(sx, 336), (sx + 34, 336), (sx + 34, 424),
                (sx + 58, 452), (sx + 52, 486), (sx, 486)]
        cv.outlined_polygon(sock, sc, 6)
        cv.rect(sx + 2, 356, sx + 32, 372, WHITE)
    # clothespins over the line
    for px in (196, 318, 386, 462, 522, 600, 646, 722, 814, 866):
        clothespin(cv, px, line_y(px))

    # ---- the owner, frozen mid-realisation
    # legs (one step already taken toward the house, too late)
    cv.outlined_polygon([(740, 806), (796, 806), (788, 952), (730, 952)],
                        PANTS, 7)
    cv.outlined_polygon([(800, 806), (858, 806), (880, 940), (828, 952)],
                        PANTS, 7)
    cv.outlined_ellipse(748, 964, 44, 17, RED, 6)        # shoes
    cv.outlined_ellipse(866, 956, 42, 17, RED, 6)
    # torso
    cv.outlined_polygon([(716, 676), (876, 676), (892, 830), (702, 830)],
                        OWNER_TOP, 7)
    cv.rect(706, 788, 888, 830, OWNER_TOP_DK)
    cv.circle(796, 736, 17, YELLOW)                      # shirt print
    # raised arm: hand STILL on the last clothespin
    cv.line(730, 700, 690, 540, 40, OWNER_TOP)           # sleeve
    cv.line(690, 540, 720, 372, 32, SKIN)
    cv.outlined_ellipse(722, 356, 24, 27, SKIN, 6)       # hand on the pin
    for fx in (706, 720, 734):
        cv.line(fx, 340, fx - 2, 322, 7, SKIN_SH)
    clothespin(cv, 722, line_y(722))                     # pin still in hand
    # other arm down to the now-useless empty basket
    cv.line(868, 702, 892, 792, 38, OWNER_TOP)
    cv.line(892, 792, 906, 838, 30, SKIN)
    cv.outlined_ellipse(908, 844, 21, 21, SKIN, 6)
    # head, turned up at the sky in disbelief
    cv.rect(772, 622, 820, 690, SKIN_SH)                 # neck
    cv.outlined_ellipse(796, 552, 86, 92, SKIN, 7)
    cv.circle(712, 562, 17, SKIN)                        # ears
    cv.circle(880, 562, 17, SKIN)
    cv.circle(884, 464, 32, HAIR)                        # bun
    cv.ellipse(796, 486, 88, 52, HAIR)                   # hair cap
    cv.ellipse(796, 512, 80, 40, SKIN)                   # face opening
    # wide eyes, pupils rolled up at the cloud
    for ex in (758, 830):
        cv.outlined_ellipse(ex, 548, 23, 30, WHITE, 5)
        cv.circle(ex - 4, 532, 10, INK)
        cv.circle(ex - 7, 528, 3.5, WHITE)
    cv.polyline([(732, 502), (756, 490), (782, 500)], 8, HAIR)   # brows up
    cv.polyline([(808, 500), (832, 488), (856, 498)], 8, HAIR)
    cv.line(796, 566, 788, 590, 6, SKIN_SH)              # nose
    cv.outlined_ellipse(796, 622, 19, 25, MOUTH, 5)      # "oh no" mouth
    cv.ellipse(796, 636, 12, 9, (232, 110, 120))         # tongue
    cv.ellipse(736, 604, 17, 11, BLUSH)
    cv.ellipse(858, 604, 17, 11, BLUSH)

    # laundry basket (empty -- everything is already on the line, of course)
    cv.polyline([(852, 856), (908, 792), (964, 856)], 9, BASKET_DK)
    cv.outlined_polygon([(842, 852), (976, 852), (952, 968), (866, 968)],
                        BASKET, 7)
    for wy in (884, 916, 944):
        cv.line(850 + (wy - 852) * 0.18, wy, 968 - (wy - 852) * 0.18, wy,
                6, BASKET_DK)
    for wx in (884, 910, 936):
        cv.line(wx, 856, wx - 6, 964, 6, BASKET_DK)
    cv.rect(838, 842, 980, 866, BASKET_DK)

    # ---- the storm cloud that waited for exactly this moment
    cloud(cv, 512, 150, 1.55, STORM, STORM_HI)
    # one small, smug lightning bolt
    cv.outlined_polygon([(838, 168), (806, 238), (830, 238), (800, 312),
                         (862, 226), (834, 226), (862, 168)], SUN, 5)

    # ---- the first fat drops: ONLY over the laundry
    drops = [(214, 292, 17), (300, 262, 21), (388, 300, 16), (452, 256, 22),
             (528, 296, 17), (596, 258, 20), (668, 298, 16), (742, 264, 19),
             (812, 300, 15), (258, 386, 13), (486, 392, 13), (628, 404, 12),
             (756, 428, 12)]   # one headed for her forehead
    for dx, dy, ds in drops:
        cv.line(dx + 8, dy - ds * 2.6, dx + 3, dy - ds * 1.7, 5, RAIN)
        raindrop(cv, dx, dy, ds)
    # splashes where the very first ones have just landed
    splash(cv, 257, 356, 1.05)       # on the red shirt
    splash(cv, 424, 362, 1.0)        # on the towel
    splash(cv, 561, 358, 0.95)       # on the jeans
    splash(cv, 664, 368, 0.9)        # on the dress shoulder
    splash(cv, 470, 896, 0.8)        # first one reaches the grass
    splash(cv, 610, 922, 0.7)

    return cv


def main(argv):
    out = argv[1] if len(argv) > 1 else "/output/entry.png"
    size = write_png(out, draw().downscale())
    print(f"wrote {out} ({W}x{H}, {size} bytes)")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
