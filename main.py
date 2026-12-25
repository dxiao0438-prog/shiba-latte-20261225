#!/usr/bin/env python3
"""Shiba Barista Latte Art Sprint.

Pure standard-library raster illustration: a focused Shiba Inu barista
in a teal apron pours a thin stream of milk into a ceramic cup whose
latte art is a tiny Shiba face. Drawn at 2x and box-downscaled to
1024x1024, written as a PNG to /output/entry.png
(or $MAKEFUN_OUTPUT_DIR/entry.png).
"""
import math
import os
import struct
import zlib

SS = 2
W = 1024 * SS
H = 1024 * SS


def C(hexstr):
    h = hexstr.lstrip("#")
    return (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16))


# palette
CREAM = C("f7ead2")
WALL = C("f3dfba")
WALL_D = C("e8cfa0")
TEAL = C("1f6f6b")
TEAL_D = C("17514e")
TEAL_L = C("3d948c")
WOOD = C("9a5a33")
WOOD_D = C("74401f")
WOOD_L = C("bd7c47")
INK = C("3a2418")
ORANGE = C("e08a3c")
ORANGE_D = C("c56f27")
ORANGE_L = C("f0a65a")
FUR_CREAM = C("fff3dd")
PINK = C("f2a49a")
STEEL = C("c9d2d6")
STEEL_D = C("8fa0a6")
STEEL_L = C("eef4f5")
COFFEE = C("8a4f24")
COFFEE_D = C("5f3312")
MILK = C("fffaf0")
WHITE = C("ffffff")
RED = C("c94f3d")
GOLD = C("e9b44c")
GREEN = C("5d8a4a")


class Canvas:
    def __init__(self, w, h):
        self.w = w
        self.h = h
        self.px = bytearray(w * h * 3)

    def set(self, x, y, col, a=255):
        if 0 <= x < self.w and 0 <= y < self.h:
            i = (y * self.w + x) * 3
            if a >= 255:
                self.px[i], self.px[i + 1], self.px[i + 2] = col
            else:
                t = a / 255.0
                self.px[i] = int(self.px[i] * (1 - t) + col[0] * t)
                self.px[i + 1] = int(self.px[i + 1] * (1 - t) + col[1] * t)
                self.px[i + 2] = int(self.px[i + 2] * (1 - t) + col[2] * t)

    def rect(self, x0, y0, x1, y1, col, a=255):
        x0, y0 = max(0, int(x0)), max(0, int(y0))
        x1, y1 = min(self.w, int(x1)), min(self.h, int(y1))
        if a >= 255:
            row = bytes(col) * max(0, x1 - x0)
            for y in range(y0, y1):
                i = (y * self.w + x0) * 3
                self.px[i:i + len(row)] = row
        else:
            for y in range(y0, y1):
                for x in range(x0, x1):
                    self.set(x, y, col, a)

    def vgrad(self, x0, y0, x1, y1, top, bot):
        span = max(1, int(y1 - y0))
        for j in range(span):
            t = j / span
            col = tuple(int(top[k] * (1 - t) + bot[k] * t) for k in range(3))
            self.rect(x0, y0 + j, x1, y0 + j + 1, col)

    def ellipse(self, cx, cy, rx, ry, col, a=255):
        y0, y1 = int(cy - ry), int(cy + ry) + 1
        for y in range(y0, y1):
            dy = (y - cy) / ry
            if abs(dy) >= 1:
                continue
            dx = rx * math.sqrt(1 - dy * dy)
            if a >= 255:
                self.rect(cx - dx, y, cx + dx, y + 1, col)
            else:
                for x in range(int(cx - dx), int(cx + dx) + 1):
                    self.set(x, y, col, a)

    def circle(self, cx, cy, r, col, a=255):
        self.ellipse(cx, cy, r, r, col, a)

    def polygon(self, pts, col, a=255):
        ys = [p[1] for p in pts]
        y0, y1 = int(min(ys)), int(max(ys)) + 1
        n = len(pts)
        for y in range(y0, y1):
            xs = []
            for i in range(n):
                x1, yy1 = pts[i]
                x2, yy2 = pts[(i + 1) % n]
                if yy1 == yy2:
                    continue
                if (yy1 <= y < yy2) or (yy2 <= y < yy1):
                    xs.append(x1 + (y - yy1) * (x2 - x1) / (yy2 - yy1))
            xs.sort()
            for i in range(0, len(xs) - 1, 2):
                if a >= 255:
                    self.rect(xs[i], y, xs[i + 1], y + 1, col)
                else:
                    for x in range(int(xs[i]), int(xs[i + 1]) + 1):
                        self.set(x, y, col, a)

    def rrect(self, x0, y0, x1, y1, r, col, a=255):
        self.rect(x0 + r, y0, x1 - r, y1, col, a)
        self.rect(x0, y0 + r, x1, y1 - r, col, a)
        for cx, cy in ((x0 + r, y0 + r), (x1 - r, y0 + r),
                       (x0 + r, y1 - r), (x1 - r, y1 - r)):
            self.circle(cx, cy, r, col, a)

    def line(self, x1, y1, x2, y2, width, col, a=255):
        # capsule: distance-to-segment over the bounding box
        r = width / 2.0
        bx0, bx1 = int(min(x1, x2) - r - 1), int(max(x1, x2) + r + 2)
        by0, by1 = int(min(y1, y2) - r - 1), int(max(y1, y2) + r + 2)
        dx, dy = x2 - x1, y2 - y1
        L2 = dx * dx + dy * dy or 1.0
        for y in range(by0, by1):
            for x in range(bx0, bx1):
                t = max(0.0, min(1.0, ((x - x1) * dx + (y - y1) * dy) / L2))
                ddx = x - (x1 + t * dx)
                ddy = y - (y1 + t * dy)
                if ddx * ddx + ddy * ddy <= r * r:
                    self.set(x, y, col, a)

    def polyline(self, pts, width, col, a=255):
        for i in range(len(pts) - 1):
            self.line(pts[i][0], pts[i][1], pts[i + 1][0], pts[i + 1][1],
                      width, col, a)

    def bezier(self, p0, p1, p2, p3, width, col, a=255, steps=48):
        pts = []
        for i in range(steps + 1):
            t = i / steps
            u = 1 - t
            x = u**3 * p0[0] + 3 * u * u * t * p1[0] + 3 * u * t * t * p2[0] + t**3 * p3[0]
            y = u**3 * p0[1] + 3 * u * u * t * p1[1] + 3 * u * t * t * p2[1] + t**3 * p3[1]
            pts.append((x, y))
        self.polyline(pts, width, col, a)
        return pts

    def arc(self, cx, cy, rx, ry, a0, a1, width, col, alpha=255, steps=64):
        pts = []
        for i in range(steps + 1):
            t = a0 + (a1 - a0) * i / steps
            pts.append((cx + rx * math.cos(t), cy + ry * math.sin(t)))
        self.polyline(pts, width, col, alpha)

    def ring(self, cx, cy, rx, ry, width, col, a=255):
        self.arc(cx, cy, rx, ry, 0, 2 * math.pi, width, col, a, steps=96)


def S(v):
    """scale a 1024-space coordinate to canvas space"""
    return v * SS


# tiny 5x7 bitmap font for cafe signage
FONT = {
    "A": "01110 10001 10001 11111 10001 10001 10001",
    "B": "11110 10001 10001 11110 10001 10001 11110",
    "C": "01110 10001 10000 10000 10000 10001 01110",
    "D": "11100 10010 10001 10001 10001 10010 11100",
    "E": "11111 10000 10000 11110 10000 10000 11111",
    "F": "11111 10000 10000 11110 10000 10000 10000",
    "G": "01110 10001 10000 10111 10001 10001 01111",
    "H": "10001 10001 10001 11111 10001 10001 10001",
    "I": "01110 00100 00100 00100 00100 00100 01110",
    "J": "00111 00010 00010 00010 00010 10010 01100",
    "K": "10001 10010 10100 11000 10100 10010 10001",
    "L": "10000 10000 10000 10000 10000 10000 11111",
    "M": "10001 11011 10101 10101 10001 10001 10001",
    "N": "10001 11001 10101 10011 10001 10001 10001",
    "O": "01110 10001 10001 10001 10001 10001 01110",
    "P": "11110 10001 10001 11110 10000 10000 10000",
    "R": "11110 10001 10001 11110 10100 10010 10001",
    "S": "01110 10001 10000 01110 00001 10001 01110",
    "T": "11111 00100 00100 00100 00100 00100 00100",
    "U": "10001 10001 10001 10001 10001 10001 01110",
    "V": "10001 10001 10001 10001 10001 01010 00100",
    "W": "10001 10001 10001 10101 10101 10101 01010",
    "Y": "10001 10001 01010 00100 00100 00100 00100",
    "0": "01110 10001 10011 10101 11001 10001 01110",
    "1": "00100 01100 00100 00100 00100 00100 01110",
    "2": "01110 10001 00001 00110 01000 10000 11111",
    "3": "11110 00001 00001 01110 00001 00001 11110",
    "4": "00010 00110 01010 10010 11111 00010 00010",
    "5": "11111 10000 11110 00001 00001 10001 01110",
    "6": "01110 10000 10000 11110 10001 10001 01110",
    "7": "11111 00001 00010 00100 01000 01000 01000",
    "8": "01110 10001 10001 01110 10001 10001 01110",
    "9": "01110 10001 10001 01111 00001 00001 01110",
    "-": "00000 00000 00000 01110 00000 00000 00000",
    "!": "00100 00100 00100 00100 00100 00000 00100",
    ".": "00000 00000 00000 00000 00000 01100 01100",
    "=": "00000 00000 11111 00000 11111 00000 00000",
    " ": "00000 00000 00000 00000 00000 00000 00000",
}


def text(cv, x, y, s, scale, col, align="left", a=255):
    w = len(s) * 6 * scale - scale
    if align == "center":
        x -= w / 2
    elif align == "right":
        x -= w
    for ch in s.upper():
        glyph = FONT.get(ch, FONT[" "]).split()
        for r, row in enumerate(glyph):
            for cidx, bit in enumerate(row):
                if bit == "1":
                    cv.rect(x + cidx * scale, y + r * scale,
                            x + (cidx + 1) * scale, y + (r + 1) * scale, col, a)
        x += 6 * scale
    return w


def text_w(s, scale):
    return len(s) * 6 * scale - scale


def draw_background(cv):
    # warm wall with a soft vertical falloff
    cv.vgrad(0, 0, W, S(760), C("f8e7c4"), C("eccf9e"))
    # teal tile band behind the counter
    cv.rect(0, S(560), W, S(768), TEAL)
    for tx in range(0, 1024, 64):
        cv.rect(S(tx), S(560), S(tx + 3), S(768), TEAL_D)
    for ty in (624, 688):
        cv.rect(0, S(ty), W, S(ty + 3), TEAL_D)
    cv.rect(0, S(560), W, S(568), TEAL_L)
    # sun glow, upper right
    for r, a in ((330, 26), (250, 30), (175, 36)):
        cv.circle(S(880), S(120), S(r), C("fff3cf"), a)

    # arched window, left
    cv.rrect(S(56), S(84), S(272), S(430), S(96), WOOD_D)
    cv.rrect(S(72), S(100), S(256), S(414), S(84), C("bfe0dd"))
    cv.vgrad(S(72), S(100), S(256), S(414), C("d8efec"), C("9fc9c4"))
    cv.circle(S(128), S(168), S(30), C("fff6d8"))
    for cx, cy, r in ((196, 150, 26), (224, 162, 20), (108, 238, 22), (136, 250, 17)):
        cv.circle(S(cx), S(cy), S(r), WHITE, 200)
    cv.polygon([(S(72), S(414)), (S(140), S(318)), (S(196), S(414))], C("7fae8e"))
    cv.polygon([(S(150), S(414)), (S(222), S(330)), (S(256), S(414))], C("679a76"))
    cv.rect(S(160), S(100), S(168), S(414), WOOD_D)
    cv.rect(S(72), S(252), S(256), S(260), WOOD_D)
    # plant on the sill
    cv.polygon([(S(96), S(414)), (S(146), S(414)), (S(138), S(452)), (S(104), S(452))], RED)
    for ang in (-0.9, -0.45, 0.0, 0.45, 0.9):
        ex = 121 + 34 * math.sin(ang)
        ey = 414 - 40 * math.cos(ang)
        cv.line(S(121), S(416), S(ex), S(ey), S(7), GREEN)
        cv.ellipse(S(ex), S(ey), S(13), S(8), GREEN)

    # menu board, upper right
    cv.rrect(S(700), S(76), S(968), S(300), S(14), WOOD_D)
    cv.rrect(S(714), S(90), S(954), S(286), S(10), C("2e3b36"))
    text(cv, S(834), S(106), "SHIBA CAFE", S(4), GOLD, "center")
    cv.rect(S(756), S(142), S(912), S(145), GOLD)
    rows = [("LATTE", "5"), ("CAPPU", "5"), ("MOCHA", "6"), ("PUP CUP", "0")]
    for i, (name, price) in enumerate(rows):
        y = 158 + i * 32
        text(cv, S(738), S(y), name, S(3), CREAM)
        text(cv, S(930), S(y), price, S(3), CREAM, "right")
        for dx in range(0, 60, 12):
            cv.circle(S(852 + dx), S(y + 16), S(2), C("8fa89e"))
    # chalk underline flourish under the last row
    cv.line(S(738), S(282), S(800), S(282), S(4), C("8fa89e"))

    # hanging lamps
    for lx in (420, 590):
        cv.line(S(lx), 0, S(lx), S(74), S(5), INK)
        cv.polygon([(S(lx - 46), S(118)), (S(lx + 46), S(118)),
                    (S(lx + 18), S(72)), (S(lx - 18), S(72))], TEAL_D)
        cv.circle(S(lx), S(122), S(15), C("ffe9a8"))
        cv.circle(S(lx), S(140), S(52), C("ffe9a8"), 34)

    # bunting across the top
    pts = [(S(x), S(26 + 34 * math.sin(x / 1024 * math.pi))) for x in range(0, 1025, 32)]
    cv.polyline(pts, S(4), WOOD_D)
    flag_cols = [RED, GOLD, TEAL_L, C("e58bb0")]
    for i, fx in enumerate(range(70, 980, 92)):
        fy = 26 + 34 * math.sin(fx / 1024 * math.pi)
        cv.polygon([(S(fx), S(fy)), (S(fx + 44), S(fy + 4)), (S(fx + 22), S(fy + 46))],
                   flag_cols[i % 4])


def draw_counter(cv):
    # wooden counter top and front
    cv.polygon([(0, S(742)), (W, S(742)), (W, S(806)), (0, S(806))], WOOD_L)
    cv.rect(0, S(742), W, S(754), C("d69a5f"))
    for gy in (772, 792):
        cv.rect(0, S(gy), W, S(gy + 3), WOOD, 160)
    cv.vgrad(0, S(806), W, H, WOOD, WOOD_D)
    for tx in range(0, 1024, 128):
        cv.rect(S(tx), S(806), S(tx + 4), H, WOOD_D, 170)
    cv.rect(0, S(806), W, S(814), WOOD_D)
    # soft shadows where things sit
    cv.ellipse(S(430), S(758), S(300), S(26), INK, 46)


def draw_shiba_body(cv):
    # curled tail peeking out on the left, cream tip up
    cv.arc(S(214), S(622), S(58), S(66), 2.2, 6.9, S(46), ORANGE)
    cv.arc(S(214), S(622), S(58), S(66), 4.4, 6.2, S(46), FUR_CREAM)
    cv.arc(S(214), S(622), S(28), S(34), 2.4, 6.8, S(28), ORANGE_L)
    cv.arc(S(214), S(622), S(28), S(34), 4.8, 6.0, S(28), FUR_CREAM)

    # torso: white shirt
    cv.polygon([(S(268), S(768)), (S(292), S(556)), (S(352), S(506)),
                (S(486), S(506)), (S(548), S(556)), (S(572), S(768))], WHITE)
    cv.polygon([(S(268), S(768)), (S(292), S(556)), (S(330), S(768))], C("e8e2d4"))
    # neckerchief
    cv.polygon([(S(362), S(492)), (S(478), S(492)), (S(420), S(566))], RED)
    cv.circle(S(420), S(500), S(17), C("a83c2c"))
    # apron
    cv.polygon([(S(322), S(768)), (S(344), S(574)), (S(496), S(574)),
                (S(518), S(768))], TEAL)
    cv.polygon([(S(322), S(768)), (S(344), S(574)), (S(372), S(768))], TEAL_D)
    cv.line(S(356), S(578), S(378), S(510), S(15), TEAL_D)
    cv.line(S(484), S(578), S(462), S(510), S(15), TEAL_D)
    cv.rect(S(344), S(574), S(496), S(588), TEAL_L)
    # apron pocket with a spoon and a pencil
    cv.rrect(S(382), S(668), S(462), S(742), S(10), TEAL_D)
    cv.rrect(S(390), S(676), S(454), S(734), S(8), TEAL)
    cv.line(S(408), S(676), S(400), S(640), S(8), STEEL_D)
    cv.ellipse(S(399), S(634), S(10), S(14), STEEL)
    cv.line(S(436), S(676), S(446), S(638), S(9), GOLD)
    cv.polygon([(S(441), S(632)), (S(452), S(634)), (S(446), S(646))], INK)
    # name tag
    cv.rrect(S(448), S(606), S(512), S(634), S(7), WHITE)
    text(cv, S(480), S(613), "MISO", S(2), TEAL_D, "center")
    # paw-print badge on the apron chest
    cv.ellipse(S(374), S(632), S(15), S(12), GOLD)
    for dx, dy in ((-18, -13), (-7, -19), (6, -19), (17, -12)):
        cv.ellipse(S(374 + dx), S(632 + dy), S(6), S(8), GOLD)


def draw_shiba_head(cv):
    cx, cy = 415, 362
    # ears: tall triangles with cream inner ear
    for sgn in (-1, 1):
        base_x = cx + sgn * 128
        tip_x = cx + sgn * 158
        cv.polygon([(S(base_x - sgn * 62), S(cy - 96)), (S(tip_x), S(cy - 252)),
                    (S(base_x + sgn * 74), S(cy - 78))], ORANGE_D)
        cv.polygon([(S(base_x - sgn * 34), S(cy - 104)), (S(tip_x - sgn * 6), S(cy - 214)),
                    (S(base_x + sgn * 44), S(cy - 92))], ORANGE)
        cv.polygon([(S(base_x - sgn * 16), S(cy - 112)), (S(tip_x - sgn * 8), S(cy - 188)),
                    (S(base_x + sgn * 26), S(cy - 104))], PINK)
    # head
    cv.ellipse(S(cx), S(cy), S(188), S(168), ORANGE)
    cv.ellipse(S(cx - 58), S(cy - 92), S(110), S(62), ORANGE_L, 120)
    # cream cheeks / lower face (the Shiba mask)
    cv.ellipse(S(cx), S(cy + 74), S(150), S(102), FUR_CREAM)
    cv.ellipse(S(cx - 118), S(cy + 26), S(58), S(72), FUR_CREAM)
    cv.ellipse(S(cx + 118), S(cy + 26), S(58), S(72), FUR_CREAM)
    # cream brow spots
    cv.ellipse(S(cx - 76), S(cy - 74), S(30), S(15), FUR_CREAM)
    cv.ellipse(S(cx + 76), S(cy - 74), S(30), S(15), FUR_CREAM)

    # barista headscarf band across the top of the head
    cv.arc(S(cx), S(cy - 18), S(186), S(158), math.pi * 1.08, math.pi * 1.92, S(46), TEAL)
    cv.arc(S(cx), S(cy - 18), S(186), S(158), math.pi * 1.08, math.pi * 1.92, S(10), TEAL_L)
    for i in range(7):
        a = math.pi * (1.16 + i * 0.115)
        cv.circle(S(cx + 186 * math.cos(a)), S(cy - 18 + 158 * math.sin(a)), S(7), GOLD)
    # scarf knot on the right
    cv.circle(S(cx + 178), S(cy - 104), S(24), TEAL_D)
    cv.polygon([(S(cx + 186), S(cy - 96)), (S(cx + 238), S(cy - 128)),
                (S(cx + 228), S(cy - 66))], TEAL)
    cv.polygon([(S(cx + 182), S(cy - 84)), (S(cx + 230), S(cy - 52)),
                (S(cx + 196), S(cy - 34))], TEAL_L)

    # focused eyes, pupils slid down-right toward the cup
    for sgn in (-1, 1):
        ex = cx + sgn * 76
        ey = cy - 18
        cv.ellipse(S(ex), S(ey), S(27), S(31), WHITE)
        cv.ellipse(S(ex + 13), S(ey + 13), S(16), S(19), INK)
        cv.circle(S(ex + 18), S(ey + 6), S(6), WHITE)
        cv.circle(S(ex + 8), S(ey + 19), S(3), WHITE)
        # lowered orange eyelid: gaze dropped to the cup
        cv.ellipse(S(ex), S(ey - 26), S(29), S(15), ORANGE)
        # upper lid line, lowered in concentration
        cv.arc(S(ex), S(ey - 2), S(28), S(30), math.pi * 1.02, math.pi * 1.98, S(10), INK)
        # brow slanted down toward the nose: total focus
        cv.line(S(ex - sgn * 30), S(ey - 40), S(ex + sgn * 28), S(ey - 56), S(11), INK)
    # nose and muzzle
    cv.ellipse(S(cx + 26), S(cy + 62), S(34), S(25), INK)
    cv.ellipse(S(cx + 15), S(cy + 53), S(12), S(8), C("6b4a3a"))
    cv.line(S(cx + 26), S(cy + 86), S(cx + 24), S(cy + 104), S(7), INK)
    # small determined mouth, tongue tip out in concentration
    cv.arc(S(cx + 4), S(cy + 104), S(22), S(15), 0.15 * math.pi, 0.95 * math.pi, S(7), INK)
    cv.ellipse(S(cx - 34), S(cy + 122), S(17), S(23), PINK)
    cv.line(S(cx - 34), S(cy + 106), S(cx - 34), S(cy + 134), S(5), C("d97f74"))
    # blush + whisker dots
    cv.ellipse(S(cx - 128), S(cy + 62), S(30), S(17), PINK, 150)
    cv.ellipse(S(cx + 140), S(cy + 62), S(30), S(17), PINK, 150)
    for dx, dy in ((-58, 74), (-44, 88), (96, 78), (108, 92)):
        cv.circle(S(cx + dx), S(cy + dy), S(3), C("c9a37e"))
    # one bead of sweat: this pour matters
    cv.polygon([(S(cx - 196), S(cy - 66)), (S(cx - 178), S(cy - 24)),
                (S(cx - 214), S(cy - 24))], C("9fd4e8"))
    cv.circle(S(cx - 196), S(cy - 26), S(19), C("9fd4e8"))
    cv.circle(S(cx - 203), S(cy - 34), S(6), WHITE)


def draw_arms_and_pitcher(cv):
    # left arm resting on the counter, steadying the moment
    cv.line(S(306), S(596), S(262), S(706), S(64), WHITE)
    cv.line(S(306), S(596), S(262), S(706), S(64), C("e8e2d4"), 90)
    cv.line(S(272), S(672), S(262), S(706), S(58), ORANGE)
    cv.ellipse(S(258), S(736), S(52), S(30), ORANGE)
    cv.ellipse(S(258), S(744), S(44), S(22), FUR_CREAM)
    for dx in (-30, -10, 10, 30):
        cv.line(S(258 + dx), S(752), S(258 + dx), S(764), S(6), ORANGE_D)

    # right arm reaching out; the paw grips the pitcher handle
    cv.line(S(532), S(584), S(640), S(536), S(66), WHITE)
    cv.line(S(616), S(548), S(752), S(540), S(52), ORANGE)

    # steel milk pitcher, tilted toward the cup; spout at lower left
    cv.polygon([(S(634), S(588)), (S(658), S(500)), (S(746), S(482)),
                (S(774), S(576)), (S(744), S(642)), (S(674), S(642))], STEEL)
    cv.polygon([(S(658), S(500)), (S(696), S(492)), (S(690), S(642)),
                (S(674), S(642))], STEEL_L)
    cv.polygon([(S(634), S(588)), (S(658), S(500)), (S(680), S(496)),
                (S(658), S(600))], STEEL_D)
    cv.polygon([(S(744), S(642)), (S(774), S(576)), (S(756), S(642))], STEEL_D)
    # milk surface at the tilted rim
    cv.ellipse(S(702), S(492), S(46), S(13), MILK)
    cv.ring(S(702), S(492), S(46), S(13), S(6), STEEL_D)
    # spout lip, pointing down at the cup
    cv.polygon([(S(634), S(588)), (S(612), S(606)), (S(650), S(616))], STEEL_D)
    # handle on the right, paw wrapped over it
    cv.arc(S(772), S(560), S(32), S(52), -1.3, 1.3, S(16), STEEL_D)
    cv.ellipse(S(780), S(544), S(42), S(40), ORANGE)
    cv.ellipse(S(780), S(554), S(34), S(30), FUR_CREAM)
    for dy in (-18, -2, 14):
        cv.line(S(756), S(544 + dy), S(770), S(544 + dy), S(6), ORANGE_D)
    # measurement ticks on the pitcher
    for i, ty in enumerate((548, 572, 596)):
        cv.line(S(714), S(ty), S(714 + 16 + i * 4), S(ty), S(5), STEEL_D)


def draw_cup_and_pour(cv):
    cx, rim_y = 742, 652
    # saucer
    cv.ellipse(S(cx), S(796), S(168), S(30), C("e9ded0"))
    cv.ellipse(S(cx), S(790), S(150), S(25), WHITE)
    cv.ellipse(S(cx), S(790), S(104), S(16), C("e9ded0"))
    # cup handle (behind body edge, right side)
    cv.arc(S(cx + 128), S(716), S(44), S(52), -1.3, 1.3, S(24), C("e9ded0"))
    cv.arc(S(cx + 128), S(716), S(44), S(52), -1.3, 1.3, S(13), WHITE)
    # cup body: teal ceramic with a cream band
    cv.polygon([(S(cx - 132), S(rim_y)), (S(cx + 132), S(rim_y)),
                (S(cx + 96), S(786)), (S(cx - 96), S(786))], TEAL)
    cv.polygon([(S(cx - 132), S(rim_y)), (S(cx - 88), S(rim_y)),
                (S(cx - 68), S(786)), (S(cx - 96), S(786))], TEAL_L)
    cv.polygon([(S(cx - 118), S(716)), (S(cx + 118), S(716)),
                (S(cx + 110), S(748)), (S(cx - 110), S(748))], FUR_CREAM)
    # paw print stamped on the band
    cv.ellipse(S(cx), S(738), S(17), S(13), TEAL_D)
    for dx, dy in ((-21, -14), (-8, -20), (7, -20), (20, -13)):
        cv.ellipse(S(cx + dx), S(738 + dy), S(7), S(9), TEAL_D)
    cv.ellipse(S(cx), S(786), S(96), S(15), TEAL_D)

    # coffee surface
    cv.ellipse(S(cx), S(rim_y), S(132), S(40), WHITE)
    cv.ellipse(S(cx), S(rim_y), S(118), S(34), COFFEE)
    cv.ellipse(S(cx), S(rim_y - 3), S(104), S(28), COFFEE_D, 110)
    # crema ring
    cv.ring(S(cx), S(rim_y), S(110), S(31), S(7), C("c98a4b"))

    # latte art: a cream heart with rosetta leaves and a tiny Shiba face
    hx, hy = cx, rim_y + 2
    cv.circle(S(hx - 20), S(hy - 8), S(19), MILK)
    cv.circle(S(hx + 20), S(hy - 8), S(19), MILK)
    cv.polygon([(S(hx - 38), S(hy - 4)), (S(hx + 38), S(hy - 4)),
                (S(hx), S(hy + 26))], MILK)
    # rosetta leaves: small cream petals fanning under the heart
    for sgn in (-1, 1):
        for i in range(3):
            lx = hx + sgn * (52 + i * 22)
            ly = hy + 14 - i * 8
            cv.ellipse(S(lx), S(ly), S(13 - i * 2), S(6), MILK)
    cv.line(S(hx), S(hy + 24), S(hx), S(hy + 30), S(6), MILK)
    # tiny Shiba face inside the heart, drawn in coffee
    cv.polygon([(S(hx - 20), S(hy - 14)), (S(hx - 15), S(hy - 27)),
                (S(hx - 6), S(hy - 15))], COFFEE)
    cv.polygon([(S(hx + 20), S(hy - 14)), (S(hx + 15), S(hy - 27)),
                (S(hx + 6), S(hy - 15))], COFFEE)
    cv.circle(S(hx - 10), S(hy - 6), S(3), COFFEE_D)
    cv.circle(S(hx + 10), S(hy - 6), S(3), COFFEE_D)
    cv.ellipse(S(hx), S(hy + 2), S(5), S(4), COFFEE_D)
    cv.arc(S(hx), S(hy + 4), S(8), S(6), 0.2 * math.pi, 0.8 * math.pi, S(3), COFFEE_D)

    # the pour: a thin, steady stream from spout to cup
    cv.polygon([(S(616), S(602)), (S(632), S(610)),
                (S(724), S(648)), (S(708), S(652))], MILK)
    cv.line(S(624), S(606), S(716), S(648), S(7), WHITE)
    # ripples where the stream lands
    cv.ring(S(720), S(650), S(20), S(6), S(4), MILK, 220)
    cv.ring(S(720), S(650), S(34), S(10), S(3), MILK, 130)
    for dx, dy in ((-14, -8), (16, -6), (4, -13)):
        cv.circle(S(720 + dx), S(650 + dy), S(4), MILK)

    # steam curls rising clear of the pitcher, one shaped like a heart
    cv.bezier((S(cx + 96), S(612)), (S(cx + 126), S(572)),
              (S(cx + 74), S(552)), (S(cx + 98), S(512)), S(9), WHITE, 150)
    hx2, hy2 = cx + 118, 486
    cv.arc(S(hx2 - 13), S(hy2), S(14), S(14), math.pi, 2 * math.pi, S(8), WHITE, 190)
    cv.arc(S(hx2 + 13), S(hy2), S(14), S(14), math.pi, 2 * math.pi, S(8), WHITE, 190)
    cv.line(S(hx2 - 27), S(hy2), S(hx2), S(hy2 + 30), S(8), WHITE, 190)
    cv.line(S(hx2 + 27), S(hy2), S(hx2), S(hy2 + 30), S(8), WHITE, 190)


def draw_counter_extras(cv):
    # tip jar, left: tips are treats
    cv.rrect(S(78), S(618), S(176), S(748), S(16), C("d9e6e2"))
    cv.rrect(S(78), S(618), S(176), S(748), S(16), WHITE, 60)
    for cx_, cy_, r in ((108, 716, 20), (140, 722, 18), (124, 694, 17), (104, 676, 14)):
        cv.circle(S(cx_), S(cy_), S(r), GOLD)
        cv.ring(S(cx_), S(cy_), S(r - 5), S(r - 5), S(3), C("c78f2e"))
    cv.rect(S(72), S(604), S(182), S(622), WOOD_D)
    cv.rrect(S(92), S(640), S(162), S(668), S(6), WHITE)
    text(cv, S(127), S(647), "TIPS", S(2), TEAL_D, "center")
    # bone-shaped biscuit leaning on the jar
    cv.line(S(190), S(742), S(232), S(700), S(20), C("e3b877"))
    for ex, ey in ((186, 736), (198, 752), (226, 694), (240, 708)):
        cv.circle(S(ex), S(ey), S(13), C("e3b877"))

    # hanging sign on the counter front
    cv.line(S(368), S(814), S(392), S(852), S(5), INK)
    cv.line(S(492), S(814), S(468), S(852), S(5), INK)
    cv.rrect(S(322), S(852), S(538), S(936), S(12), C("2e3b36"))
    cv.rrect(S(322), S(852), S(538), S(936), S(12), WHITE, 24)
    text(cv, S(430), S(868), "ART IN", S(4), GOLD, "center")
    text(cv, S(430), S(900), "PROGRESS", S(4), CREAM, "center")
    # paw prints trailing along the counter front
    for i, px in enumerate((640, 726, 812)):
        py = 896 + (i % 2) * 34
        cv.ellipse(S(px), S(py), S(17), S(13), WOOD_D, 190)
        for dx, dy in ((-21, -14), (-8, -20), (7, -20), (20, -13)):
            cv.ellipse(S(px + dx), S(py + dy), S(7), S(9), WOOD_D, 190)


def render():
    cv = Canvas(W, H)
    draw_background(cv)
    draw_shiba_body(cv)
    draw_shiba_head(cv)
    draw_counter(cv)
    draw_counter_extras(cv)
    draw_arms_and_pitcher(cv)
    draw_cup_and_pour(cv)
    # gentle vignette
    for i in range(26):
        a = int(3.2 * (26 - i))
        cv.rect(0, S(i * 2), W, S(i * 2 + 2), INK, a)
        cv.rect(0, H - S(i * 2 + 2), W, H - S(i * 2), INK, a)
        cv.rect(S(i * 2), 0, S(i * 2 + 2), H, INK, a)
        cv.rect(W - S(i * 2 + 2), 0, W - S(i * 2), H, INK, a)
    return cv


def downscale(cv):
    """Box-downscale the 2x canvas to 1024x1024 RGB bytes."""
    out = bytearray(1024 * 1024 * 3)
    src = cv.px
    sw = cv.w
    for y in range(1024):
        r0 = (2 * y) * sw * 3
        r1 = (2 * y + 1) * sw * 3
        o = y * 1024 * 3
        for x in range(1024):
            i0 = r0 + 6 * x
            i1 = r1 + 6 * x
            j = o + 3 * x
            out[j] = (src[i0] + src[i0 + 3] + src[i1] + src[i1 + 3]) >> 2
            out[j + 1] = (src[i0 + 1] + src[i0 + 4] + src[i1 + 1] + src[i1 + 4]) >> 2
            out[j + 2] = (src[i0 + 2] + src[i0 + 5] + src[i1 + 2] + src[i1 + 5]) >> 2
    return bytes(out)


def write_png(path, rgb, w=1024, h=1024):
    raw = bytearray()
    stride = w * 3
    for y in range(h):
        raw.append(0)
        raw += rgb[y * stride:(y + 1) * stride]

    def chunk(tag, data):
        c = struct.pack(">I", len(data)) + tag + data
        return c + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    png = b"\x89PNG\r\n\x1a\n"
    png += chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0))
    png += chunk(b"IDAT", zlib.compress(bytes(raw), 9))
    png += chunk(b"IEND", b"")
    with open(path, "wb") as f:
        f.write(png)
    return len(png)


def main():
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    os.makedirs(out_dir, exist_ok=True)
    path = os.path.join(out_dir, "entry.png")
    size = write_png(path, downscale(render()))
    print("wrote %s (%d bytes, 1024x1024)" % (path, size))


if __name__ == "__main__":
    main()
