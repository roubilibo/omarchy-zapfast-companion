#!/usr/bin/env python3
"""Read the unread badge ZapFast draws into its StatusNotifierItem icon."""

import json
import math
import re
import subprocess
import sys


STATUS_ITEM_PREFIX = "org.kde.StatusNotifierItem-"
BADGE_RED = (247, 37, 37)
DIGITS = (
    (0b010, 0b110, 0b010, 0b010, 0b111),
    (0b111, 0b001, 0b111, 0b100, 0b111),
    (0b111, 0b001, 0b011, 0b001, 0b111),
    (0b101, 0b101, 0b111, 0b001, 0b001),
    (0b111, 0b100, 0b111, 0b001, 0b111),
    (0b111, 0b100, 0b111, 0b101, 0b111),
    (0b111, 0b001, 0b010, 0b010, 0b010),
    (0b111, 0b101, 0b111, 0b101, 0b111),
    (0b111, 0b101, 0b111, 0b001, 0b111),
)
PLUS = (0b000, 0b010, 0b111, 0b010, 0b000)


def run_busctl(*args):
    return subprocess.run(
        ["busctl", "--user", *args],
        check=True,
        capture_output=True,
        text=True,
        timeout=1.5,
    ).stdout.strip()


def zapfast_service():
    for line in run_busctl("list", "--no-pager", "--no-legend").splitlines():
        service = line.split(maxsplit=1)[0] if line.split() else ""
        if not re.fullmatch(r"org\.kde\.StatusNotifierItem-[A-Za-z0-9_.-]+", service):
            continue
        try:
            value = run_busctl(
                "get-property",
                service,
                "/StatusNotifierItem",
                "org.kde.StatusNotifierItem",
                "Id",
            )
            signature, encoded_id = value.split(maxsplit=1)
            if signature == "s" and json.loads(encoded_id) == "zapfast":
                return service
        except (subprocess.SubprocessError, ValueError, json.JSONDecodeError):
            continue
    return None


def parse_pixmaps(value):
    tokens = value.split()
    if not tokens or tokens[0] != "a(iiay)":
        return []
    try:
        numbers = [int(token) for token in tokens[1:]]
        count = numbers[0]
        offset = 1
        pixmaps = []
        if count > 8:
            return []
        for _ in range(count):
            width, height, byte_count = numbers[offset : offset + 3]
            offset += 3
            if (
                width < 1
                or height < 1
                or width > 512
                or height > 512
                or byte_count != width * height * 4
                or offset + byte_count > len(numbers)
            ):
                return []
            pixels = bytes(numbers[offset : offset + byte_count])
            offset += byte_count
            pixmaps.append((width, height, pixels))
        return pixmaps if offset == len(numbers) else []
    except (IndexError, ValueError):
        return []


def _rounded(value):
    # Rust's f32::round for the positive coordinates used by the badge.
    return math.floor(value + 0.5)


def _cell_color(width, pixels, x, y, cell):
    # Sample the center of each source glyph cell, away from anti-aliased edges.
    px = x + cell // 2
    py = y + cell // 2
    offset = (py * width + px) * 4
    return tuple(pixels[offset : offset + 4])


def _is_ink(color):
    alpha, red, green, blue = color
    return alpha > 240 and red > 235 and green > 235 and blue > 235


def _is_badge_background(color):
    alpha, red, green, blue = color
    return alpha > 240 and (red, green, blue) == BADGE_RED


def _matches_glyph(width, height, pixels, digit, plus=False):
    size = min(width, height)
    cell = max(size // 16, 1)
    columns = 7 if plus else 3
    center_x = size - size * 0.3
    center_y = size * 0.3
    left = _rounded(center_x - columns * cell / 2)
    top = _rounded(center_y - 5 * cell / 2)

    for row in range(5):
        for column in range(columns):
            if column < 3:
                ink = digit[row] >> (2 - column) & 1
            elif column == 3:
                ink = False
            else:
                ink = PLUS[row] >> (6 - column) & 1

            color = _cell_color(width, pixels, left + column * cell, top + row * cell, cell)
            if ink and not _is_ink(color):
                return False
            if not ink and not _is_badge_background(color):
                return False
    return True


def decode_badge(width, height, pixels):
    if width != height or width < 16 or len(pixels) != width * height * 4:
        return ""
    for number, digit in enumerate(DIGITS, start=1):
        if _matches_glyph(width, height, pixels, digit):
            return str(number)
    if _matches_glyph(width, height, pixels, DIGITS[-1], plus=True):
        return "9+"
    return ""


def read_status():
    service = zapfast_service()
    if not service:
        return {"running": False, "badge": ""}
    value = run_busctl(
        "get-property",
        service,
        "/StatusNotifierItem",
        "org.kde.StatusNotifierItem",
        "IconPixmap",
    )
    pixmaps = parse_pixmaps(value)
    for width, height, pixels in sorted(
        pixmaps, key=lambda pixmap: pixmap[0] * pixmap[1], reverse=True
    ):
        badge = decode_badge(width, height, pixels)
        if badge:
            return {"running": True, "badge": badge}
    return {"running": True, "badge": ""}


if __name__ == "__main__":
    try:
        status = read_status()
    except (OSError, subprocess.SubprocessError, ValueError):
        # A missing app, bus, or transient tray update simply hides the badge.
        status = {"running": False, "badge": ""}
    sys.stdout.write(json.dumps(status, separators=(",", ":")))
