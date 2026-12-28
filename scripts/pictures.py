"""Tells whether two pictures of the same screen show the same thing.

Only for two captures of one platform on one device: they are drawn by the same code,
so what changed on the screen is what changed in the picture. A capture and a picture
of another app differ everywhere, and are for a person to compare.

PNG only, with the standard library only.
"""
from __future__ import annotations

import struct
import zlib
from pathlib import Path
from typing import Iterator, List, NamedTuple

# How far a color may move, out of 255, before a pixel counts as different.
COLOR_STEP = 4
# How many different pixels two pictures of the same thing may have. A repeated run gives
# the same file byte for byte, so this only forgives a stray pixel. Even the smallest icon
# is more, and so is a text cursor: a capture that shows one can ask for approval again.
TOLERANCE = 16

_CHANNELS = {0: 1, 2: 3, 4: 2, 6: 4}


class PictureError(Exception):
    """The file is not a PNG this module can read."""


class Picture(NamedTuple):
    width: int
    height: int
    channels: int
    # One row of samples per line, one byte per sample.
    rows: List[bytes]


class Packed(NamedTuple):
    """A picture whose header is read and whose rows are not decoded yet."""

    path: Path
    width: int
    height: int
    channels: int
    depth: int
    data: bytes


def _undo_filter(kind: int, row: bytearray, above: bytes, step: int) -> bytearray:
    size = len(row)
    if kind == 0:
        return row
    if kind == 1:
        for channel in range(step):
            left = 0
            for i in range(channel, size, step):
                left = row[i] = (row[i] + left) & 255
        return row
    if kind == 2:
        return bytearray([(value + up) & 255 for value, up in zip(row, above)])
    if kind == 3:
        for i in range(size):
            left = row[i - step] if i >= step else 0
            row[i] = (row[i] + ((left + above[i]) >> 1)) & 255
        return row
    if kind == 4:
        for i in range(size):
            left = row[i - step] if i >= step else 0
            corner = above[i - step] if i >= step else 0
            up = above[i]
            guess = left + up - corner
            to_left, to_up, to_corner = abs(guess - left), abs(guess - up), abs(guess - corner)
            if to_left <= to_up and to_left <= to_corner:
                nearest = left
            elif to_up <= to_corner:
                nearest = up
            else:
                nearest = corner
            row[i] = (row[i] + nearest) & 255
        return row
    raise PictureError("unknown row filter %d" % kind)


def unpack(path: Path) -> Packed:
    data = path.read_bytes()
    if data[:8] != b"\x89PNG\r\n\x1a\n":
        raise PictureError("%s is not a PNG image" % path)
    try:
        header = None
        packed = []
        position = 8
        while position < len(data):
            size, kind = struct.unpack(">I4s", data[position : position + 8])
            body = data[position + 8 : position + 8 + size]
            position += 12 + size
            if kind == b"IHDR":
                header = struct.unpack(">IIBBBBB", body)
            elif kind == b"IDAT":
                packed.append(body)
    except struct.error as error:
        raise PictureError("%s cannot be read: %s" % (path, error))
    if header is None:
        raise PictureError("%s has no header" % path)
    width, height, depth, color, _, _, interlaced = header
    if color not in _CHANNELS or depth not in (8, 16) or interlaced:
        raise PictureError("%s is a kind of PNG that is not supported" % path)
    return Packed(path, width, height, _CHANNELS[color], depth, b"".join(packed))


def decode(packed: Packed) -> Iterator[bytes]:
    """The rows from the top, each decoded only when it is asked for: that is the slow part."""
    step = packed.channels * packed.depth // 8
    stride = packed.width * step
    try:
        raw = zlib.decompress(packed.data)
    except zlib.error as error:
        raise PictureError("%s cannot be read: %s" % (packed.path, error))
    if len(raw) != packed.height * (stride + 1):
        raise PictureError("%s is incomplete" % packed.path)
    above = bytes(stride)
    for start in range(0, len(raw), stride + 1):
        row = _undo_filter(raw[start], bytearray(raw[start + 1 : start + 1 + stride]), above, step)
        above = bytes(row)
        # With 16 bits per sample the first byte of each two is enough.
        yield above[::2] if packed.depth == 16 else above


def read(path: Path) -> Picture:
    packed = unpack(path)
    return Picture(packed.width, packed.height, packed.channels, list(decode(packed)))


def same(first: Path, second: Path) -> bool:
    """Whether two captures show the same thing. When one cannot be read, they do not."""
    if first.read_bytes() == second.read_bytes():
        return True
    try:
        a, b = unpack(first), unpack(second)
        if (a.width, a.height, a.channels) != (b.width, b.height, b.channels):
            return False
        different = 0
        for row, other in zip(decode(a), decode(b)):
            if row == other:
                continue
            moved = [abs(value - against) > COLOR_STEP for value, against in zip(row, other)]
            different += sum(
                any(moved[i : i + a.channels]) for i in range(0, len(moved), a.channels)
            )
            if different > TOLERANCE:
                return False
    except PictureError:
        return False
    return True
