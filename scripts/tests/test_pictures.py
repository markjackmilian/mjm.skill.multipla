from __future__ import annotations

import random
import struct
import sys
import tempfile
import unittest
import zlib
from pathlib import Path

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

    def test_a_cursor_is_not_a_change_and_a_word_is(self):
        first = self.file("a.png", png(200, 200, white))
        # 8 pixels of 40000 are the tolerance.
        cursor = self.file("b.png", png(200, 200, lambda x, y: (0, 0, 0) if x == 5 and y < 8 else white(x, y)))
        word = self.file("c.png", png(200, 200, lambda x, y: (0, 0, 0) if x == 5 and y < 9 else white(x, y)))
        self.assertTrue(pictures.same(first, cursor))
        self.assertFalse(pictures.same(first, word))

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
