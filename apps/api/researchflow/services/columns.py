"""Arrange horizontal text runs and keep line boxes for locating a passage in PDF.js."""

from dataclasses import dataclass


@dataclass
class Block:
    x: float
    y: float
    size: float
    width: float
    text: str
    column: str = "body"


def extract(page):
    blocks = []
    box = page.cropbox

    def visit(text, cm, tm, font, size):
        if not text.strip():
            return
        x = tm[4] * cm[0] + tm[5] * cm[2] + cm[4] - float(box.left)
        y = tm[4] * cm[1] + tm[5] * cm[3] + cm[5] - float(box.bottom)
        scale = abs(size * cm[0])
        for i, line in enumerate(text.strip().splitlines()):
            if line.strip():
                width = sum(0.49 if ord(c) < 256 else 1 for c in line) * scale
                blocks.append(Block(x, y - i * scale * 1.2, scale, width, line.strip()))

    natural = (page.extract_text(visitor_text=visit) or "").strip()
    if page.rotation or not box.width or not box.height:
        return natural, []
    return natural, blocks


def two_columns(blocks, width, height):
    left = [b for b in blocks if b.x < width * 0.3 and b.x + b.width < width * 0.56]
    right = [b for b in blocks if width * 0.48 <= b.x < width * 0.67]
    if min(len(left), len(right)) < 2:
        return False
    overlap = min(max(b.y for b in group) for group in (left, right)) - max(
        min(b.y for b in group) for group in (left, right)
    )
    return overlap >= height * 0.055


def ordered_blocks(blocks, width):
    # A spanning heading ends the previous pair of columns.
    ordered = []
    group = []

    def flush():
        ordered.extend(sorted(group, key=lambda b: (b.column, -b.y, b.x)))
        group.clear()

    for b in sorted(blocks, key=lambda x: (-x.y, x.x)):
        if b.x < 0.45 * width and b.x + b.width > 0.58 * width:
            flush()
            ordered.append(b)
        else:
            b.column = "right" if b.x >= 0.48 * width else "left"
            group.append(b)
    flush()
    return ordered


def read_columns(page) -> str:
    natural, blocks = extract(page)
    width = float(page.cropbox.width)
    if not two_columns(blocks, width, float(page.cropbox.height)):
        return natural
    return "\n".join(b.text for b in ordered_blocks(blocks, width))
