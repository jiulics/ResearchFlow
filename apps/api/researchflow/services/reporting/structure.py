"""Turn local Markdown into blocks without evaluating HTML, fetching URLs or altering evidence."""

from collections.abc import Iterator
from dataclasses import dataclass
from typing import NamedTuple

from markdown_it import MarkdownIt
from markdown_it.tree import SyntaxTreeNode as Node

from ..figures import MARK


class Span(NamedTuple):
    text: str
    marks: frozenset[str] = frozenset()


class Cell(NamedTuple):
    spans: list[Span]
    align: str


@dataclass(slots=True)
class Block:
    kind: str
    spans: tuple[Span, ...] = ()
    level: int = 0
    prefix: str = ""
    rows: tuple[list[Cell], ...] = ()
    image: int = 0


def tex(state, silent: bool) -> bool:
    """Keep the original TeX editable, including pipes, underscores and backslashes."""
    if state.src[state.pos] != "$":
        return False
    start = state.pos
    delimiter = "$$" if state.src.startswith("$$", start) else "$"
    stop = state.src.find(delimiter, start + len(delimiter), state.posMax)
    if stop <= start + len(delimiter):
        return False
    state.pos = stop + len(delimiter)
    if not silent:
        state.push("math", "math", 0).content = state.src[start : state.pos]
    return True


def parse(text: str) -> Node:
    reader = MarkdownIt("commonmark", {"html": False}).enable(["table", "strikethrough"])
    reader.inline.ruler.before("escape", "math", tex)
    return Node(reader.parse(text))


def inline(node: Node, marks: frozenset[str] = frozenset()) -> Iterator[Span]:
    match node.type:
        case "softbreak" | "hardbreak":
            yield Span("\n", marks)
        case "image":
            yield Span(node.content or "图片", marks)
        case "code_inline" | "math" | "text":
            if node.content:
                yield Span(node.content, marks | {node.type})
        case "link":
            label = list(inline_children(node, marks | {"link"}))
            yield from label
            href = str(node.attrs["href"])
            if href != "".join(item.text for item in label):
                yield Span(" (" + href + ")", marks | {"link"})
        case _:
            yield from inline_children(node, marks | {node.type})


def inline_children(node: Node, marks: frozenset[str]) -> Iterator[Span]:
    for child in node.children:
        yield from inline(child, marks)


def table_rows(table: Node) -> Iterator[list[Cell]]:
    for group in table.children:
        for row in group.children:
            yield [
                Cell(list(inline(cell)), str(cell.attrs.get("style", "")).split(":")[-1])
                for cell in row.children
            ]


def paragraph(node: Node, quote: bool) -> Iterator[Block]:
    if image := local_image(node):
        yield Block("image", (Span(image[0]),), image=image[1])
    else:
        yield Block("quote" if quote else "paragraph", tuple(inline(node)))


def local_image(node: Node) -> tuple[str, int] | None:
    """Only a standalone editor image is an attachment, matching the workbench preview."""
    if node.type == "paragraph" and (match := MARK.fullmatch(node.children[0].content.strip())):
        if len(match[2]) <= 18 and int(match[2]) > 0:
            return match[1], int(match[2])
    return None


def images(body: str) -> Iterator[tuple[int, int]]:
    if "rf-image:" not in body:
        return
    for node in parse(body).children:
        if image := local_image(node):
            yield node.map[0], image[1]


def blocks(parent: Node, quote: bool = False) -> Iterator[Block]:
    for node in parent.children:
        match node.type:
            case "table":
                yield Block("table", rows=tuple(table_rows(node)))
            case "heading":
                yield Block("heading", tuple(inline(node)), int(node.tag[1]))
            case "paragraph":
                yield from paragraph(node, quote)
            case "blockquote":
                yield from blocks(node, True)
            case "ordered_list" | "bullet_list":
                yield from list_items(node)
            case "code_block" | "fence":
                yield Block("code", (Span(node.content.removesuffix("\n")),))
            case "hr":
                yield Block("rule")


def list_items(node: Node) -> Iterator[Block]:
    start = int(node.attrs.get("start", 1))
    for number, item in enumerate(node.children, start):
        for index, block in enumerate(blocks(item)):
            if index == 0:
                block.prefix = f"{number}. " if node.type == "ordered_list" else "● "
            block.level += 1
            yield block


def layout(body: str, refs: list[str]) -> Iterator[Block]:
    yield from blocks(parse(body))
    if refs:
        yield Block("references", (Span("引用来源"),), 2)
        for item in refs:
            yield Block("source", (Span(item),))


def embed_markdown(body: str) -> str:
    """Embed real figures only. Examples inside fenced or inline code remain literal."""
    from ..figures import embed

    lines = body.splitlines(keepends=True)
    for index, _ in images(body):
        lines[index] = embed(lines[index])
    return "".join(lines)
