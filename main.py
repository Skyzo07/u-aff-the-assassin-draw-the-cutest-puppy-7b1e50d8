#!/usr/bin/env python3
"""Draw the Cutest Puppy — make.fun entry.

A program that draws ONE cute puppy image with code (shapes, pixels and
procedural drawing only — no photos, no artwork copies, no network) and
writes it to /output/entry.png (or $MAKEFUN_OUTPUT_DIR/entry.png).

Python 3 standard library only. Fully deterministic: repeated runs are
byte-identical. Canvas 1024x1024, hand-rolled PNG encoder.

Variant selection (for development only): PUPPY_VARIANT env var, default A.
The graded run uses the default, which is the winning variant.
"""

import math
import os
import random
import struct
import zlib

W = 1024
H = 1024


# ---------------------------------------------------------------- canvas
class Canvas:
    def __init__(self):
        self.rows = [bytearray(W * 3) for _ in range(H)]

    def blend_px(self, x, y, r, g, b, a):
        if 0 <= x < W and 0 <= y < H and a > 0.0:
            row = self.rows[y]
            i = x * 3
            if a >= 0.999:
                row[i] = r
                row[i + 1] = g
                row[i + 2] = b
            else:
                ia = 1.0 - a
                row[i] = int(r * a + row[i] * ia + 0.5)
                row[i + 1] = int(g * a + row[i + 1] * ia + 0.5)
                row[i + 2] = int(b * a + row[i + 2] * ia + 0.5)

    def hspan(self, y, x0, x1, r, g, b, a=1.0):
        """Fill pixels x0..x1 inclusive on row y."""
        if y < 0 or y >= H:
            return
        x0 = max(0, x0)
        x1 = min(W - 1, x1)
        if x1 < x0:
            return
        row = self.rows[y]
        if a >= 0.999:
            pat = bytes((r, g, b)) * (x1 - x0 + 1)
            row[x0 * 3:(x1 + 1) * 3] = pat
        else:
            ia = 1.0 - a
            for x in range(x0, x1 + 1):
                i = x * 3
                row[i] = int(r * a + row[i] * ia + 0.5)
                row[i + 1] = int(g * a + row[i + 1] * ia + 0.5)
                row[i + 2] = int(b * a + row[i + 2] * ia + 0.5)

    def vgrad(self, top, bottom):
        for y in range(H):
            t = y / (H - 1)
            r = int(top[0] + (bottom[0] - top[0]) * t + 0.5)
            g = int(top[1] + (bottom[1] - top[1]) * t + 0.5)
            b = int(top[2] + (bottom[2] - top[2]) * t + 0.5)
            self.rows[y][:] = bytes((r, g, b)) * W

    def ellipse(self, cx, cy, rx, ry, color, alpha=1.0):
        r, g, b = color
        y0 = max(0, int(cy - ry) - 2)
        y1 = min(H - 1, int(cy + ry) + 2)
        for y in range(y0, y1 + 1):
            dy = (y + 0.5 - cy) / ry
            if abs(dy) >= 1.0:
                continue
            dx = rx * math.sqrt(1.0 - dy * dy)
            xa, xb = cx - dx, cx + dx
            ix0 = int(math.ceil(xa))
            ix1 = int(math.floor(xb))
            if ix1 >= ix0:
                self.hspan(y, ix0, ix1, r, g, b, alpha)
            # anti-aliased edge pixels just outside the solid span
            for x in (ix0 - 1, ix1 + 1):
                if 0 <= x < W:
                    cov = self._ellipse_cov(x, y, cx, cy, rx, ry)
                    if cov > 0.0:
                        self.blend_px(x, y, r, g, b, alpha * cov)

    def _ellipse_cov(self, x, y, cx, cy, rx, ry, n=4):
        inside = 0
        for sy in range(n):
            py = y + (sy + 0.5) / n
            for sx in range(n):
                px = x + (sx + 0.5) / n
                v = ((px - cx) / rx) ** 2 + ((py - cy) / ry) ** 2
                if v <= 1.0:
                    inside += 1
        return inside / (n * n)

    def circle(self, cx, cy, rad, color, alpha=1.0):
        self.ellipse(cx, cy, rad, rad, color, alpha)

    def radial(self, cx, cy, rad, color, a_center, a_edge=0.0, power=1.6):
        """Soft disc: alpha falls from a_center at the centre to a_edge."""
        r, g, b = color
        x0 = max(0, int(cx - rad))
        x1 = min(W - 1, int(cx + rad))
        y0 = max(0, int(cy - rad))
        y1 = min(H - 1, int(cy + rad))
        for y in range(y0, y1 + 1):
            dy = (y + 0.5 - cy) / rad
            for x in range(x0, x1 + 1):
                dx = (x + 0.5 - cx) / rad
                t = dx * dx + dy * dy
                if t >= 1.0:
                    continue
                t = math.sqrt(t)
                a = a_center + (a_edge - a_center) * (t ** power)
                if a > 0.003:
                    self.blend_px(x, y, r, g, b, a)

    def polygon(self, pts, color, alpha=1.0):
        r, g, b = color
        n = len(pts)
        ys = [p[1] for p in pts]
        y0 = max(0, int(min(ys)))
        y1 = min(H - 1, int(max(ys)))
        edges = []
        for i in range(n):
            x1, y1_ = pts[i]
            x2, y2_ = pts[(i + 1) % n]
            if y1_ != y2_:
                edges.append((x1, y1_, x2, y2_))
        for y in range(y0, y1 + 1):
            yc = y + 0.5
            xs = []
            for (x1, y1_, x2, y2_) in edges:
                if (y1_ <= yc < y2_) or (y2_ <= yc < y1_):
                    t = (yc - y1_) / (y2_ - y1_)
                    xs.append(x1 + t * (x2 - x1))
            xs.sort()
            for k in range(0, len(xs) - 1, 2):
                ix0 = int(math.ceil(xs[k]))
                ix1 = int(math.floor(xs[k + 1]))
                if ix1 >= ix0:
                    self.hspan(y, ix0, ix1, r, g, b, alpha)
                for x in (ix0 - 1, ix1 + 1):
                    if 0 <= x < W:
                        cov = self._poly_cov(x, y, pts)
                        if cov > 0.0:
                            self.blend_px(x, y, r, g, b, alpha * cov)

    def _poly_cov(self, x, y, pts, n=4):
        inside = 0
        for sy in range(n):
            py = y + (sy + 0.5) / n
            for sx in range(n):
                if _point_in_poly(x + (sx + 0.5) / n, py, pts):
                    inside += 1
        return inside / (n * n)

    def polyline(self, pts, width, color, alpha=1.0):
        """Thick line through pts: stamp circles along the path."""
        step = max(1.0, width / 3.0)
        prev = None
        for p in pts:
            if prev is not None:
                dist = math.hypot(p[0] - prev[0], p[1] - prev[1])
                steps = max(1, int(dist / step))
                for i in range(steps + 1):
                    t = i / steps
                    x = prev[0] + (p[0] - prev[0]) * t
                    y = prev[1] + (p[1] - prev[1]) * t
                    self.circle(x, y, width / 2.0, color, alpha)
            prev = p
        if prev is not None:
            self.circle(prev[0], prev[1], width / 2.0, color, alpha)


def _point_in_poly(px, py, pts):
    inside = False
    n = len(pts)
    j = n - 1
    for i in range(n):
        xi, yi = pts[i]
        xj, yj = pts[j]
        if (yi > py) != (yj > py):
            xint = (xj - xi) * (py - yi) / (yj - yi) + xi
            if px < xint:
                inside = not inside
        j = i
    return inside


def bezier(p0, p1, p2, p3, n=24):
    out = []
    for i in range(n + 1):
        t = i / n
        u = 1.0 - t
        x = u**3 * p0[0] + 3 * u * u * t * p1[0] + 3 * u * t * t * p2[0] + t**3 * p3[0]
        y = u**3 * p0[1] + 3 * u * u * t * p1[1] + 3 * u * t * t * p2[1] + t**3 * p3[1]
        out.append((x, y))
    return out


def arc_pts(cx, cy, rx, ry, a0, a1, n=32):
    return [
        (cx + rx * math.cos(a0 + (a1 - a0) * i / n),
         cy + ry * math.sin(a0 + (a1 - a0) * i / n))
        for i in range(n + 1)
    ]


# ---------------------------------------------------------------- PNG out
def _png_chunk(ctype, data):
    chunk = ctype + data
    return struct.pack(">I", len(data)) + chunk + struct.pack(
        ">I", zlib.crc32(chunk) & 0xFFFFFFFF)


def _paeth(a, b, c):
    p = a + b - c
    pa, pb, pc = abs(p - a), abs(p - b), abs(p - c)
    if pa <= pb and pa <= pc:
        return a
    if pb <= pc:
        return b
    return c


def write_png(canvas, path):
    raw = bytearray()
    prev = bytearray(W * 3)
    for y in range(H):
        row = canvas.rows[y]
        cands = []
        # filter 0: None
        cands.append((bytes([0]) + bytes(row), 0))
        # filter 1: Sub
        sub = bytearray(W * 3)
        for i in range(W * 3):
            left = row[i - 3] if i >= 3 else 0
            sub[i] = (row[i] - left) & 0xFF
        cands.append((bytes([1]) + bytes(sub), 1))
        # filter 2: Up
        up = bytearray(W * 3)
        for i in range(W * 3):
            up[i] = (row[i] - prev[i]) & 0xFF
        cands.append((bytes([2]) + bytes(up), 2))
        # filter 4: Paeth
        pa = bytearray(W * 3)
        for i in range(W * 3):
            a = row[i - 3] if i >= 3 else 0
            b = prev[i]
            c = prev[i - 3] if i >= 3 else 0
            pa[i] = (row[i] - _paeth(a, b, c)) & 0xFF
        cands.append((bytes([4]) + bytes(pa), 4))
        best = min(cands, key=lambda cd: sum(
            v if v < 128 else 256 - v for v in cd[0][1:]))
        raw += best[0]
        prev = row
    ihdr = struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0)
    png = b"\x89PNG\r\n\x1a\n"
    png += _png_chunk(b"IHDR", ihdr)
    png += _png_chunk(b"IDAT", zlib.compress(bytes(raw), 9))
    png += _png_chunk(b"IEND", b"")
    with open(path, "wb") as f:
        f.write(png)
    return len(png)


# ------------------------------------------------------- soft shadow mask
def soft_shadow(canvas, cx, cy, rx, ry, strength=0.30, radius=14):
    mask = [bytearray(W) for _ in range(H)]
    y0 = max(0, int(cy - ry) - 2)
    y1 = min(H - 1, int(cy + ry) + 2)
    for y in range(y0, y1 + 1):
        dy = (y + 0.5 - cy) / ry
        if abs(dy) >= 1.0:
            continue
        dx = rx * math.sqrt(1.0 - dy * dy)
        for x in range(max(0, int(cx - dx)), min(W - 1, int(cx + dx)) + 1):
            mask[y][x] = 255
    # separable box blur, two passes
    for _ in range(2):
        tmp = [bytearray(W) for _ in range(H)]
        for y in range(H):
            row = mask[y]
            s = 0
            for x in range(-radius, W):
                if 0 <= x < W:
                    s += row[x]
                if x - radius - 1 >= 0:
                    s -= row[x - radius - 1]
                if 0 <= x < W:
                    tmp[y][x] = s // (2 * radius + 1)
        mask = tmp
        tmp = [bytearray(W) for _ in range(H)]
        for x in range(W):
            s = 0
            for y in range(-radius, H):
                if 0 <= y < H:
                    s += mask[y][x]
                if y - radius - 1 >= 0:
                    s -= mask[y - radius - 1][x]
                if 0 <= y < H:
                    tmp[y][x] = s // (2 * radius + 1)
        mask = tmp
    for y in range(y0 - radius * 2, y1 + radius * 2 + 1):
        if 0 <= y < H:
            for x in range(max(0, int(cx - rx) - radius * 2),
                           min(W - 1, int(cx + rx) + radius * 2) + 1):
                m = mask[y][x]
                if m:
                    canvas.blend_px(x, y, 60, 30, 20, strength * m / 255.0)


# ---------------------------------------------------------------- palette
CREAM = (248, 232, 200)
CREAM_LIGHT = (253, 242, 218)
GOLD = (201, 141, 66)
GOLD_DARK = (172, 112, 44)
GOLD_LIGHT = (224, 172, 96)
TAN = (214, 164, 102)
BROWN_DARK = (74, 48, 28)
NOSE = (46, 30, 24)
EYE = (43, 28, 22)
PINK = (244, 168, 176)
PINK_SOFT = (250, 196, 200)
RED = (198, 52, 52)
RED_DARK = (164, 38, 38)
GOLD_TAG = (232, 178, 72)
WHITE = (255, 255, 255)


def background(c, top, bottom, bokeh_colors):
    c.vgrad(top, bottom)
    rng = random.Random(20261206)
    # soft bokeh dots, deterministic
    for _ in range(26):
        x = rng.uniform(30, W - 30)
        y = rng.uniform(30, H - 30)
        r = rng.uniform(14, 72)
        col = bokeh_colors[rng.randrange(len(bokeh_colors))]
        a = rng.uniform(0.05, 0.16)
        c.radial(x, y, r, col, a, 0.0, power=1.4)
    # tiny faint paw prints in the corners
    for (px, py, s, a) in [(120, 130, 1.0, 0.10), (905, 150, 0.8, 0.09),
                           (90, 900, 0.9, 0.08), (920, 880, 1.0, 0.10)]:
        paw_print(c, px, py, 16 * s, (255, 255, 255), a)


def paw_print(c, cx, cy, r, color, alpha):
    c.ellipse(cx, cy + 6, r * 0.62, r * 0.5, color, alpha)
    for (dx, dy) in [(-0.62, -0.55), (0.0, -0.78), (0.62, -0.55)]:
        c.circle(cx + dx * r, cy + dy * r, r * 0.30, color, alpha)


def vignette(c, strength=0.10):
    cx, cy = W / 2, H / 2
    for y in range(0, H, 1):
        dy = (y + 0.5 - cy) / 620.0
        for x in range(0, W, 1):
            dx = (x + 0.5 - cx) / 620.0
            t = dx * dx + dy * dy
            if t > 0.55:
                a = strength * min(1.0, (t - 0.55) / 0.6)
                c.blend_px(x, y, 90, 50, 30, a)


def floppy_ear(c, side, top_x, top_y, bot_x, bot_y, w_top, w_bot,
               color, inner):
    """A long floppy ear as a bezier outline. side=-1 left, +1 right."""
    s = side
    outer = bezier((top_x, top_y),
                   (top_x + s * w_top * 0.9, top_y + 60),
                   (bot_x + s * w_bot, bot_y - 90),
                   (bot_x, bot_y), 20)
    inner_edge = bezier((bot_x, bot_y),
                        (bot_x - s * w_bot * 0.55, bot_y - 110),
                        (top_x - s * w_top * 0.35, top_y + 90),
                        (top_x, top_y), 16)
    pts = outer + inner_edge[1:]
    c.polygon(pts, color)
    # inner ear shading, slightly inset
    inner_pts = bezier((top_x + s * 26, top_y + 26),
                       (top_x + s * w_top * 0.62, top_y + 95),
                       (bot_x + s * w_bot * 0.62, bot_y - 105),
                       (bot_x - s * 12, bot_y - 34), 16)
    inner_pts += bezier((bot_x - s * 12, bot_y - 34),
                        (bot_x - s * w_bot * 0.30, bot_y - 120),
                        (top_x - s * 8, top_y + 110),
                        (top_x + s * 26, top_y + 26), 12)[1:]
    c.polygon(inner_pts, inner, alpha=0.85)


def eye(c, cx, cy, r, glance=(0, 0)):
    """Huge glossy puppy eye with double catchlight."""
    gx, gy = glance
    c.ellipse(cx + gx, cy + gy, r, r * 1.12, EYE)
    # upper lid shading: a soft dark arc over the top
    c.polyline(arc_pts(cx + gx, cy + gy - r * 0.12, r * 0.98, r * 1.08,
                       math.pi * 1.08, math.pi * 1.92, 20),
               7, (30, 19, 14), alpha=0.9)
    # big main catchlight
    c.ellipse(cx + gx - r * 0.38, cy + gy - r * 0.42, r * 0.34, r * 0.42,
              WHITE, alpha=0.95)
    # small secondary catchlight
    c.ellipse(cx + gx + r * 0.42, cy + gy + r * 0.34, r * 0.16, r * 0.16,
              WHITE, alpha=0.9)
    # tiny warm reflection at the bottom
    c.ellipse(cx + gx - r * 0.1, cy + gy + r * 0.62, r * 0.22, r * 0.12,
              (255, 214, 170), alpha=0.5)


def nose_mouth(c, cx, cy, nose_w, tongue=False):
    # nose: soft rounded triangle
    pts = (bezier((cx - nose_w, cy - 6), (cx - nose_w * 0.7, cy - 22),
                  (cx - nose_w * 0.25, cy - 26), (cx, cy - 24), 10) +
           bezier((cx, cy - 24), (cx + nose_w * 0.25, cy - 26),
                  (cx + nose_w * 0.7, cy - 22), (cx + nose_w, cy - 6), 10)[1:] +
           bezier((cx + nose_w, cy - 6), (cx + nose_w * 0.55, cy + 20),
                  (cx + nose_w * 0.2, cy + 30), (cx, cy + 30), 10)[1:] +
           bezier((cx, cy + 30), (cx - nose_w * 0.2, cy + 30),
                  (cx - nose_w * 0.55, cy + 20), (cx - nose_w, cy - 6), 10)[1:])
    c.polygon(pts, NOSE)
    c.ellipse(cx - nose_w * 0.32, cy - 12, nose_w * 0.20, nose_w * 0.11,
              (255, 255, 255), alpha=0.55)
    # philtrum + w mouth
    c.polyline([(cx, cy + 30), (cx, cy + 52)], 5, NOSE, alpha=0.9)
    left = arc_pts(cx - 34, cy + 52, 34, 26, math.pi * 0.05, math.pi * 0.62, 14)
    right = arc_pts(cx + 34, cy + 52, 34, 26, math.pi * 0.38, math.pi * 0.95, 14)
    c.polyline(left, 5, NOSE, alpha=0.9)
    c.polyline(right, 5, NOSE, alpha=0.9)
    if tongue:
        # pink tongue peeking below the mouth
        c.ellipse(cx, cy + 96, 30, 34, (240, 120, 132))
        c.ellipse(cx, cy + 96, 30, 34, (240, 120, 132))
        c.polyline([(cx, cy + 66), (cx, cy + 122)], 4, (214, 96, 108),
                   alpha=0.8)


def collar(c, cx, cy, half_w, y, color=RED):
    pts = arc_pts(cx, cy, half_w, 46, math.pi * 0.12, math.pi * 0.88, 28)
    c.polyline(pts, 30, color)
    c.polyline(arc_pts(cx, cy - 4, half_w, 46, math.pi * 0.12,
                       math.pi * 0.88, 28), 4, RED_DARK, alpha=0.7)
    # gold tag
    tx, ty = cx, y + 52
    c.circle(tx, ty, 26, GOLD_TAG)
    c.circle(tx, ty, 26, (120, 82, 20), alpha=0.0)  # keeps order stable
    c.ellipse(tx, ty, 19, 19, (244, 196, 96))
    c.circle(tx - 6, ty - 7, 5, WHITE, alpha=0.8)
    c.circle(tx, ty - 30, 7, (120, 82, 20))
    c.circle(tx, ty - 30, 4, GOLD_TAG)


def paw(c, cx, cy, rx, ry, color, beans=True):
    c.ellipse(cx, cy, rx, ry, color)
    c.ellipse(cx, cy - ry * 0.12, rx * 0.86, ry * 0.82,
              CREAM_LIGHT, alpha=0.7)
    if beans:
        for dx in (-0.52, 0.0, 0.52):
            c.ellipse(cx + dx * rx, cy - ry * 0.42, rx * 0.17, ry * 0.20,
                      (226, 150, 158), alpha=0.9)
        c.ellipse(cx, cy + ry * 0.18, rx * 0.30, ry * 0.22,
                  (226, 150, 158), alpha=0.9)
    # toe lines
    for dx in (-0.28, 0.28):
        c.polyline([(cx + dx * rx, cy - ry * 0.55),
                    (cx + dx * rx * 0.9, cy - ry * 0.05)], 4,
                   (190, 150, 110), alpha=0.55)


def head_tuft(c, cx, cy, color):
    for (dx, dy, s) in [(-34, -8, 1.0), (0, -18, 1.15), (34, -8, 1.0)]:
        pts = [(cx + dx - 16 * s, cy + dy + 26),
               (cx + dx, cy + dy - 26 * s),
               (cx + dx + 16 * s, cy + dy + 26)]
        c.polygon(pts, color)


# ---------------------------------------------------------------- variant A
def draw_a(c):
    """Golden floppy-ear pup, head-on, red collar, warm peach background."""
    background(c, (255, 214, 178), (255, 240, 214),
               [(255, 190, 140), (255, 220, 170), (255, 160, 120)])
    soft_shadow(c, 512, 930, 300, 42, strength=0.28)
    # ears behind head
    floppy_ear(c, -1, 300, 330, 218, 640, 120, 92, GOLD, GOLD_DARK)
    floppy_ear(c, +1, 724, 330, 806, 640, 120, 92, GOLD, GOLD_DARK)
    # head
    c.ellipse(512, 520, 305, 285, CREAM)
    c.radial(512, 500, 300, (255, 246, 226), 0.55, 0.0, power=1.2)
    # head tuft + ear-top shading
    head_tuft(c, 512, 268, GOLD_LIGHT)
    c.ellipse(512, 300, 150, 60, GOLD_LIGHT, alpha=0.35)
    # muzzle
    c.ellipse(430, 640, 105, 82, CREAM_LIGHT)
    c.ellipse(594, 640, 105, 82, CREAM_LIGHT)
    c.ellipse(512, 672, 130, 74, CREAM_LIGHT)
    # blush
    c.radial(330, 640, 62, PINK, 0.5, 0.0)
    c.radial(694, 640, 62, PINK, 0.5, 0.0)
    # eyes: huge, low and wide
    eye(c, 396, 500, 58, glance=(4, 2))
    eye(c, 628, 500, 58, glance=(4, 2))
    # brows
    c.polyline(arc_pts(396, 452, 62, 26, math.pi * 1.15, math.pi * 1.85, 12),
               6, GOLD_LIGHT, alpha=0.8)
    c.polyline(arc_pts(628, 452, 62, 26, math.pi * 1.15, math.pi * 1.85, 12),
               6, GOLD_LIGHT, alpha=0.8)
    # nose + mouth + tongue tip
    nose_mouth(c, 512, 606, 52, tongue=True)
    # whisker dots
    rng = random.Random(7)
    for sx in (-1, 1):
        for _ in range(5):
            c.circle(512 + sx * rng.uniform(70, 150),
                     640 + rng.uniform(-18, 30), 2.5,
                     (190, 150, 110), alpha=0.5)
    # collar + tag
    collar(c, 512, 742, 210, 742)
    # paws peeking at the bottom edge
    paw(c, 330, 968, 92, 58, CREAM)
    paw(c, 694, 968, 92, 58, CREAM)
    vignette(c, 0.08)


# ---------------------------------------------------------------- variant B
def draw_b(c):
    """Tiny corgi: rounder/wider head, even bigger eyes, freckles, big paws."""
    background(c, (255, 205, 165), (255, 238, 208),
               [(255, 180, 130), (255, 215, 160), (255, 150, 110)])
    soft_shadow(c, 512, 940, 320, 44, strength=0.28)
    # short floppy ears tipped outward
    floppy_ear(c, -1, 268, 300, 168, 560, 130, 96, TAN, GOLD_DARK)
    floppy_ear(c, +1, 756, 300, 856, 560, 130, 96, TAN, GOLD_DARK)
    # wide round head
    c.ellipse(512, 500, 335, 275, CREAM)
    c.radial(512, 480, 320, (255, 247, 228), 0.55, 0.0, power=1.2)
    # tan patch over the left eye
    c.ellipse(388, 470, 108, 96, TAN, alpha=0.9)
    c.ellipse(388, 470, 108, 96, TAN, alpha=0.0)
    head_tuft(c, 512, 252, GOLD_LIGHT)
    # muzzle
    c.ellipse(436, 622, 108, 80, CREAM_LIGHT)
    c.ellipse(588, 622, 108, 80, CREAM_LIGHT)
    c.ellipse(512, 656, 132, 72, CREAM_LIGHT)
    # freckles
    rng = random.Random(11)
    for sx in (-1, 1):
        for _ in range(6):
            c.circle(512 + sx * rng.uniform(58, 140),
                     622 + rng.uniform(-12, 34), 3.2,
                     (150, 105, 66), alpha=0.65)
    # blush
    c.radial(322, 626, 64, PINK, 0.55, 0.0)
    c.radial(702, 626, 64, PINK, 0.55, 0.0)
    # extra-big eyes
    eye(c, 392, 486, 70, glance=(5, 3))
    eye(c, 632, 486, 70, glance=(5, 3))
    nose_mouth(c, 512, 592, 56, tongue=True)
    collar(c, 512, 726, 225, 726)
    # big front paws with toe beans
    paw(c, 322, 962, 108, 66, CREAM)
    paw(c, 702, 962, 108, 66, CREAM)
    vignette(c, 0.08)


# ---------------------------------------------------------------- variant E
def draw_e(c):
    """Sleepy puppy curled on a cushion: closed happy eyes, tongue out."""
    background(c, (250, 196, 178), (255, 232, 206),
               [(255, 175, 150), (255, 205, 175), (250, 160, 140)])
    # cushion
    c.ellipse(512, 880, 400, 110, (250, 214, 196))
    c.ellipse(512, 862, 400, 108, (253, 226, 210))
    c.ellipse(512, 862, 330, 84, (250, 206, 188), alpha=0.6)
    soft_shadow(c, 512, 900, 330, 40, strength=0.22)
    # curled body ring around the head
    c.ellipse(512, 640, 372, 300, GOLD_LIGHT)
    c.ellipse(512, 640, 372, 300, GOLD, alpha=0.0)
    c.ellipse(512, 640, 330, 262, (255, 240, 214))
    # flopped ears flat to the sides
    floppy_ear(c, -1, 300, 420, 168, 700, 120, 96, GOLD, GOLD_DARK)
    floppy_ear(c, +1, 724, 420, 856, 700, 120, 96, GOLD, GOLD_DARK)
    # head resting low
    c.ellipse(512, 580, 300, 260, CREAM)
    c.radial(512, 560, 290, (255, 247, 228), 0.55, 0.0, power=1.2)
    head_tuft(c, 512, 348, GOLD_LIGHT)
    # closed happy eyes: thick upward curves
    for cx in (398, 626):
        c.polyline(arc_pts(cx, 540, 52, 44, math.pi * 1.08, math.pi * 1.92, 16),
                   10, NOSE, alpha=0.95)
        # lashes
        for (dx, dy) in [(-38, -14), (-14, -26), (14, -26), (38, -14)]:
            c.polyline([(cx + dx, 540 - 18), (cx + dx * 1.25, 540 - 34)],
                       5, NOSE, alpha=0.9)
    # muzzle + blush
    c.ellipse(436, 690, 100, 76, CREAM_LIGHT)
    c.ellipse(588, 690, 100, 76, CREAM_LIGHT)
    c.ellipse(512, 718, 126, 68, CREAM_LIGHT)
    c.radial(336, 690, 60, PINK, 0.55, 0.0)
    c.radial(688, 690, 60, PINK, 0.55, 0.0)
    nose_mouth(c, 512, 656, 50, tongue=True)
    # tucked paws on the cushion
    paw(c, 356, 872, 88, 52, CREAM)
    paw(c, 668, 872, 88, 52, CREAM)
    # tiny floating "Z" hearts? small hearts above the head
    for (hx, hy, s) in [(700, 300, 1.0), (742, 250, 0.7), (660, 230, 0.55)]:
        heart(c, hx, hy, 26 * s, PINK, 0.85)
    vignette(c, 0.08)


def heart(c, cx, cy, r, color, alpha=0.9):
    pts = []
    for i in range(41):
        t = i / 40 * 2 * math.pi
        x = 16 * math.sin(t) ** 3
        y = (13 * math.cos(t) - 5 * math.cos(2 * t)
             - 2 * math.cos(3 * t) - math.cos(4 * t))
        pts.append((cx + x * r / 16.0, cy - y * r / 16.0))
    c.polygon(pts, color, alpha)


# ---------------------------------------------------------------- variant F
def draw_f(c):
    """Puppy peeking over a wooden fence: head + paws over the board."""
    background(c, (255, 214, 176), (255, 238, 210),
               [(255, 190, 140), (255, 220, 170), (255, 160, 120)])
    soft_shadow(c, 512, 700, 300, 36, strength=0.20)
    # ears behind head
    floppy_ear(c, -1, 300, 330, 216, 620, 120, 92, GOLD, GOLD_DARK)
    floppy_ear(c, +1, 724, 330, 808, 620, 120, 92, GOLD, GOLD_DARK)
    # head, slightly higher so the board cuts the lower face
    c.ellipse(512, 500, 300, 280, CREAM)
    c.radial(512, 480, 295, (255, 246, 226), 0.55, 0.0, power=1.2)
    head_tuft(c, 512, 250, GOLD_LIGHT)
    c.ellipse(430, 622, 102, 78, CREAM_LIGHT)
    c.ellipse(594, 622, 102, 78, CREAM_LIGHT)
    c.ellipse(512, 652, 128, 70, CREAM_LIGHT)
    c.radial(332, 622, 60, PINK, 0.5, 0.0)
    c.radial(692, 622, 60, PINK, 0.5, 0.0)
    # eyes looking up at the viewer
    eye(c, 396, 486, 58, glance=(3, -6))
    eye(c, 628, 486, 58, glance=(3, -6))
    nose_mouth(c, 512, 590, 52, tongue=False)
    # wooden fence board across the lower third
    c.polygon([(0, 690), (1024, 690), (1024, 1024), (0, 1024)],
              (176, 128, 82))
    for y in (760, 830, 900, 970):
        c.polyline([(0, y), (1024, y)], 3, (146, 102, 62), alpha=0.7)
    # wood grain
    rng = random.Random(23)
    for _ in range(14):
        y = rng.uniform(700, 1010)
        x0 = rng.uniform(0, 700)
        pts = [(x0 + i * 40, y + math.sin(i * 0.9) * 5) for i in range(8)]
        c.polyline(pts, 3, (146, 102, 62), alpha=0.35)
    # board top edge highlight
    c.polyline([(0, 690), (1024, 690)], 6, (206, 158, 104))
    # paws draped over the top edge
    paw(c, 330, 700, 96, 58, CREAM)
    paw(c, 694, 700, 96, 58, CREAM)
    vignette(c, 0.08)


# ---------------------------------------------------------------- variant G
def draw_g(c):
    """Winner hybrid: golden pup, B-size glossy eyes, wide floppy ears,
    body + connected paws, no tuft, single soft muzzle, red collar."""
    background(c, (255, 214, 178), (255, 240, 214),
               [(255, 190, 140), (255, 220, 170), (255, 160, 120)])
    # a few extra large soft bokeh dots for warmth
    for (x, y, r, a) in [(150, 220, 90, 0.10), (880, 260, 70, 0.09),
                         (120, 700, 60, 0.08), (900, 720, 80, 0.09)]:
        c.radial(x, y, r, (255, 200, 150), a, 0.0, power=1.4)
    soft_shadow(c, 512, 960, 320, 44, strength=0.28)
    # layered floppy ears: dark outer, golden inner — wide and visible
    floppy_ear(c, -1, 282, 292, 138, 668, 158, 112, GOLD_DARK, (146, 94, 36))
    floppy_ear(c, +1, 742, 292, 886, 668, 158, 112, GOLD_DARK, (146, 94, 36))
    floppy_ear(c, -1, 296, 306, 158, 652, 138, 98, GOLD, GOLD_DARK)
    floppy_ear(c, +1, 728, 306, 866, 652, 138, 98, GOLD, GOLD_DARK)
    # body the paws rest on: narrower chest, tucked under the head
    c.ellipse(512, 920, 250, 120, (238, 216, 180))
    c.radial(512, 905, 245, (252, 238, 212), 0.5, 0.0, power=1.2)
    # head
    c.ellipse(512, 500, 305, 280, CREAM)
    c.radial(512, 480, 300, (255, 246, 226), 0.55, 0.0, power=1.2)
    # soft forehead light instead of a tuft
    c.radial(512, 372, 130, (255, 250, 232), 0.22, 0.0)
    # single soft muzzle (no overlapping-ellipse seams)
    c.ellipse(512, 648, 150, 84, CREAM_LIGHT)
    c.ellipse(512, 706, 62, 30, CREAM_LIGHT)
    # blush
    c.radial(328, 636, 66, PINK, 0.55, 0.0)
    c.radial(696, 636, 66, PINK, 0.55, 0.0)
    # extra-big glossy eyes
    eye(c, 390, 492, 68, glance=(4, 2))
    eye(c, 634, 492, 68, glance=(4, 2))
    # soft brows
    c.polyline(arc_pts(390, 440, 66, 26, math.pi * 1.15, math.pi * 1.85, 12),
               5, GOLD_LIGHT, alpha=0.8)
    c.polyline(arc_pts(634, 440, 66, 26, math.pi * 1.15, math.pi * 1.85, 12),
               5, GOLD_LIGHT, alpha=0.8)
    # nose + mouth + tongue tip
    nose_mouth(c, 512, 600, 48, tongue=True)
    # whisker dots
    rng = random.Random(7)
    for sx in (-1, 1):
        for _ in range(5):
            c.circle(512 + sx * rng.uniform(70, 150),
                     640 + rng.uniform(-18, 30), 2.5,
                     (190, 150, 110), alpha=0.5)
    # collar + tag at the neck junction
    collar(c, 512, 768, 200, 768)
    # paws resting on the body, connected to the composition
    paw(c, 350, 952, 88, 56, CREAM)
    paw(c, 674, 952, 88, 56, CREAM)
    # tiny daisy straddling the head/ear edge on the right
    daisy(c, 738, 308, 15)
    vignette(c, 0.08)


def daisy(c, cx, cy, r):
    for k in range(6):
        a = k * math.pi / 3.0
        c.ellipse(cx + 13 * math.cos(a), cy + 13 * math.sin(a),
                  r * 0.62, r * 0.62, WHITE, alpha=0.95)
    c.circle(cx, cy, r * 0.55, (240, 190, 80))


# ---------------------------------------------------------------- dispatch
VARIANTS = {"A": draw_a, "B": draw_b, "E": draw_e, "F": draw_f, "G": draw_g}


def main():
    variant = os.environ.get("PUPPY_VARIANT", "G").upper()
    draw = VARIANTS.get(variant, draw_a)
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    os.makedirs(out_dir, exist_ok=True)
    c = Canvas()
    draw(c)
    path = os.path.join(out_dir, "entry.png")
    size = write_png(c, path)
    print(f"variant {variant}: wrote {path} ({size} bytes)")


if __name__ == "__main__":
    main()
