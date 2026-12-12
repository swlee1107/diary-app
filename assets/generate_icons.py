#!/usr/bin/env python3
"""Generate PNG and ICO icons from assets/icon.svg design — pure Python, no dependencies.

Recreates the SVG artwork (blue book + white page + red bookmark + orange pen)
with simple rasterization so that icon.png / icon.ico can be regenerated
anywhere without cairosvg/Pillow.
"""

import struct
import zlib
from pathlib import Path

ASSETS = Path(__file__).parent
SIZE = 256  # master render size


# ---------------------------------------------------------------- primitives
def lerp(a, b, t):
    return tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))


def rounded_rect_mask(x, y, x0, y0, x1, y1, r):
    """True if (x, y) inside rounded rect."""
    if not (x0 <= x < x1 and y0 <= y < y1):
        return False
    nx = min(x - x0, x1 - 1 - x)
    ny = min(y - y0, y1 - 1 - y)
    if nx >= r or ny >= r:
        return True
    return (r - nx - 1) ** 2 + (r - ny - 1) ** 2 <= r * r


def in_triangle(px, py, p0, p1, p2):
    """Point-in-triangle via sign of cross products."""
    def cross(ax, ay, bx, by):
        return ax * by - ay * bx

    d1 = cross(px - p0[0], py - p0[1], p1[0] - p0[0], p1[1] - p0[1])
    d2 = cross(px - p1[0], py - p1[1], p2[0] - p1[0], p2[1] - p1[1])
    d3 = cross(px - p2[0], py - p2[1], p0[0] - p2[0], p0[1] - p2[1])
    has_neg = d1 < 0 or d2 < 0 or d3 < 0
    has_pos = d1 > 0 or d2 > 0 or d3 > 0
    return not (has_neg and has_pos)


# ------------------------------------------------------------------ artwork
def render(size):
    """Render the diary icon at the given square size. Returns bytearray RGBA."""
    s = size / 64.0  # SVG viewBox is 64x64
    px = bytearray(size * size * 4)

    BLUE_TOP = (52, 152, 219)
    BLUE_BOT = (41, 128, 185)
    PAGE_TOP = (255, 255, 255)
    PAGE_BOT = (240, 240, 240)
    COVER_EDGE = (26, 82, 118)
    LINE = (224, 224, 224)
    PEN = (243, 156, 18)
    PEN_CLIP = (236, 240, 241)
    PEN_TIP = (127, 140, 141)
    RIBBON = (231, 76, 60)

    def put(i, rgb, a=255):
        px[i] = rgb[0]
        px[i + 1] = rgb[1]
        px[i + 2] = rgb[2]
        px[i + 3] = a

    for y in range(size):
        for x in range(size):
            fx, fy = x / s, y / s  # SVG-space coordinates
            i = (y * size + x) * 4
            color = None

            # Book cover (rounded, vertical gradient)
            if rounded_rect_mask(fx, fy, 8, 6, 56, 58, 4):
                t = (fy - 6) / 52.0
                color = lerp(BLUE_TOP, BLUE_BOT, t)
                # darker outline
                if fx < 9 or fx >= 55 or fy < 7 or fy >= 57:
                    color = COVER_EDGE

            # Pages (gradient white)
            if rounded_rect_mask(fx, fy, 12, 10, 52, 50, 1.5):
                t = (fy - 10) / 40.0
                color = lerp(PAGE_TOP, PAGE_BOT, t)

            # Ruled lines on the page
            for ly in (20, 28, 36):
                if 18 <= fx < 46 and ly <= fy < ly + 1:
                    color = LINE

            # Bookmark ribbon (top-right, rounded bottom)
            if rounded_rect_mask(fx, fy, 40, 6, 52, 22, 3):
                color = RIBBON
                if fx < 41 or fx >= 51 or fy < 7:
                    color = (192, 57, 43)
                # ribbon notch
                if fy >= 19 and 45 <= fx < 47:
                    color = None

            # Pen (vertical, right of center)
            if 42 <= fx < 48 and 4 <= fy < 22:
                color = PEN
            if 44 <= fx < 46 and 6 <= fy < 10:
                color = PEN_CLIP
            if in_triangle(fx, fy, (43, 22), (47, 22), (45, 26)):
                color = PEN_TIP

            if color is not None:
                put(i, color)
    return px


# ------------------------------------------------------------------- png/ico
def write_png(path: Path, size: int, rgba: bytearray):
    def chunk(tag, data):
        return (struct.pack(">I", len(data)) + tag + data
                + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF))

    raw = b"".join(b"\x00" + bytes(rgba[y * size * 4:(y + 1) * size * 4])
                   for y in range(size))
    ihdr = struct.pack(">IIBBBBB", size, size, 8, 6, 0, 0, 0)
    png = (b"\x89PNG\r\n\x1a\n"
           + chunk(b"IHDR", ihdr)
           + chunk(b"IDAT", zlib.compress(raw, 9))
           + chunk(b"IEND", b""))
    path.write_bytes(png)
    return png


def downscale(rgba, src, dst):
    """Box-filter downscale a square RGBA bytearray."""
    factor = src // dst
    out = bytearray(dst * dst * 4)
    for y in range(dst):
        for x in range(dst):
            r = g = b_ = a = 0
            for dy in range(factor):
                for dx in range(factor):
                    idx = ((y * factor + dy) * src + x * factor + dx) * 4
                    r += rgba[idx]
                    g += rgba[idx + 1]
                    b_ += rgba[idx + 2]
                    a += rgba[idx + 3]
            n = factor * factor
            o = (y * dst + x) * 4
            out[o], out[o + 1], out[o + 2], out[o + 3] = r // n, g // n, b_ // n, a // n
    return out


def bmp_entry(size: int, rgba: bytearray) -> bytes:
    """32bpp BMP image data for an ICO entry (bottom-up BGRA + AND mask)."""
    stride = size * 4
    pixels = bytearray()
    for y in range(size - 1, -1, -1):
        row = rgba[y * stride:(y + 1) * stride]
        for x in range(size):
            i = x * 4
            pixels += bytes((row[i + 2], row[i + 1], row[i], row[i + 3]))
    mask_stride = ((size + 31) // 32) * 4
    mask = bytes(mask_stride * size)  # alpha-only image: empty AND mask
    header = struct.pack("<IiiHHIIiiII", 40, size, size * 2, 1, 32, 0,
                         len(pixels) + len(mask), 0, 0, 0, 0)
    return header + bytes(pixels) + mask


def write_ico(path: Path, png256: bytes, rgba256: bytearray, sizes=(16, 32, 48, 64)):
    images = []  # (width, height, bytes, is_png)
    for s in sizes:
        images.append((s, s, bmp_entry(s, downscale(rgba256, SIZE, s)), False))
    images.append((256, 256, png256, True))  # PNG-compressed entry

    count = len(images)
    data = struct.pack("<HHH", 0, 1, count)
    offset = 6 + 16 * count
    entries = b""
    body = b""
    for w, h, img, is_png in images:
        entries += struct.pack("<BBBBHHII",
                               0 if w >= 256 else w, 0 if h >= 256 else h,
                               0, 0, 1, 32, len(img), offset)
        body += img
        offset += len(img)
    path.write_bytes(data + entries + body)


def main():
    rgba = render(SIZE)
    png = write_png(ASSETS / "icon.png", SIZE, rgba)
    write_ico(ASSETS / "icon.ico", png, rgba)
    print(f"Generated {ASSETS / 'icon.png'} ({SIZE}x{SIZE})")
    print(f"Generated {ASSETS / 'icon.ico'} (16/32/48/64/256)")


if __name__ == "__main__":
    main()
