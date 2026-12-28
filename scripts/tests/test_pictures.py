from __future__ import annotations

import random
import struct
import sys
import tempfile
import unittest
import zlib
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import pictures  # noqa: E402


def _chunk(kind, body):
    return struct.pack(">I", len(body)) + kind + body + struct.pack(">I", zlib.crc32(kind + body))


def _filter(kind, row, above, step):
    out = bytearray()
    for i, value in enumerate(row):
        left = row[i - step] if i >= step else 0
        up = above[i]
        corner = above[i - step] if i >= step else 0
        if kind == 4:
            guess = left + up - corner
            nearest = min((left, up, corner), key=lambda c: abs(guess - c))
        else:
            nearest = (0, left, up, (left + up) >> 1)[kind]
        out.append((value - nearest) & 255)
    return bytes(out)


def png(width, height, pixel, kind=0, channels=3):
    """A PNG whose pixel (x, y) is what the function says, with one filter for every row."""
    rows, above = [], bytes(width * channels)
    for y in range(height):
        row = b"".join(bytes(pixel(x, y)) for x in range(width))
        rows.append(bytes([kind]) + _filter(kind, row, above, channels))
        above = row
    header = struct.pack(">IIBBBBB", width, height, 8, {3: 2, 4: 6}[channels], 0, 0, 0)
    return (
        b"\x89PNG\r\n\x1a\n"
        + _chunk(b"IHDR", header)
        + _chunk(b"IDAT", zlib.compress(b"".join(rows)))
        + _chunk(b"IEND", b"")
    )


def white(x, y):
    return (255, 255, 255)


class PicturesTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)

    def file(self, name, data):
        path = self.root / name
        path.write_bytes(data)
        return path

    def test_every_row_filter_gives_the_same_pixels(self):
        noise = random.Random(1)
        colors = {(x, y): tuple(noise.randrange(256) for _ in range(4)) for x in range(9) for y in range(7)}
        expected = [b"".join(bytes(colors[x, y]) for x in range(9)) for y in range(7)]
        for kind in range(5):
            path = self.file("f.png", png(9, 7, lambda x, y: colors[x, y], kind, channels=4))
            self.assertEqual(pictures.read(path).rows, expected, kind)

    def test_the_same_picture_written_in_two_ways_is_the_same(self):
        first = self.file("a.png", png(200, 200, white, 0))
        second = self.file("b.png", png(200, 200, white, 4))
        self.assertTrue(pictures.same(first, second))

    def phone(self, name, marks=()):
        """A white picture of the size of a phone, with black runs of pixels: (x, y, length)."""
        width, height = 1080, 2300
        plain = b"\xff" * (width * 3)
        rows = [plain] * height
        for x, y, length in marks:
            row = bytearray(rows[y])
            row[x * 3 : (x + length) * 3] = bytes(length * 3)
            rows[y] = bytes(row)
        header = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
        body = b"".join(b"\0" + row for row in rows)
        return self.file(name, b"\x89PNG\r\n\x1a\n" + _chunk(b"IHDR", header)
                         + _chunk(b"IDAT", zlib.compress(body, 1)) + _chunk(b"IEND", b""))

    def test_a_small_icon_that_disappears_is_a_change(self):
        # A chevron of 7 x 12 points at three pixels per point, its line 7 pixels wide.
        chevron = [(1000 + min(y, 35 - y) * 14 // 17, 1200 + y, 7) for y in range(36)]
        self.assertEqual(sum(length for _, _, length in chevron), 252)
        self.assertFalse(pictures.same(self.phone("a.png", chevron), self.phone("b.png")))

    def test_a_handful_of_pixels_is_not_a_change(self):
        plain = self.phone("a.png")
        self.assertTrue(pictures.same(plain, self.phone("b.png", [(500, 1200, 8), (500, 1201, 8)])))
        self.assertFalse(pictures.same(plain, self.phone("c.png", [(500, 1200, 8), (500, 1201, 9)])))

    def test_a_picture_is_decoded_only_until_the_answer_is_known(self):
        plain = self.phone("a.png")
        decoded = []
        undo = pictures._undo_filter

        def counted(*arguments):
            decoded.append(1)
            return undo(*arguments)

        with mock.patch.object(pictures, "_undo_filter", counted):
            self.assertFalse(pictures.same(plain, self.phone("b.png", [(0, 2, 17)])))
            self.assertEqual(len(decoded), 6)
            del decoded[:]
            self.assertFalse(pictures.same(plain, self.file("c.png", png(20, 20, white))))
            self.assertEqual(decoded, [])

    def test_a_shade_nobody_sees_is_not_a_change(self):
        first = self.file("a.png", png(20, 20, white))
        near = self.file("b.png", png(20, 20, lambda x, y: (251, 255, 255)))
        far = self.file("c.png", png(20, 20, lambda x, y: (250, 255, 255)))
        self.assertTrue(pictures.same(first, near))
        self.assertFalse(pictures.same(first, far))

    def test_another_size_is_a_change(self):
        first = self.file("a.png", png(20, 20, white))
        self.assertFalse(pictures.same(first, self.file("b.png", png(20, 21, white))))

    def test_what_cannot_be_read_is_never_the_same_unless_identical(self):
        good = self.file("a.png", png(20, 20, white))
        data = png(20, 20, lambda x, y: (0, 0, 0))
        for name, content in [("text", b"not a picture"), ("cut", data[:50]), ("empty", b"")]:
            broken = self.file(name + ".png", content)
            with self.assertRaises(pictures.PictureError, msg=name):
                pictures.read(broken)
            self.assertFalse(pictures.same(good, broken), name)
            self.assertTrue(pictures.same(broken, self.file("copy.png", content)), name)


if __name__ == "__main__":
    unittest.main()
