"""Render Crossref's sometimes incomplete JATS and MathML metadata fragments."""

import re
from html import unescape
from html.entities import html5

Stack = list[tuple[str, list[str]]]

ENTITY = re.compile(r"&(#(?:[xX][\da-fA-F]+|\d+)|[a-zA-Z][a-zA-Z0-9]+);")
# Require XML-style attributes so a comparison like "a<b and c>d" remains text.
TOKEN = re.compile(
    r"<!\[CDATA\[(?P<raw>.*?)\]\]>|<!--.*?-->|<\?.*?\?>|"
    r"<(?P<end>/?)(?P<name>[a-zA-Z][\w.:-]*)"
    r"""(?:\s+[\w.:-]+\s*=\s*(?:"[^"]*"|'[^']*'|[^\s<>]+))*\s*(?P<empty>/?)>""",
    re.DOTALL,
)
BLOCKS = {"abstract", "title", "sec", "p", "list-item", "disp-formula", "div", "paragraph"}
INLINE = {"bold", "italic", "sup", "sub", "strong", "underline", "br", "break", "inline-formula"}
MATH = {"math", "mrow", "mi", "mo", "mn", "msup", "msub", "msubsup", "mfrac", "msqrt"}
SCRIPTS = {
    "sup": str.maketrans("0123456789+-−=()ni", "⁰¹²³⁴⁵⁶⁷⁸⁹⁺⁻⁻⁼⁽⁾ⁿⁱ"),
    "sub": str.maketrans("0123456789+-−=()ni", "₀₁₂₃₄₅₆₇₈₉₊₋₋₌₍₎ₙᵢ"),
}


def _entity(match: re.Match) -> str:
    if match[1].startswith("#"):
        return unescape(match[0])
    return html5.get(match[1] + ";", match[0])


def _script(tag: str, text: str) -> str:
    table = SCRIPTS[tag]
    if all(ord(char) in table for char in text):
        return text.translate(table)
    marker = "^" if tag == "sup" else "_"
    return marker + "{" + text + "}"


def _base(term: str) -> str:
    # A compound base needs its own parentheses when a 2D formula becomes one line.
    return f"({term})" if re.search(r"[-+−±×·*/÷=]", term) else term


def _math(tag: str, args: list[str]) -> str:
    if tag == "mfrac" and len(args) == 2:
        return f"({args[0]})/({args[1]})"
    if tag == "msqrt":
        return "√(" + "".join(args) + ")"
    if tag in {"msup", "msub"} and len(args) == 2:
        return _base(args[0]) + _script(tag[1:], args[1])
    if tag == "msubsup" and len(args) == 3:
        return _base(args[0]) + _script("sub", args[1]) + _script("sup", args[2])
    return "".join(args)


def _render(tag: str, parts: list[str]) -> str:
    text = "".join(parts)
    if tag in BLOCKS:
        return "\n\n" + text.strip() + "\n\n"
    if tag in SCRIPTS:
        return _script(tag, text.strip())
    if tag in {"alternatives", "semantics"}:
        return next((part.strip() for part in parts if part.strip()), "")
    if tag in MATH:
        return _math(tag, [part.strip() for part in parts if part.strip()])
    return text


def _finish(stack: Stack) -> None:
    name, parts = stack.pop()
    stack[-1][1].append(_render(name, parts))


def _apply(stack: Stack, token: re.Match) -> None:
    if token["raw"] is not None:
        stack[-1][1].append(token["raw"])
    if not token["name"]:
        return
    tag = token["name"].lower().split(":")[-1]
    if tag in {"br", "break"}:
        stack[-1][1].append("\n")
    elif token["end"]:
        # A missing inline end tag must not consume the next paragraph.
        for index in reversed(range(1, len(stack))):
            if stack[index][0] == tag:
                while len(stack) > index:
                    _finish(stack)
                return
    elif not token["empty"]:
        stack.append((tag, []))


def _is_markup(token: re.Match, paired: set[str]) -> bool:
    if not token["name"]:
        return True
    name = token["name"].lower()
    prefix, _, tag = name.rpartition(":")
    if name in paired or prefix in {"jats", "mml", "mathml"}:
        return True
    if name == "p" and token.start() and token.string[token.start() - 1].isalnum():
        return False
    return tag in BLOCKS or tag in INLINE


def _prose(value: str) -> str:
    return re.sub(r"\s+", lambda run: "\n\n" if run[0].count("\n") > 1 else " ", value)


def readable_text(value: str | None) -> str:
    """Keep literal comparisons, unknown entities and unpaired generics such as vector<T>."""
    if not value:
        return ""
    text = ENTITY.sub(_entity, value).replace("\xa0", " ").strip()
    text = re.sub(r"</?(?:jats|mml|mathml):[\w.-]+$", "", text, flags=re.IGNORECASE)
    paired = set(re.findall(r"</([\w.:-]+)\s*>", text.lower()))
    stack: Stack = [("", [])]
    start = 0
    for token in TOKEN.finditer(text):
        if not _is_markup(token, paired):
            continue
        stack[-1][1].append(_prose(text[start : token.start()]))
        _apply(stack, token)
        start = token.end()
    if not start:
        return text
    stack[-1][1].append(_prose(text[start:]))
    while len(stack) > 1:
        _finish(stack)
    joined = re.sub(r" +", " ", "".join(stack[0][1]))
    joined = re.sub(r" *\n *", "\n", joined)
    return re.sub(r"\n{3,}", "\n\n", joined).strip()
