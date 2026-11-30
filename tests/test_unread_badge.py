import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import read_unread_badge as badge


def icon_with_badge(level):
    size = 64
    pixels = bytearray((255, 1, 1, 1) * (size * size))
    columns = 7 if level > 9 else 3
    cell = max(size // 16, 1)
    center_x = size - size * 0.3
    center_y = size * 0.3
    left = badge._rounded(center_x - columns * cell / 2)
    top = badge._rounded(center_y - 5 * cell / 2)
    digit = badge.DIGITS[min(level, 9) - 1]

    for row in range(5):
        for column in range(columns):
            if column < 3:
                ink = digit[row] >> (2 - column) & 1
            elif column == 3:
                ink = False
            else:
                ink = badge.PLUS[row] >> (6 - column) & 1
            color = (255, 255, 255, 255) if ink else (255, 247, 37, 37)
            for y in range(top + row * cell, top + (row + 1) * cell):
                for x in range(left + column * cell, left + (column + 1) * cell):
                    offset = (y * size + x) * 4
                    pixels[offset : offset + 4] = bytes(color)
    return bytes(pixels)


class DecodeBadgeTest(unittest.TestCase):
    def test_decodes_badge_digits(self):
        for count in (1, 2, 5, 9):
            with self.subTest(count=count):
                self.assertEqual(
                    badge.decode_badge(64, 64, icon_with_badge(count)),
                    str(count),
                )

    def test_decodes_zapfast_overflow_badge(self):
        self.assertEqual(
            badge.decode_badge(64, 64, icon_with_badge(10)),
            "9+",
        )

    def test_unbadged_icon_has_no_count(self):
        pixels = bytes((255, 1, 1, 1) * (64 * 64))
        self.assertEqual(badge.decode_badge(64, 64, pixels), "")

    def test_parses_status_notifier_pixmap(self):
        raw = "a(iiay) 1 1 1 4 255 1 2 3"
        self.assertEqual(badge.parse_pixmaps(raw), [(1, 1, bytes((255, 1, 2, 3)))])


if __name__ == "__main__":
    unittest.main()
