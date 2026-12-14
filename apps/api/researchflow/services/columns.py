"""Order runs on the writing plane, then map their rectangles to the rotated PDF view."""

from collections import Counter
from dataclasses import dataclass
from math import atan2, degrees, hypot

from reportlab.pdfbase.pdfmetrics import standardFonts, stringWidth


@dataclass
class Block:
    x: float
    y: float
    size: float
    width: float
    text: str
    angle: int
    column: str = "body"


@dataclass
class TextPage:
    natural: str
    blocks: list[Block]
    width: float
    height: float
    rotation: int
    direction: int

    def rectangle(self, block: Block) -> list[list[float]]:
        if block.angle != self.direction:
            return []
        left = max(0, block.x / self.width)
        right = min(1, (block.x + block.width) / self.width)
        top = max(0, 1 - (block.y + 0.86 * block.size) / self.height)
        bottom = min(1, 1 - (block.y - 0.29 * block.size) / self.height)
        if right <= left or bottom <= top:
            return []
        # Fractions use the same top-left origin as PDF.js, including the crop offset.
        for _ in range(self.rotation // 90):
            left, top, right, bottom = 1 - bottom, left, 1 - top, right
        return [[left, top, right - left, bottom - top]]


def advance(line: str, font, size: float) -> float:
    name = str((font or {}).get("/BaseFont", "")).split("+")[-1].lstrip("/")
    if name in standardFonts:
        return stringWidth(line, name, size)
    return sum(0.49 if ord(char) < 256 else 1 for char in line) * size


def extract(page) -> TextPage:
    blocks = []
    box = page.cropbox
    weights = Counter()

    def visit(text, cm, tm, font, size):
        if not text.strip():
            return
        # Multiply the text matrix by the content matrix before considering /Rotate.
        a, b = tm[0] * cm[0] + tm[1] * cm[2], tm[0] * cm[1] + tm[1] * cm[3]
        c, d = tm[2] * cm[0] + tm[3] * cm[2], tm[2] * cm[1] + tm[3] * cm[3]
        x = tm[4] * cm[0] + tm[5] * cm[2] + cm[4] - float(box.left)
        y = tm[4] * cm[1] + tm[5] * cm[3] + cm[5] - float(box.bottom)
        angle = round(degrees(atan2(b, a))) % 360
        weights[angle] += len(text.strip())
        for i, raw in enumerate(text.strip().splitlines()):
            if line := raw.strip():
                width = advance(line, font, abs(size) * hypot(a, b))
                offset = i * abs(size) * 1.2
                blocks.append(
                    Block(
                        x - offset * c, y - offset * d, abs(size) * hypot(c, d), width, line, angle
                    )
                )

    natural = (page.extract_text(visitor_text=visit) or "").strip()
    width, height = float(box.width), float(box.height)
    direction = max(weights, key=weights.get) if weights else 0
    rotation = (page.rotation - direction) % 360
    if not width or not height or direction % 90 or rotation % 90:
        return TextPage(natural, [], width, height, 0, 0)
    for _ in range(direction // 90):
        for block in blocks:
            block.x, block.y = block.y, width - block.x
        width, height = height, width
    return TextPage(natural, blocks, width, height, rotation, direction)


def two_columns(blocks, width, height):
    left = [b for b in blocks if b.x < width * 0.3 and b.x + b.width < width * 0.56]
    right = [b for b in blocks if width * 0.48 <= b.x < width * 0.67]
    if min(len(left), len(right)) < 2:
        return False
    overlap = min(max(b.y for b in group) for group in (left, right)) - max(
        min(b.y for b in group) for group in (left, right)
    )
    return overlap >= height * 0.055


def spans_columns(block: Block, width: float) -> bool:
    left, right = block.x / width, (block.x + block.width) / width
    if left < 0.45 and right > 0.58:
        return True
    # A short, centered caption can separate two pairs of columns. A caption
    # aligned to either edge of the gutter should remain with its own column.
    return left < 0.48 and right > 0.52 and abs((left + right) / 2 - 0.5) < 0.02


def ordered_blocks(blocks, width):
    # A spanning heading ends the previous pair of columns.
    ordered = []
    group = []

    def flush():
        ordered.extend(sorted(group, key=lambda b: (b.column, -b.y, b.x)))
        group.clear()

    for b in sorted(blocks, key=lambda x: (-x.y, x.x)):
        if spans_columns(b, width):
            flush()
            ordered.append(b)
        else:
            b.column = "right" if b.x >= 0.48 * width else "left"
            group.append(b)
    flush()
    return ordered


def read_columns(page) -> str:
    view = extract(page)
    if not two_columns(view.blocks, view.width, view.height):
        return view.natural
    return "\n".join(b.text for b in ordered_blocks(view.blocks, view.width))
