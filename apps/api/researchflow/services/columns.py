"""Preserve the text of simple single-column and two-column PDF pages."""

from dataclasses import dataclass


@dataclass
class Block:
    x: float
    y: float
    width: float
    text: str


def read_columns(page) -> str:
    blocks = []
    width = float(page.mediabox.width)
    height = float(page.mediabox.height)

    def visit(text, cm, tm, font, size):
        if text.strip():
            x = tm[4] * cm[0] + tm[5] * cm[2] + cm[4]
            y = tm[4] * cm[1] + tm[5] * cm[3] + cm[5]
            longest = max(len(line) for line in text.splitlines())
            blocks.append(Block(x, y, longest * abs(size * cm[0]) * 0.48, text.strip()))

    natural = (page.extract_text(visitor_text=visit) or "").strip()
    if not width or page.rotation or len(blocks) < 8:
        return natural

    def on_right(block):
        return 0.48 * width <= block.x < 0.7 * width

    left = [b for b in blocks if b.x < 0.30 * width and b.x + b.width < 0.57 * width]
    right = [b for b in blocks if on_right(b)]
    if min(len(left), len(right)) < 4:
        return natural
    overlap = min(max(b.y for b in group) for group in (left, right)) - max(
        min(b.y for b in group) for group in (left, right)
    )
    if overlap < height * 0.2:
        return natural
    # Keep full-width headings between column groups.
    ordered = []
    group = []

    def flush():
        ordered.extend(
            b.text for b in sorted(group, key=lambda b: (b.x >= width * 0.48, -b.y, b.x))
        )
        group.clear()

    for block in sorted(blocks, key=lambda b: (-b.y, b.x)):
        if block.x < 0.4 * width and block.x + block.width > 0.6 * width:
            flush()
            ordered.append(block.text)
        else:
            group.append(block)
    flush()
    return "\n".join(ordered)
