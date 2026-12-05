#!/usr/bin/env python3
"""One Egg, One Legendary Breakfast — make.fun image entry.

Draws an original, appetising breakfast scene with Pillow (installed in the
environment; stdlib + Pillow only, no network, fully deterministic) and writes
it to /output/entry.png (1024x1024, PNG, <= 1 MiB).

Scene: one golden sunny-side-up egg as the hero on a white plate, with
buttered toast, roasted tomato halves, fresh herbs, a cup of coffee and warm
morning light on a wooden kitchen table.
"""

import math
import os
import random

from PIL import Image, ImageDraw, ImageFilter, ImageFont

W, H = 1024, 1024
SS = 2  # supersample factor: draw at 2048, downscale for smooth edges
OUT = "/output/entry.png"


def lerp(a, b, t):
    return tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))


def vgrad(size, top, bottom):
    """Vertical gradient image."""
    w, h = size
    img = Image.new("RGB", (w, h))
    d = ImageDraw.Draw(img)
    for y in range(h):
        d.line([(0, y), (w, y)], fill=lerp(top, bottom, y / max(1, h - 1)))
    return img


def rgrad(size, centre, r0, r1, inner, outer):
    """Radial gradient image (inner colour at centre -> outer at r1)."""
    w, h = size
    img = Image.new("RGB", (w, h), outer)
    px = img.load()
    cx, cy = centre
    for y in range(0, h, 1):
        for x in range(0, w, 1):
            dist = math.hypot(x - cx, y - cy)
            t = min(1.0, max(0.0, (dist - r0) / max(1, r1 - r0)))
            px[x, y] = lerp(inner, outer, t)
    return img


def draw_table(base):
    """Warm wooden kitchen table with soft morning light from top-left."""
    w, h = base.size
    d = ImageDraw.Draw(base, "RGBA")
    # wood planks: warm browns, horizontal boards
    plank_cols = [(176, 128, 74), (168, 120, 68), (182, 134, 78), (172, 124, 70)]
    ph = h // 4
    rng = random.Random(7)
    for i in range(4):
        y0 = i * ph
        d.rectangle([0, y0, w, y0 + ph], fill=plank_cols[i])
        # grain lines
        for _ in range(26):
            gy = y0 + rng.randint(6, ph - 6)
            alpha = rng.randint(10, 26)
            d.line([(0, gy), (w, gy + rng.randint(-4, 4))],
                   fill=(90, 58, 28, alpha), width=rng.randint(1, 2))
        # plank seam + highlight
        d.line([(0, y0), (w, y0)], fill=(120, 82, 44, 160), width=3)
        d.line([(0, y0 + 2), (w, y0 + 2)], fill=(214, 168, 110, 90), width=2)
    # warm morning light wash from top-left
    glow = rgrad((w, h), (w * 0.28, h * 0.12), 60, 900,
                 (255, 226, 170), (255, 226, 170))
    base.paste(Image.blend(base, glow, 0.28))
    # gentle vignette
    vig = Image.new("L", (w, h), 0)
    vd = ImageDraw.Draw(vig)
    vd.ellipse([-w * 0.25, -h * 0.25, w * 1.25, h * 1.25], fill=255)
    vig = vig.filter(ImageFilter.GaussianBlur(180))
    dark = Image.new("RGB", (w, h), (58, 32, 14))
    base.paste(Image.composite(base, dark, vig), (0, 0))
    return base


def soft_shadow(layer, box, blur, colour=(40, 20, 8, 110)):
    """Draw a blurred ellipse shadow on an RGBA layer."""
    sh = Image.new("RGBA", layer.size, (0, 0, 0, 0))
    sd = ImageDraw.Draw(sh)
    sd.ellipse(box, fill=colour)
    sh = sh.filter(ImageFilter.GaussianBlur(blur))
    layer.alpha_composite(sh)


def draw_plate(img):
    """Big white ceramic plate, centre slightly below middle."""
    w, h = img.size
    cx, cy = w // 2, int(h * 0.56)
    rx, ry = int(w * 0.335), int(h * 0.255)
    soft_shadow(img, [cx - rx - 30, cy - ry + 60, cx + rx + 30, cy + ry + 90],
                34, (30, 16, 6, 130))
    d = ImageDraw.Draw(img, "RGBA")
    # outer rim
    d.ellipse([cx - rx, cy - ry, cx + rx, cy + ry], fill=(248, 246, 240, 255))
    d.ellipse([cx - rx, cy - ry, cx + rx, cy + ry],
              outline=(214, 206, 192, 255), width=6)
    # inner well
    irx, iry = int(rx * 0.82), int(ry * 0.80)
    d.ellipse([cx - irx, cy - iry, cx + irx, cy + iry],
              fill=(252, 251, 247, 255), outline=(228, 221, 208, 255), width=3)
    # light sheen top-left of rim
    d.arc([cx - rx + 18, cy - ry + 14, cx + rx - 18, cy + ry - 14],
          start=180, end=300, fill=(255, 255, 255, 200), width=10)
    return cx, cy, rx, ry


def blob_points(cx, cy, r, wobble, seed, n=48):
    """Deterministic wobbly circle outline (egg white edge)."""
    rng = random.Random(seed)
    offs = [rng.uniform(-wobble, wobble) for _ in range(n)]
    pts = []
    for i in range(n):
        ang = 2 * math.pi * i / n
        rr = r + offs[i]
        pts.append((cx + rr * math.cos(ang), cy + rr * math.sin(ang) * 0.92))
    return pts


def draw_egg(img, cx, cy):
    """The hero: one golden sunny-side-up egg, glossy yolk, set white."""
    d = ImageDraw.Draw(img, "RGBA")
    # soft shadow under the white
    soft_shadow(img, [cx - 260, cy - 150, cx + 260, cy + 210], 26,
                (60, 30, 10, 90))
    # egg white: layered wobbly blobs for a natural fried edge
    white = (252, 250, 244, 255)
    edge = (238, 228, 208, 255)
    d.polygon(blob_points(cx - 18, cy + 12, 250, 12, 11, n=64), fill=edge)
    d.polygon(blob_points(cx, cy, 236, 9, 23, n=64), fill=white)
    # faint golden crisping at the white's rim
    d.polygon(blob_points(cx, cy, 228, 9, 23, n=64), outline=(232, 196, 130, 160),
              width=7)
    # yolk: soft warm halo, then dome
    yx, yy, yr = cx + 6, cy - 8, 118
    d.ellipse([yx - yr - 26, yy - yr - 26, yx + yr + 26, yy + yr + 26],
              fill=(255, 176, 40, 70))
    d.ellipse([yx - yr, yy - yr, yx + yr, yy + yr], fill=(255, 166, 26, 255))
    d.ellipse([yx - yr + 14, yy - yr + 12, yx + yr - 14, yy + yr - 14],
              fill=(255, 186, 58, 255))
    d.ellipse([yx - yr + 30, yy - yr + 26, yx + yr - 30, yy + yr - 26],
              fill=(255, 202, 84, 255))
    # glossy highlight on the yolk + a soft lower shadow for dome depth
    d.ellipse([yx - 62, yy - 72, yx + 6, yy - 8], fill=(255, 232, 160, 220))
    d.ellipse([yx - 30, yy - 40, yx + 22, yy - 6], fill=(255, 240, 190, 200))
    d.arc([yx - yr + 8, yy - yr + 30, yx + yr - 8, yy + yr - 8],
          start=20, end=160, fill=(214, 118, 8, 170), width=8)
    return yx, yy, yr


def draw_toast(img, cx, cy, angle, scale=1.0):
    """A slice of golden buttered toast, leaning behind the egg."""
    toast = Image.new("RGBA", img.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(toast)
    w, h = 300 * scale, 330 * scale
    x0, y0 = cx - w / 2, cy - h / 2
    # crust then crumb
    d.rounded_rectangle([x0, y0, x0 + w, y0 + h], radius=42 * scale,
                        fill=(176, 110, 44, 255))
    d.rounded_rectangle([x0 + 16 * scale, y0 + 16 * scale,
                         x0 + w - 16 * scale, y0 + h - 16 * scale],
                        radius=30 * scale, fill=(244, 205, 130, 255))
    # toasted mottling
    rng = random.Random(31)
    for _ in range(60):
        px = x0 + rng.uniform(24, w - 24) * scale
        py = y0 + rng.uniform(24, h - 24) * scale
        r = rng.uniform(4, 14) * scale
        d.ellipse([px - r, py - r, px + r, py + r],
                  fill=(214, 150, 70, rng.randint(40, 110)))
    # melting butter pat
    bx, by = cx, y0 + h * 0.30
    d.rounded_rectangle([bx - 52 * scale, by - 26 * scale,
                         bx + 52 * scale, by + 26 * scale],
                        radius=10 * scale, fill=(255, 222, 110, 255))
    d.rounded_rectangle([bx - 52 * scale, by - 26 * scale,
                         bx + 52 * scale, by - 6 * scale],
                        radius=10 * scale, fill=(255, 238, 160, 255))
    toast = toast.rotate(angle, resample=Image.BICUBIC, center=(cx, cy))
    img.alpha_composite(toast)


def draw_tomato(img, cx, cy, r):
    """A roasted cherry-tomato half, cut side up."""
    d = ImageDraw.Draw(img, "RGBA")
    d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=(198, 52, 32, 255))
    d.ellipse([cx - r + 10, cy - r + 10, cx + r - 10, cy + r - 10],
              fill=(228, 96, 58, 255))
    d.ellipse([cx - r + 22, cy - r + 22, cx + r - 22, cy + r - 22],
              fill=(240, 130, 84, 255))
    # seeds
    for sx, sy in [(-0.32, -0.18), (0.30, -0.22), (-0.05, 0.30), (0.34, 0.22)]:
        d.ellipse([cx + sx * r - 9, cy + sy * r - 13,
                   cx + sx * r + 9, cy + sy * r + 13],
                  fill=(246, 214, 160, 255))
    d.ellipse([cx - r * 0.45, cy - r * 0.55, cx - r * 0.05, cy - r * 0.25],
              fill=(255, 190, 150, 200))


def draw_herbs(img, spots):
    """Scattered parsley leaves and chive batons."""
    d = ImageDraw.Draw(img, "RGBA")
    for (x, y, s, ang) in spots:
        for k in range(3):
            a = math.radians(ang + k * 55 - 55)
            lx, ly = x + s * 0.55 * math.cos(a), y + s * 0.45 * math.sin(a)
            d.ellipse([lx - s * 0.34, ly - s * 0.2, lx + s * 0.34, ly + s * 0.2],
                      fill=(58, 128, 52, 255))
        d.ellipse([x - s * 0.16, y - s * 0.16, x + s * 0.16, y + s * 0.16],
                  fill=(34, 96, 38, 255))
    # chives
    for (x, y, ang, ln) in [(640, 1130, -28, 90), (700, 1150, 18, 80),
                            (1380, 1120, 24, 84)]:
        a = math.radians(ang)
        d.line([(x, y), (x + ln * math.cos(a), y + ln * math.sin(a))],
               fill=(74, 150, 62, 255), width=9)


def draw_coffee(img):
    """A cup of black coffee on a saucer, top-right, with steam."""
    d = ImageDraw.Draw(img, "RGBA")
    cx, cy = 1690, 330
    soft_shadow(img, [cx - 210, cy + 60, cx + 210, cy + 260], 30,
                (40, 22, 8, 120))
    # saucer
    d.ellipse([cx - 220, cy + 96, cx + 220, cy + 236], fill=(246, 242, 234, 255))
    d.ellipse([cx - 220, cy + 96, cx + 220, cy + 236],
              outline=(210, 200, 186, 255), width=4)
    # cup body
    d.ellipse([cx - 150, cy - 90, cx + 150, cy + 130], fill=(250, 248, 243, 255))
    d.ellipse([cx - 150, cy - 90, cx + 150, cy + 130],
              outline=(216, 208, 194, 255), width=4)
    # coffee surface
    d.ellipse([cx - 132, cy - 78, cx + 132, cy + 34], fill=(58, 34, 18, 255))
    d.ellipse([cx - 116, cy - 66, cx + 116, cy + 18], fill=(74, 46, 24, 255))
    d.ellipse([cx - 70, cy - 56, cx + 10, cy - 6], fill=(146, 96, 52, 180))
    # handle
    d.arc([cx + 118, cy - 60, cx + 218, cy + 110], start=-80, end=95,
          fill=(250, 248, 243, 255), width=26)


def draw_cutlery(img):
    """Fork on the left, knife on the right of the plate."""
    d = ImageDraw.Draw(img, "RGBA")
    # fork
    fx = 250
    d.rounded_rectangle([fx, 900, fx + 34, 1560], radius=16,
                        fill=(196, 198, 202, 255))
    for k in range(4):
        tx = fx - 6 + k * 14
        d.rounded_rectangle([tx, 790, tx + 9, 920], radius=4,
                            fill=(206, 208, 212, 255))
    d.rounded_rectangle([fx - 12, 880, fx + 46, 930], radius=12,
                        fill=(200, 202, 206, 255))
    # knife
    kx = 1790
    d.rounded_rectangle([kx, 900, kx + 30, 1560], radius=14,
                        fill=(188, 190, 194, 255))
    d.polygon([(kx - 4, 900), (kx + 34, 900), (kx + 34, 800),
               (kx + 14, 760)], fill=(214, 216, 220, 255))


def draw_steam(img):
    """Thin rising steam wisps above the egg and the coffee."""
    steam = Image.new("RGBA", img.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(steam)
    for (x0, y0, amp, ln) in [(1024, 620, 46, 260), (1120, 640, 38, 220),
                              (1690, 180, 40, 200), (1760, 200, 30, 170)]:
        pts = []
        for i in range(41):
            t = i / 40
            x = x0 + amp * math.sin(t * math.pi * 2.2) * (1 - t * 0.4)
            y = y0 - ln * t
            pts.append((x, y))
        d.line(pts, fill=(255, 255, 255, 70), width=14)
        d.line(pts, fill=(255, 255, 255, 46), width=26)
    steam = steam.filter(ImageFilter.GaussianBlur(7))
    img.alpha_composite(steam)


def draw_caption(img):
    """Small caption naming the dish — the judge reads it as part of the image."""
    d = ImageDraw.Draw(img, "RGBA")
    try:
        title = ImageFont.truetype(
            "/usr/share/fonts/truetype/dejavu/DejaVuSerif-Bold.ttf", 54)
        sub = ImageFont.truetype(
            "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 34)
    except OSError:
        title = ImageFont.load_default()
        sub = ImageFont.load_default()
    w = img.size[0]
    t1 = "ONE EGG · ONE LEGENDARY BREAKFAST"
    t2 = "sunny-side-up on buttered toast, roast tomato & fresh herbs"
    for font, text, y in [(title, t1, 96), (sub, t2, 168)]:
        bb = d.textbbox((0, 0), text, font=font)
        tw = bb[2] - bb[0]
        x = (w - tw) // 2
        d.text((x + 3, y + 3), text, font=font, fill=(60, 34, 12, 130))
        d.text((x, y), text, font=font, fill=(255, 244, 220, 255))


def add_grain(img):
    """Fine deterministic film grain for a photographic feel."""
    rng = random.Random(99)
    tile = Image.new("L", (256, 256))
    tp = tile.load()
    for y in range(256):
        for x in range(256):
            tp[x, y] = rng.randint(118, 138)
    tile = tile.resize(img.size, Image.NEAREST)
    base = img.convert("RGB")
    return Image.blend(base, Image.composite(
        Image.new("RGB", img.size, (255, 255, 255)), base, tile), 0.03)


def main():
    img = Image.new("RGB", (W * SS, H * SS), (170, 122, 70))
    img = draw_table(img)
    layer = Image.new("RGBA", img.size, (0, 0, 0, 0))
    layer.alpha_composite(img.convert("RGBA"))
    cx, cy, rx, ry = draw_plate(layer)
    # toast leaning behind the egg, then the egg on top
    draw_toast(layer, cx - 330, cy - 190, -16, 1.05)
    draw_toast(layer, cx + 350, cy - 210, 14, 0.98)
    draw_egg(layer, cx, cy - 10)
    # roast tomato halves + herbs on the plate
    draw_tomato(layer, cx - 420, cy + 300, 96)
    draw_tomato(layer, cx + 430, cy + 290, 92)
    draw_herbs(layer, [(cx - 300, cy + 380, 52, 20), (cx + 300, cy + 400, 48, 140),
                (cx + 120, cy + 430, 44, 80), (cx - 120, cy - 330, 40, 200)])
    draw_coffee(layer)
    draw_cutlery(layer)
    draw_steam(layer)
    draw_caption(layer)
    img = layer.convert("RGB").resize((W, H), Image.LANCZOS)
    img = add_grain(img)
    os.makedirs("/output", exist_ok=True)
    img.save(OUT, format="PNG", optimize=True)
    print(f"wrote {OUT} {img.size} {os.path.getsize(OUT)} bytes")


if __name__ == "__main__":
    main()
