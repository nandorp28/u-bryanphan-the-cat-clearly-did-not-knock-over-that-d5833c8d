# SPDX-License-Identifier: MIT
"""The cat clearly did not knock over that mug.

A prim white cat sits beside a toppled coffee mug, staring deadpan at the
viewer. The evidence says otherwise: a coffee splash across its muzzle with
a drip hanging from its chin, and its tail tip still hooked through the
mug's handle. Pure stdlib: a small supersampling rasteriser plus a PNG
encoder, so the grader image needs nothing beyond Python itself.
"""

import math
import os
import struct
import zlib

SIZE = 1024
SS = 2                      # supersample factor for clean edges
W = SIZE * SS
H = SIZE * SS

# Palette: warm kitchen light, white fur so the coffee evidence pops,
# one coral mug as the only loud colour besides the spill.
WALL_TOP = (250, 231, 199)
WALL_BOT = (243, 205, 158)
TABLE_TOP = (196, 132, 82)
TABLE_BOT = (158, 98, 58)
GLOW = (255, 244, 214)
FUR = (253, 248, 238)
FUR_SHADE = (238, 222, 198)
GINGER = (232, 145, 74)
GINGER_DARK = (199, 108, 48)
PINK = (244, 160, 160)
NOSE = (226, 110, 118)
AMBER = (245, 176, 65)
INK = (38, 30, 28)
COFFEE = (96, 52, 28)
COFFEE_DARK = (70, 36, 18)
COFFEE_LIGHT = (140, 86, 46)
MUG = (216, 72, 60)
MUG_DARK = (176, 48, 40)
MUG_CREAM = (252, 240, 220)
SHADOW = (90, 52, 30)


class Canvas:
    """RGB byte buffer with a handful of filled-shape primitives.

    Coordinates are given in final 1024-space and scaled internally.
    Colours are (r, g, b) or (r, g, b, a) with a in 0..255.
    """

    def __init__(self):
        self.buf = bytearray(W * H * 3)

    def _blend_row(self, y, x0, x1, colour):
        if y < 0 or y >= H:
            return
        x0 = max(0, x0)
        x1 = min(W - 1, x1)
        if x1 < x0:
            return
        r, g, b = colour[0], colour[1], colour[2]
        a = colour[3] if len(colour) > 3 else 255
        base = (y * W + x0) * 3
        if a >= 255:
            span = bytes((r, g, b)) * (x1 - x0 + 1)
            self.buf[base:base + len(span)] = span
        else:
            inv = 255 - a
            buf = self.buf
            for i in range(base, base + (x1 - x0 + 1) * 3, 3):
                buf[i] = (r * a + buf[i] * inv) // 255
                buf[i + 1] = (g * a + buf[i + 1] * inv) // 255
                buf[i + 2] = (b * a + buf[i + 2] * inv) // 255

    def vgradient(self, y0, y1, top, bottom):
        for yy in range(int(y0 * SS), int(y1 * SS)):
            t = (yy / SS - y0) / max(1.0, (y1 - y0))
            colour = tuple(int(top[i] + (bottom[i] - top[i]) * t)
                           for i in range(3))
            self._blend_row(yy, 0, W - 1, colour)

    def ellipse(self, cx, cy, rx, ry, colour):
        cx, cy, rx, ry = cx * SS, cy * SS, rx * SS, ry * SS
        y0, y1 = int(cy - ry), int(cy + ry)
        for y in range(y0, y1 + 1):
            dy = (y - cy) / ry
            if abs(dy) >= 1.0:
                continue
            half = rx * math.sqrt(1.0 - dy * dy)
            self._blend_row(y, int(cx - half), int(cx + half), colour)

    def polygon(self, points, colour):
        pts = [(x * SS, y * SS) for x, y in points]
        ys = [p[1] for p in pts]
        for y in range(int(min(ys)), int(max(ys)) + 1):
            nodes = []
            for i in range(len(pts)):
                x1, y1 = pts[i]
                x2, y2 = pts[(i + 1) % len(pts)]
                if (y1 <= y < y2) or (y2 <= y < y1):
                    nodes.append(x1 + (y - y1) * (x2 - x1) / (y2 - y1))
            nodes.sort()
            for i in range(0, len(nodes) - 1, 2):
                self._blend_row(y, int(nodes[i]), int(nodes[i + 1]), colour)

    def capsule(self, x1, y1, x2, y2, radius, colour):
        steps = max(2, int(math.hypot(x2 - x1, y2 - y1) / 3))
        for i in range(steps + 1):
            t = i / steps
            self.ellipse(x1 + (x2 - x1) * t, y1 + (y2 - y1) * t,
                         radius, radius, colour)

    def arc(self, cx, cy, rx, ry, start_deg, end_deg, width, colour):
        steps = max(8, int(abs(end_deg - start_deg) / 3))
        prev = None
        for i in range(steps + 1):
            ang = math.radians(start_deg + (end_deg - start_deg) * i / steps)
            p = (cx + rx * math.cos(ang), cy + ry * math.sin(ang))
            if prev is not None:
                self.capsule(prev[0], prev[1], p[0], p[1], width / 2, colour)
            prev = p

    def blob(self, cx, cy, rx, ry, wobble, colour, seed=0):
        """Irregular puddle/splash outline from summed sine wobbles."""
        pts = []
        for i in range(72):
            ang = 2 * math.pi * i / 72
            k = 1.0 + wobble * (0.6 * math.sin(3 * ang + seed)
                                + 0.4 * math.sin(5 * ang + seed * 2.7))
            pts.append((cx + rx * k * math.cos(ang),
                        cy + ry * k * math.sin(ang)))
        self.polygon(pts, colour)


def draw_background(c):
    c.vgradient(0, 712, WALL_TOP, WALL_BOT)
    # soft window glow behind the cat
    c.ellipse(400, 380, 360, 340, GLOW + (70,))
    c.ellipse(400, 380, 270, 255, GLOW + (70,))
    # table
    c.vgradient(712, SIZE, TABLE_TOP, TABLE_BOT)
    c.polygon([(0, 712), (SIZE, 712), (SIZE, 724), (0, 724)],
              (222, 160, 104))
    # a few quiet plank seams
    for x in (150, 430, 720):
        c.capsule(x, 726, x - 60, SIZE, 3, (140, 86, 50, 90))


def draw_spill(c):
    # main puddle spreading from the mug mouth toward the cat's paws
    c.blob(690, 862, 250, 62, 0.16, COFFEE, seed=1.3)
    c.blob(700, 856, 205, 48, 0.14, COFFEE_LIGHT + (110,), seed=4.1)
    c.blob(520, 880, 95, 30, 0.2, COFFEE, seed=2.2)
    # splash droplets flung toward the cat
    for x, y, r in ((452, 838, 13), (486, 812, 9), (430, 872, 8),
                    (905, 820, 11), (940, 862, 8), (612, 800, 7),
                    (560, 824, 6), (862, 786, 6)):
        c.ellipse(x, y, r, r * 0.72, COFFEE)
    # glossy streak on the puddle
    c.ellipse(660, 846, 110, 16, (255, 230, 200, 60))


def draw_tail(c):
    """Tail sweeps right along the table and up to the mug handle."""
    tail = [(500, 848), (600, 880), (715, 884), (815, 862),
            (880, 806), (902, 742)]
    for a, b in zip(tail, tail[1:]):
        c.capsule(a[0], a[1], b[0], b[1], 24, FUR)
    c.capsule(500, 848, 600, 880, 24, FUR_SHADE + (60,))
    for x, y in ((655, 884), (765, 878), (852, 834)):
        c.ellipse(x, y, 13, 22, GINGER + (210,))


def draw_mug(c):
    """Coral mug lying on its side, mouth to the left, still rocking."""
    # shadow
    c.ellipse(790, 884, 195, 36, SHADOW + (110,))
    # body: tapered barrel lying sideways, big enough to read at a glance
    c.polygon([(652, 646), (878, 612), (896, 822), (670, 852)], MUG)
    c.polygon([(652, 646), (878, 612), (886, 692), (660, 724)],
              (234, 100, 86))
    # cream stripe near the base
    c.polygon([(824, 618), (878, 612), (896, 822), (842, 828)], MUG_CREAM)
    # handle: a thick ring standing up at the base end; the tail threads it
    c.arc(908, 688, 56, 84, -95, 255, 34, MUG_DARK)
    c.arc(908, 688, 56, 84, -95, 255, 22, MUG)
    # mouth rim and the coffee still inside
    c.ellipse(660, 749, 38, 106, MUG_CREAM)
    c.ellipse(660, 749, 28, 90, COFFEE_DARK)
    c.ellipse(650, 712, 11, 38, COFFEE_LIGHT + (170,))
    # drip escaping the lower lip into the puddle
    c.capsule(634, 826, 622, 864, 10, COFFEE)
    c.ellipse(622, 872, 14, 10, COFFEE)
    # rocking motion arcs above the barrel
    c.arc(775, 730, 180, 158, 205, 252, 9, (160, 100, 60, 140))
    c.arc(775, 730, 212, 186, 210, 246, 8, (160, 100, 60, 95))
    # steam curls rising from the mouth
    for x, sway in ((618, 15), (700, -13)):
        pts = [(x + sway * math.sin(t * 2.6), 660 - t * 130)
               for t in (i / 20 for i in range(21))]
        for a, b in zip(pts, pts[1:]):
            c.capsule(a[0], a[1], b[0], b[1], 4, (255, 252, 246, 75))


def draw_cat(c):
    # ground shadow
    c.ellipse(385, 888, 235, 40, SHADOW + (120,))

    # tail tip poking through the mug handle, coffee-dipped: the smoking gun
    c.capsule(902, 742, 908, 688, 24, FUR)
    c.capsule(908, 688, 900, 640, 23, FUR)
    c.ellipse(898, 628, 26, 24, COFFEE)
    c.ellipse(906, 662, 12, 18, GINGER + (210,))

    # haunches and body: a prim pear, sitting bolt upright
    c.ellipse(262, 792, 108, 104, FUR)
    c.ellipse(508, 792, 108, 104, FUR)
    c.ellipse(385, 720, 178, 205, FUR)
    c.ellipse(385, 760, 128, 150, (255, 252, 246))
    # side shading
    c.ellipse(238, 730, 52, 140, FUR_SHADE + (120,))
    c.ellipse(532, 730, 52, 140, FUR_SHADE + (120,))

    # front legs pressed together, paws side by side: the picture of virtue
    c.capsule(348, 730, 344, 862, 34, FUR)
    c.capsule(424, 730, 428, 862, 34, FUR)
    c.capsule(386, 760, 386, 856, 4, FUR_SHADE)
    c.ellipse(344, 874, 42, 24, FUR)
    c.ellipse(428, 874, 42, 24, FUR)
    for x in (330, 358, 414, 442):
        c.capsule(x, 862, x, 884, 3, FUR_SHADE)

    # ears, one ginger, both pricked in innocent attention
    c.polygon([(238, 300), (252, 128), (368, 216)], FUR)
    c.polygon([(532, 300), (518, 128), (402, 216)], GINGER)
    c.polygon([(262, 272), (270, 168), (340, 222)], PINK)
    c.polygon([(508, 272), (500, 168), (430, 222)], (250, 196, 178))

    # head
    c.ellipse(385, 392, 196, 178, FUR)
    c.ellipse(385, 452, 150, 118, (255, 252, 246))
    # ginger cap patch over the right ear side
    c.ellipse(500, 288, 68, 52, GINGER + (215,))
    c.ellipse(300, 262, 60, 40, FUR_SHADE + (90,))

    # raised brows: who, me?
    c.arc(308, 318, 52, 30, 200, 330, 9, (196, 164, 128))
    c.arc(462, 318, 52, 30, 210, 340, 9, (170, 110, 62))

    # huge level eyes, staring straight at the viewer
    for cx in (308, 462):
        c.ellipse(cx, 392, 58, 64, (255, 255, 255))
        c.ellipse(cx, 396, 46, 52, AMBER)
        c.ellipse(cx, 398, 30, 38, INK)
        c.ellipse(cx - 14, 376, 12, 14, (255, 255, 255))
        c.ellipse(cx + 16, 418, 6, 7, (255, 255, 255, 200))
    # upper lids, calm and unbothered
    c.arc(308, 392, 58, 64, 185, 355, 8, (120, 92, 70))
    c.arc(462, 392, 58, 64, 185, 355, 8, (120, 92, 70))

    # nose and a tiny flat deadpan mouth
    c.polygon([(368, 478), (402, 478), (385, 498)], NOSE)
    c.capsule(385, 498, 385, 512, 4, (150, 100, 92))
    c.capsule(362, 518, 408, 518, 5, (120, 84, 78))

    # whiskers, stiff with dignity
    for sx, sy, ex, ey in ((268, 486, 150, 462), (266, 512, 156, 520),
                           (502, 486, 620, 462), (504, 512, 614, 520)):
        c.capsule(sx, sy, ex, ey, 3, (210, 190, 168))

    # THE EVIDENCE: coffee splash across muzzle and chest, drip on the chin
    c.blob(385, 530, 122, 50, 0.26, COFFEE, seed=0.7)
    c.blob(324, 494, 54, 32, 0.3, COFFEE, seed=2.9)
    c.blob(450, 498, 48, 29, 0.3, COFFEE, seed=5.1)
    c.blob(385, 606, 62, 46, 0.24, COFFEE + (225,), seed=3.4)
    c.capsule(385, 566, 385, 606, 12, COFFEE)
    c.ellipse(385, 620, 14, 19, COFFEE)
    # splatter flung up both cheeks
    for x, y, r in ((282, 540, 10), (496, 548, 9), (318, 586, 8),
                    (458, 592, 7), (256, 488, 8), (520, 492, 7),
                    (288, 448, 6), (486, 452, 6), (340, 640, 7),
                    (434, 646, 6)):
        c.ellipse(x, y, r, r, COFFEE)
    # redraw nose + mouth over the splash so the deadpan still reads
    c.polygon([(368, 478), (402, 478), (385, 498)], NOSE)
    c.capsule(362, 518, 408, 518, 5, (52, 30, 18))


def downscale(buf):
    """Box-downscale the supersampled buffer to SIZE x SIZE."""
    out = bytearray(SIZE * SIZE * 3)
    for y in range(SIZE):
        for x in range(SIZE):
            acc = [0, 0, 0]
            for dy in range(SS):
                row = ((y * SS + dy) * W + x * SS) * 3
                for dx in range(SS):
                    i = row + dx * 3
                    acc[0] += buf[i]
                    acc[1] += buf[i + 1]
                    acc[2] += buf[i + 2]
            j = (y * SIZE + x) * 3
            n = SS * SS
            out[j] = acc[0] // n
            out[j + 1] = acc[1] // n
            out[j + 2] = acc[2] // n
    return out


def write_png(path, pixels):
    raw = bytearray()
    stride = SIZE * 3
    for y in range(SIZE):
        raw.append(0)
        raw += pixels[y * stride:(y + 1) * stride]

    def chunk(kind, data):
        return (struct.pack(">I", len(data)) + kind + data
                + struct.pack(">I", zlib.crc32(kind + data) & 0xFFFFFFFF))

    png = (b"\x89PNG\r\n\x1a\n"
           + chunk(b"IHDR", struct.pack(">IIBBBBB", SIZE, SIZE, 8, 2, 0, 0, 0))
           + chunk(b"IDAT", zlib.compress(bytes(raw), 9))
           + chunk(b"IEND", b""))
    with open(path, "wb") as fh:
        fh.write(png)
    return len(png)


def main():
    canvas = Canvas()
    draw_background(canvas)
    draw_mug(canvas)
    draw_spill(canvas)
    draw_tail(canvas)
    draw_cat(canvas)
    pixels = downscale(canvas.buf)

    out_dir = os.environ.get("OUTPUT_DIR", "/output")
    try:
        os.makedirs(out_dir, exist_ok=True)
        path = os.path.join(out_dir, "entry.png")
        size = write_png(path, pixels)
    except OSError:
        fallback = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                "output")
        os.makedirs(fallback, exist_ok=True)
        path = os.path.join(fallback, "entry.png")
        size = write_png(path, pixels)
    print(f"wrote {path} ({size} bytes, {SIZE}x{SIZE})")


if __name__ == "__main__":
    main()
