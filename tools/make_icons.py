#!/usr/bin/env python3
"""ساخت آیکون‌های اپلیکیشن (PNG) بدون هیچ کتابخانهٔ بیرونی — v2.0.0.

    python3 tools/make_icons.py

خروجی:
    public/assets/img/app-icon-192.png
    public/assets/img/app-icon-512.png
    public/assets/img/app-maskable-512.png
    public/assets/img/og-app.png   (1200×630)

لوگو با توابع فاصلهٔ علامت‌دار (SDF) کشیده می‌شود؛ بنابراین لبه‌ها نرم و
ضدپله‌اند و نیازی به فونت یا کتابخانهٔ تصویری نیست.
"""
from __future__ import annotations

import math
import os
import struct
import zlib

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "public", "assets", "img")

BRAND_A = (108, 140, 255)
BRAND_B = (160, 107, 255)
BRAND_C = (255, 122, 194)
WHITE = (255, 255, 255)


def lerp(a, b, t):
    t = max(0.0, min(1.0, t))
    return tuple(a[i] + (b[i] - a[i]) * t for i in range(3))


def gradient(t):
    return lerp(BRAND_A, BRAND_B, t / 0.62) if t < 0.62 else lerp(BRAND_B, BRAND_C, (t - 0.62) / 0.38)


def clamp01(v):
    return 0.0 if v < 0 else 1.0 if v > 1 else v


def sd_round_rect(px, py, cx, cy, hw, hh, r):
    qx = abs(px - cx) - hw + r
    qy = abs(py - cy) - hh + r
    return math.hypot(max(qx, 0.0), max(qy, 0.0)) + min(max(qx, qy), 0.0) - r


def sd_segment(px, py, ax, ay, bx, by, thickness):
    vx, vy = bx - ax, by - ay
    wx, wy = px - ax, py - ay
    denom = vx * vx + vy * vy or 1.0
    t = clamp01((wx * vx + wy * vy) / denom)
    return math.hypot(wx - vx * t, wy - vy * t) - thickness


def sd_bar(px, py, x0, y0, x1, y1, thickness):
    return sd_segment(px, py, x0, y0, x1, y1, thickness)


def glyph_d(px, py, x0, y0, w, h, stroke):
    """D: میلهٔ عمودی + کمان نیم‌دایره در سمت راست."""
    bar = sd_bar(px, py, x0 + stroke, y0, x0 + stroke, y0 + h, stroke)
    cy = y0 + h / 2
    r = (h / 2) - stroke
    arc = abs(math.hypot(px - (x0 + stroke), py - cy) - r) - stroke
    if px < x0 + stroke:
        arc = 1e9
    return min(bar, arc)


def glyph_x(px, py, x0, y0, w, h, stroke):
    """X: دو خط مورب."""
    a = sd_bar(px, py, x0 + stroke, y0 + stroke, x0 + w - stroke, y0 + h - stroke, stroke)
    b = sd_bar(px, py, x0 + w - stroke, y0 + stroke, x0 + stroke, y0 + h - stroke, stroke)
    return min(a, b)


def logo_cover(px, py, size, cx, cy, scale=1.0):
    """پوشش سفید لوگوی DX در مربع size×size حول مرکز (cx, cy)."""
    s = size * 0.30 * scale          # مقیاس حروف
    stroke = s * 0.115
    gap = s * 0.18
    h = s * 2
    d_x = cx - s - gap / 2
    x_x = cx + gap / 2
    y0 = cy - h / 2
    dist = min(glyph_d(px, py, d_x, y0, s, h, stroke), glyph_x(px, py, x_x, y0, s, h, stroke))
    return clamp01(0.5 - dist)


def draw(size: int, radius_ratio: float = 0.235, mark: float = 1.0) -> list[list[tuple]]:
    r = size * radius_ratio
    rows = []
    c = size / 2
    for y in range(size):
        row = []
        for x in range(size):
            px, py = x + 0.5, y + 0.5
            t = (x / size) * 0.42 + (y / size) * 0.58
            col = gradient(t)
            # درخشش نرم بالا-چپ
            glow = max(0.0, 1 - math.hypot(px / size - 0.22, py / size - 0.18) / 0.55) ** 2
            col = tuple(min(255, col[i] + glow * 26) for i in range(3))
            alpha = clamp01(r - sd_round_rect(px, py, c, c, size / 2 - 0.5, size / 2 - 0.5, r) + 0.5)
            m = logo_cover(px, py, size, c, c, mark)
            if m > 0:
                col = tuple(col[i] * (1 - m) + 255 * m for i in range(3))
            row.append((int(col[0]), int(col[1]), int(col[2]), int(alpha * 255)))
        rows.append(row)
    return rows


def write_png(path: str, rows: list[list[tuple]]) -> None:
    h, w = len(rows), len(rows[0])
    raw = bytearray()
    for row in rows:
        raw.append(0)
        for px in row:
            raw.extend(px)

    def chunk(tag: bytes, data: bytes) -> bytes:
        return (struct.pack(">I", len(data)) + tag + data +
                struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF))

    png = b"\x89PNG\r\n\x1a\n"
    png += chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 6, 0, 0, 0))
    png += chunk(b"IDAT", zlib.compress(bytes(raw), 9))
    png += chunk(b"IEND", b"")
    with open(path, "wb") as fh:
        fh.write(png)
    print("wrote", os.path.relpath(path, ROOT), f"{w}x{h}", os.path.getsize(path) // 1024, "KB")


def og_image(width: int = 1200, height: int = 630) -> list[list[tuple]]:
    """تصویر OG: زمینهٔ تیره با هاله‌های برند + پلاک لوگو + شبکهٔ محو."""
    plate = draw(320)
    px0, py0 = 96, (height - 320) // 2
    rows = []
    for y in range(height):
        row = []
        for x in range(width):
            gx, gy = x / width, y / height
            base = lerp((6, 10, 20), (16, 24, 44), gy)
            g1 = max(0.0, 1 - math.hypot(gx - 0.86, gy - 0.06) / 0.6) ** 2
            g2 = max(0.0, 1 - math.hypot(gx - 0.62, gy - 1.05) / 0.5) ** 2
            col = [base[i] + g1 * 70 * (0.6 + 0.4 * i) + g2 * 26 for i in range(3)]
            # شبکهٔ نقطه‌ای محو
            if (x % 44 < 2) and (y % 44 < 2) and gx > 0.5:
                col = [c + 16 for c in col]
            # نوارهای مورب تزئینی
            diag = (x + y) % 520
            if 0 <= diag < 2 and gx > 0.45:
                col = [c + 24 for c in col]
            pxx = None
            if px0 <= x < px0 + 320 and py0 <= y < py0 + 320:
                pxx = plate[y - py0][x - px0]
            if pxx and pxx[3] > 0:
                a = pxx[3] / 255
                col = [col[i] * (1 - a) + pxx[i] * a for i in range(3)]
            row.append((int(min(255, col[0])), int(min(255, col[1])), int(min(255, col[2])), 255))
        rows.append(row)
    return rows


def main() -> None:
    os.makedirs(OUT, exist_ok=True)
    write_png(os.path.join(OUT, "app-icon-192.png"), draw(192))
    write_png(os.path.join(OUT, "app-icon-512.png"), draw(512))
    write_png(os.path.join(OUT, "app-maskable-512.png"), draw(512, radius_ratio=0.5, mark=0.82))
    write_png(os.path.join(OUT, "og-app.png"), og_image())


if __name__ == "__main__":
    main()
