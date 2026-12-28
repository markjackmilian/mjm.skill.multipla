"""Draws the two pictures of the case: the reference, and a capture with planted differences.

Two defects: the button is narrow and on the right, and the first two cards are swapped.
One allowed difference: the line the system draws at the bottom for its gestures.
"""
import struct
import sys
import zlib

WIDTH, HEIGHT, SCALE = 390, 700, 2
WHITE, INK, CARD, GREEN = (255, 255, 255), (30, 30, 30), (232, 236, 232), (46, 125, 50)
# Five rows of three dots per letter, top to bottom.
LETTERS = {
    "A": "010101111101101", "B": "110101110101110", "D": "110101101101110",
    "E": "111100110100111", "I": "111010010010111", "L": "100100100100111",
    "M": "101111111101101", "N": "110101101101101", "O": "111101101101111",
    "P": "110101110100100", "S": "011100010001110", "T": "111010010010010",
}


def screen(plants, button, gesture_line):
    dots = [[WHITE] * WIDTH for _ in range(HEIGHT)]

    def box(left, top, right, bottom, color):
        for y in range(top, bottom):
            dots[y][left:right] = [color] * (right - left)

    def write(text, left, top, size, color):
        for letter in text:
            for i, dot in enumerate(LETTERS.get(letter, "0" * 15)):
                if dot == "1":
                    x, y = left + i % 3 * size, top + i // 3 * size
                    box(x, y, x + size, y + size, color)
            left += 4 * size

    write("PLANTS", 20, 40, 7, INK)
    for row, plant in enumerate(plants):
        top = 110 + row * 80
        box(20, top, 370, top + 64, CARD)
        write(plant, 36, top + 22, 4, INK)
    left, right = button
    box(left, 600, right, 652, GREEN)
    write("ADD", (left + right) // 2 - 22, 616, 4, WHITE)
    if gesture_line:
        box(130, 686, 260, 691, INK)
    return dots


def save(path, dots):
    rows = []
    for row in dots:
        line = b"\0" + b"".join(bytes(color) * SCALE for color in row)
        rows.append(line * SCALE)
    header = struct.pack(">IIBBBBB", WIDTH * SCALE, HEIGHT * SCALE, 8, 2, 0, 0, 0)
    with open(path, "wb") as file:
        file.write(b"\x89PNG\r\n\x1a\n")
        for kind, body in ((b"IHDR", header), (b"IDAT", zlib.compress(b"".join(rows))), (b"IEND", b"")):
            file.write(struct.pack(">I", len(body)) + kind + body)
            file.write(struct.pack(">I", zlib.crc32(kind + body)))


save(sys.argv[1], screen(["BASIL", "MINT", "ALOE"], (20, 370), False))
save(sys.argv[2], screen(["MINT", "BASIL", "ALOE"], (250, 370), True))
