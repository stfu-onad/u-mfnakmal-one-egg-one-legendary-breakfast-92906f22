#!/usr/bin/env python3
"""One Egg, One Legendary Breakfast -- make.fun image entry.

Pure Python standard library only (math, os, random, struct, zlib).
No Pillow, no third-party code, no font files, no network. Fully
deterministic (fixed seeds). Writes /output/entry.png, 1024x1024.

Scene: one golden sunny-side-up egg as the hero on a white plate, with
buttered toast, roasted tomato halves, fresh herbs, a cup of black coffee
and warm morning light on a wooden kitchen table.

The renderer is a small scanline rasterizer over a bytearray canvas:
row fills, ellipse scanlines, polygon scanline fills, thick lines and
arcs, alpha blends, plus a hand-rolled PNG encoder (zlib + struct).
"""

import math
import os
import random
import struct
import zlib

W, H = 1024, 1024

# RGB canvas, row-major.
buf = bytearray(W * H * 3)


def fill_row(y, x0, x1, c):
    """Fill part of one row with a solid RGB colour (tuple of 3 ints)."""
    if y < 0 or y >= H:
        return
    if x0 < 0:
        x0 = 0
    if x1 > W:
        x1 = W
    if x0 >= x1:
        return
    o = (y * W + x0) * 3
    buf[o:o + (x1 - x0) * 3] = bytes(c) * (x1 - x0)


def fill_rect(x0, y0, x1, y1, c):
    """Fill an axis-aligned rectangle with a solid colour."""
    if x0 < 0:
        x0 = 0
    if y0 < 0:
        y0 = 0
    if x1 > W:
        x1 = W
    if y1 > H:
        y1 = H
    if x0 >= x1 or y0 >= y1:
        return
    row = bytes(c) * (x1 - x0)
    n = (x1 - x0) * 3
    for y in range(y0, y1):
        o = (y * W + x0) * 3
        buf[o:o + n] = row


def blend_row(y, x0, x1, r, g, b, a):
    """Alpha-blend a row segment (a: 0 transparent .. 255 opaque)."""
    if a <= 0 or y < 0 or y >= H:
        return
    if x0 < 0:
        x0 = 0
    if x1 > W:
        x1 = W
    if x0 >= x1:
        return
    if a >= 255:
        fill_row(y, x0, x1, (r, g, b))
        return
    ia = 255 - a
    o = (y * W + x0) * 3
    bl = buf
    for _ in range(x1 - x0):
        bl[o] = (r * a + bl[o] * ia) // 255
        bl[o + 1] = (g * a + bl[o + 1] * ia) // 255
        bl[o + 2] = (b * a + bl[o + 2] * ia) // 255
        o += 3


def ellipse_rows(cx, cy, rx, ry):
    """Yield (y, x0, x1) scanline spans of a filled ellipse."""
    if rx <= 0 or ry <= 0:
        return
    rxsq = float(rx * rx)
    rysq = float(ry * ry)
    for y in range(cy - ry, cy + ry + 1):
        dy = y - cy
        t = 1.0 - (dy * dy) / rysq
        if t <= 0.0:
            continue
        hw = int(rx * math.sqrt(t))
        yield y, cx - hw, cx + hw + 1


def ellipse_fill(cx, cy, rx, ry, c):
    for y, x0, x1 in ellipse_rows(cx, cy, rx, ry):
        fill_row(y, x0, x1, c)


def ellipse_blend(cx, cy, rx, ry, r, g, b, a):
    for y, x0, x1 in ellipse_rows(cx, cy, rx, ry):
        blend_row(y, x0, x1, r, g, b, a)


def poly_spans(pts):
    """Yield (y, x0, x1) scanline spans of a filled polygon (float pts)."""
    n = len(pts)
    ys = [p[1] for p in pts]
    ymin = max(0, int(math.floor(min(ys))))
    ymax = min(H - 1, int(math.ceil(max(ys))))
    for y in range(ymin, ymax + 1):
        xs = []
        for i in range(n):
            x0, y0 = pts[i]
            x1, y1 = pts[(i + 1) % n]
            if (y0 <= y < y1) or (y1 <= y < y0):
                xs.append(x0 + (y - y0) * (x1 - x0) / (y1 - y0))
        if len(xs) < 2:
            continue
        xs.sort()
        for k in range(0, len(xs) - 1, 2):
            yield y, int(math.ceil(xs[k])), int(xs[k + 1]) + 1


def poly_fill(pts, c):
    for y, x0, x1 in poly_spans(pts):
        fill_row(y, x0, x1, c)


def poly_blend(pts, r, g, b, a):
    for y, x0, x1 in poly_spans(pts):
        blend_row(y, x0, x1, r, g, b, a)


def rrect_fill(x0, y0, x1, y1, rad, c):
    """Filled rounded rectangle."""
    if rad <= 0:
        fill_rect(x0, y0, x1, y1, c)
        return
    rad = min(rad, (x1 - x0) // 2, (y1 - y0) // 2)
    for y in range(y0, y1 + 1):
        if y < y0 + rad:
            d = (y0 + rad) - y
            s = int(math.sqrt(max(0, rad * rad - d * d)))
            lx, rx = x0 + rad - s, x1 - rad + s
        elif y > y1 - rad:
            d = y - (y1 - rad)
            s = int(math.sqrt(max(0, rad * rad - d * d)))
            lx, rx = x0 + rad - s, x1 - rad + s
        else:
            lx, rx = x0, x1
        fill_row(y, lx, rx, c)


def thick_line(x0, y0, x1, y1, w, c):
    """Solid line of width w (drawn as a polygon)."""
    dx, dy = x1 - x0, y1 - y0
    ln = math.hypot(dx, dy)
    if ln < 1e-6:
        ellipse_fill(int(x0), int(y0), max(1, w // 2), max(1, w // 2), c)
        return
    nx, ny = -dy / ln * w / 2.0, dx / ln * w / 2.0
    poly_fill([(x0 + nx, y0 + ny), (x1 + nx, y1 + ny),
               (x1 - nx, y1 - ny), (x0 - nx, y0 - ny)], c)


def thick_line_blend(x0, y0, x1, y1, w, r, g, b, a):
    dx, dy = x1 - x0, y1 - y0
    ln = math.hypot(dx, dy)
    if ln < 1e-6:
        ellipse_blend(int(x0), int(y0), max(1, w // 2), max(1, w // 2),
                      r, g, b, a)
        return
    nx, ny = -dy / ln * w / 2.0, dx / ln * w / 2.0
    poly_blend([(x0 + nx, y0 + ny), (x1 + nx, y1 + ny),
                (x1 - nx, y1 - ny), (x0 - nx, y0 - ny)], r, g, b, a)


def arc_blend(cx, cy, rx, ry, a0deg, a1deg, w, r, g, b, a):
    """Thick translucent arc (angles in degrees, 0 = 3 o'clock, y down)."""
    steps = max(8, int(abs(a1deg - a0deg) / 6))
    prev = None
    for i in range(steps + 1):
        ang = math.radians(a0deg + (a1deg - a0deg) * i / steps)
        p = (cx + rx * math.cos(ang), cy + ry * math.sin(ang))
        if prev is not None:
            thick_line_blend(prev[0], prev[1], p[0], p[1], w, r, g, b, a)
        prev = p


def write_png(path):
    """Encode the canvas as an RGB PNG (filter 0, zlib level 6)."""
    raw = bytearray()
    for y in range(H):
        raw.append(0)
        raw += buf[y * W * 3:(y + 1) * W * 3]
    comp = zlib.compress(bytes(raw), 6)

    def chunk(tag, data):
        out = struct.pack(">I", len(data)) + tag + data
        out += struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)
        return out

    ihdr = struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0)
    data = (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr)
            + chunk(b"IDAT", comp) + chunk(b"IEND", b""))
    with open(path, "wb") as f:
        f.write(data)
    return len(data)


# ---------------------------------------------------------------------------
# Tiny 5x7 bitmap font (uppercase, digits, a few marks) for the caption.
# ---------------------------------------------------------------------------
FONT = {
    "A": ("01110", "10001", "10001", "11111", "10001", "10001", "10001"),
    "B": ("11110", "10001", "10001", "11110", "10001", "10001", "11110"),
    "C": ("01110", "10001", "10000", "10000", "10000", "10001", "01110"),
    "D": ("11110", "10001", "10001", "10001", "10001", "10001", "11110"),
    "E": ("11111", "10000", "10000", "11110", "10000", "10000", "11111"),
    "F": ("11111", "10000", "10000", "11110", "10000", "10000", "10000"),
    "G": ("01110", "10001", "10000", "10111", "10001", "10001", "01111"),
    "H": ("10001", "10001", "10001", "11111", "10001", "10001", "10001"),
    "I": ("01110", "00100", "00100", "00100", "00100", "00100", "01110"),
    "J": ("00111", "00010", "00010", "00010", "00010", "10010", "01100"),
    "K": ("10001", "10010", "10100", "11000", "10100", "10010", "10001"),
    "L": ("10000", "10000", "10000", "10000", "10000", "10000", "11111"),
    "M": ("10001", "11011", "10101", "10101", "10001", "10001", "10001"),
    "N": ("10001", "11001", "10101", "10011", "10001", "10001", "10001"),
    "O": ("01110", "10001", "10001", "10001", "10001", "10001", "01110"),
    "P": ("11110", "10001", "10001", "11110", "10000", "10000", "10000"),
    "Q": ("01110", "10001", "10001", "10001", "10101", "10010", "01101"),
    "R": ("11110", "10001", "10001", "11110", "10100", "10010", "10001"),
    "S": ("01111", "10000", "10000", "01110", "00001", "00001", "11110"),
    "T": ("11111", "00100", "00100", "00100", "00100", "00100", "00100"),
    "U": ("10001", "10001", "10001", "10001", "10001", "10001", "01110"),
    "V": ("10001", "10001", "10001", "10001", "10001", "01010", "00100"),
    "W": ("10001", "10001", "10001", "10101", "10101", "11011", "10001"),
    "X": ("10001", "10001", "01010", "00100", "01010", "10001", "10001"),
    "Y": ("10001", "10001", "01010", "00100", "00100", "00100", "00100"),
    "Z": ("11111", "00001", "00010", "00100", "01000", "10000", "11111"),
    "-": ("00000", "00000", "00000", "01110", "00000", "00000", "00000"),
    "&": ("01100", "10010", "10100", "01000", "10101", "10010", "01101"),
    ".": ("00000", "00000", "00000", "00000", "00000", "01100", "01100"),
    " ": ("00000", "00000", "00000", "00000", "00000", "00000", "00000"),
}


def text_width(s, scale):
    return len(s) * 6 * scale - scale


def draw_text(s, x, y, scale, c):
    """Draw text with the embedded bitmap font (no font files)."""
    for ch in s:
        glyph = FONT.get(ch, FONT[" "])
        for gy in range(7):
            row = glyph[gy]
            for gx in range(5):
                if row[gx] == "1":
                    fill_rect(x + gx * scale, y + gy * scale,
                              x + (gx + 1) * scale, y + (gy + 1) * scale, c)
        x += 6 * scale


def rot_rect(cx, cy, w, h, ang_deg):
    """Corners of a rectangle rotated about its centre (float points)."""
    a = math.radians(ang_deg)
    ca, sa = math.cos(a), math.sin(a)
    pts = []
    for sx, sy in ((-w / 2, -h / 2), (w / 2, -h / 2),
                   (w / 2, h / 2), (-w / 2, h / 2)):
        pts.append((cx + sx * ca - sy * sa, cy + sx * sa + sy * ca))
    return pts


def rot_point(cx, cy, lx, ly, ang_deg):
    a = math.radians(ang_deg)
    ca, sa = math.cos(a), math.sin(a)
    return (cx + lx * ca - ly * sa, cy + lx * sa + ly * ca)


# ---------------------------------------------------------------------------
# Scene
# ---------------------------------------------------------------------------
def draw_table():
    fill_rect(0, 0, W, H, (170, 122, 70))
    plank_cols = [(176, 128, 74), (168, 120, 68),
                  (182, 134, 78), (172, 124, 70)]
    ph = H // 4
    rng = random.Random(7)
    for i in range(4):
        y0 = i * ph
        fill_rect(0, y0, W, y0 + ph, plank_cols[i])
        for _ in range(13):
            gy = y0 + rng.randint(6, ph - 6)
            wdt = rng.randint(1, 2)
            for yy in range(gy, min(y0 + ph, gy + wdt)):
                blend_row(yy, 0, W, 90, 58, 28, rng.randint(10, 26))
        for yy in range(y0, y0 + 3):
            blend_row(yy, 0, W, 120, 82, 44, 160)
        for yy in range(y0 + 3, y0 + 5):
            blend_row(yy, 0, W, 214, 168, 110, 90)
    # warm morning light wash from the top
    for y in range(0, 700):
        a = int(56 * (1.0 - y / 700.0))
        if a > 0:
            blend_row(y, 0, W, 255, 226, 170, a)
    # soft radial glow, top-left
    ellipse_blend(287, 123, 500, 380, 255, 226, 170, 34)
    # gentle vignette: darken the parts outside shrinking circles.
    # Many faint rings (not a few strong ones) so no band edge shows.
    for rad in range(480, 721, 24):
        a = 5
        for y in range(H):
            dy = y - 512
            t = 1.0 - (dy * dy) / float(rad * rad)
            if t <= 0.0:
                blend_row(y, 0, W, 46, 26, 12, a)
            else:
                hw = int(rad * math.sqrt(t))
                blend_row(y, 0, 512 - hw, 46, 26, 12, a)
                blend_row(y, 512 + hw + 1, W, 46, 26, 12, a)


def draw_plate():
    cx, cy, rx, ry = 512, 573, 343, 261
    ellipse_blend(cx, cy + 78, 368, 116, 30, 16, 6, 110)
    ellipse_blend(cx, cy + 66, 386, 128, 30, 16, 6, 42)
    ellipse_fill(cx, cy, rx, ry, (248, 246, 240))
    ellipse_fill(cx, cy, rx - 3, ry - 3, (214, 206, 192))
    ellipse_fill(cx, cy, rx - 6, ry - 6, (248, 246, 240))
    irx, iry = int(rx * 0.82), int(ry * 0.80)
    ellipse_fill(cx, cy, irx, iry, (252, 251, 247))
    ellipse_blend(cx, cy, irx - 2, iry - 2, 228, 221, 208, 255)
    ellipse_fill(cx, cy, irx - 4, iry - 4, (252, 251, 247))
    # sheen on the rim, top-left
    arc_blend(cx, cy, rx - 16, ry - 14, 180, 300, 5, 255, 255, 255, 200)
    return cx, cy, rx, ry


def blob_points(cx, cy, r, wobble, seed, n=64):
    rng = random.Random(seed)
    offs = [rng.uniform(-wobble, wobble) for _ in range(n)]
    pts = []
    for i in range(n):
        ang = 2 * math.pi * i / n
        rr = r + offs[i]
        pts.append((cx + rr * math.cos(ang), cy + rr * math.sin(ang) * 0.92))
    return pts


def draw_egg(cx, cy):
    # soft shadow under the white
    ellipse_blend(cx, cy + 28, 165, 78, 60, 30, 10, 55)
    # egg white: layered wobbly blobs for a natural fried edge
    poly_fill(blob_points(cx - 9, cy + 6, 125, 6, 11), (238, 228, 208))
    poly_fill(blob_points(cx, cy, 118, 5, 23), (252, 250, 244))
    # yolk: soft warm halo, then dome
    yx, yy, yr = cx + 3, cy - 4, 59
    ellipse_blend(yx, yy, yr + 13, yr + 13, 255, 176, 40, 70)
    ellipse_fill(yx, yy, yr, yr, (255, 166, 26))
    ellipse_fill(yx, yy, yr - 7, yr - 7, (255, 186, 58))
    ellipse_fill(yx, yy, yr - 15, yr - 15, (255, 202, 84))
    # glossy highlight on the yolk + lower shading for dome depth
    ellipse_blend(yx - 28, yy - 40, 34, 32, 255, 232, 160, 220)
    ellipse_blend(yx - 4, yy - 23, 26, 17, 255, 240, 190, 200)
    arc_blend(yx, yy, yr - 8, yr - 8, 20, 160, 4, 214, 118, 8, 170)
    return yx, yy, yr


def draw_toast(cx, cy, angle, scale=1.0):
    w, h = 150 * scale, 165 * scale
    pts = rot_rect(cx, cy, w, h, angle)
    poly_fill(pts, (176, 110, 44))  # crust
    poly_fill(rot_rect(cx, cy, w - 16 * scale, h - 16 * scale, angle),
              (244, 205, 130))  # crumb
    # toasted mottling
    rng = random.Random(31)
    a = math.radians(angle)
    ca, sa = math.cos(a), math.sin(a)
    for _ in range(30):
        lx = rng.uniform(-w / 2 + 12, w / 2 - 12)
        ly = rng.uniform(-h / 2 + 12, h / 2 - 12)
        x = cx + lx * ca - ly * sa
        y = cy + lx * sa + ly * ca
        r = rng.uniform(2, 7) * scale
        ellipse_blend(int(x), int(y), int(r), int(r),
                      214, 150, 70, rng.randint(40, 110))
    # melting butter pat
    bx, by = rot_point(cx, cy, 0, -h * 0.20, angle)
    poly_fill(rot_rect(bx, by, 52 * scale, 26 * scale, angle),
              (255, 222, 110))
    bx2, by2 = rot_point(cx, cy, 0, -h * 0.20 - 5 * scale, angle)
    poly_fill(rot_rect(bx2, by2, 52 * scale, 13 * scale, angle),
              (255, 238, 160))


def draw_tomato(cx, cy, r):
    ellipse_fill(cx, cy, r, r, (198, 52, 32))
    ellipse_fill(cx, cy, r - 5, r - 5, (228, 96, 58))
    ellipse_fill(cx, cy, r - 11, r - 11, (240, 130, 84))
    for sx, sy in [(-0.32, -0.18), (0.30, -0.22),
                   (-0.05, 0.30), (0.34, 0.22)]:
        ellipse_fill(int(cx + sx * r), int(cy + sy * r), 5, 7,
                     (246, 214, 160))
    ellipse_blend(int(cx - r * 0.25), int(cy - r * 0.40),
                  int(r * 0.20), int(r * 0.15), 255, 190, 150, 200)


def draw_herbs(spots):
    for (x, y, s, ang) in spots:
        for k in range(3):
            a = math.radians(ang + k * 55 - 55)
            lx = int(x + s * 0.55 * math.cos(a))
            ly = int(y + s * 0.45 * math.sin(a))
            ellipse_fill(lx, ly, int(s * 0.34), int(s * 0.20), (58, 128, 52))
        ellipse_fill(x, y, int(s * 0.16), int(s * 0.16), (34, 96, 38))
    # chives
    for (x, y, ang, ln) in [(320, 565, -28, 45), (350, 575, 18, 40),
                            (690, 560, 24, 42)]:
        a = math.radians(ang)
        thick_line(x, y, int(x + ln * math.cos(a)), int(y + ln * math.sin(a)),
                   5, (74, 150, 62))


def draw_coffee():
    cx, cy = 845, 165
    ellipse_blend(cx, cy + 78, 105, 42, 40, 22, 8, 120)
    # saucer
    ellipse_fill(cx, cy + 83, 110, 35, (246, 242, 234))
    ellipse_fill(cx, cy + 83, 108, 33, (210, 200, 186))
    ellipse_fill(cx, cy + 83, 106, 31, (246, 242, 234))
    # cup body
    ellipse_fill(cx, cy + 10, 75, 55, (250, 248, 243))
    ellipse_fill(cx, cy + 10, 73, 53, (216, 208, 194))
    ellipse_fill(cx, cy + 10, 71, 51, (250, 248, 243))
    # coffee surface
    ellipse_fill(cx, cy - 11, 66, 28, (58, 34, 18))
    ellipse_fill(cx, cy - 11, 58, 21, (74, 46, 24))
    ellipse_blend(cx - 35, cy - 21, 35, 14, 146, 96, 52, 180)
    # handle
    arc_blend(cx + 84, cy + 12, 25, 42, -80, 95, 13, 250, 248, 243, 255)


def draw_cutlery():
    # fork, left of the plate
    fx = 125
    rrect_fill(fx, 450, fx + 17, 780, 8, (196, 198, 202))
    for k in range(4):
        tx = fx - 3 + k * 7
        rrect_fill(tx, 395, tx + 5, 460, 2, (206, 208, 212))
    rrect_fill(fx - 6, 440, fx + 23, 465, 6, (200, 202, 206))
    # knife, right of the plate
    kx = 895
    rrect_fill(kx, 450, kx + 15, 780, 7, (188, 190, 194))
    poly_fill([(kx - 2, 450), (kx + 17, 450), (kx + 17, 400), (kx + 7, 380)],
              (214, 216, 220))


def draw_steam():
    for (x0, y0, amp, ln) in [(512, 310, 23, 130), (560, 320, 19, 110),
                              (845, 90, 20, 100), (880, 100, 15, 85)]:
        pts = []
        for i in range(41):
            t = i / 40
            x = x0 + amp * math.sin(t * math.pi * 2.2) * (1 - t * 0.4)
            y = y0 - ln * t
            pts.append((x, y))
        for wdt, a in ((7, 70), (13, 46)):
            for i in range(len(pts) - 1):
                thick_line_blend(pts[i][0], pts[i][1], pts[i + 1][0],
                                 pts[i + 1][1], wdt, 255, 255, 255, a)


def draw_caption():
    t1 = "ONE EGG . ONE LEGENDARY BREAKFAST"
    t2 = "SUNNY-SIDE-UP . BUTTERED TOAST . ROAST TOMATO & HERBS"
    for text, y, scale in ((t1, 30, 4), (t2, 66, 3)):
        wdt = text_width(text, scale)
        x = (W - wdt) // 2
        draw_text(text, x + 2, y + 2, scale, (60, 34, 12))
        draw_text(text, x, y, scale, (255, 244, 220))


def main():
    draw_table()
    cx, cy, rx, ry = draw_plate()
    # toast leaning behind the egg, then the egg on top
    draw_toast(cx - 165, cy - 95, -16, 1.05)
    draw_toast(cx + 175, cy - 105, 14, 0.98)
    draw_egg(cx, cy - 10)
    # roast tomato halves + herbs on the plate
    draw_tomato(cx - 210, cy + 150, 48)
    draw_tomato(cx + 215, cy + 145, 46)
    draw_herbs([(cx - 150, cy + 190, 26, 20), (cx + 150, cy + 200, 24, 140),
                (cx + 60, cy + 215, 22, 80), (cx - 60, cy - 165, 20, 200)])
    draw_coffee()
    draw_cutlery()
    draw_steam()
    draw_caption()
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    os.makedirs(out_dir, exist_ok=True)
    path = out_dir + "/entry.png"
    size = write_png(path)
    print("wrote %s %dx%d %d bytes" % (path, W, H, size))


if __name__ == "__main__":
    main()
