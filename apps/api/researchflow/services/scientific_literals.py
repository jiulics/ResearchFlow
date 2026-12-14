"""Scientific expressions kept intact while adjacent prose remains translatable."""

import re

# Horizontal spaces only. An optional unit must never consume a paragraph break.
SPACE = r"[ \t\u00a0\u2009\u202f]*+"
SIGN = r"[+−-]?"
DECIMAL = r"(?:\d++(?:[.．]\d++)?|(?<![A-Za-z])[.．]\d++)"
SUPER = r"[⁺⁻]?[⁰¹²³⁴⁵⁶⁷⁸⁹]++"
INDEX = rf"(?:{SIGN}\d++|\{{{SIGN}\d++\}})"
SUB = rf"(?:[₊₋]?[₀₁₂₃₄₅₆₇₈₉]++|_{INDEX})"
POWER = rf"(?:{SUPER}|\^{INDEX})"
EXPONENT = rf"(?:[eE]{SIGN}\d++|{SPACE}[×·x]{SPACE}10{POWER}|{POWER})"
VALUE = rf"{SIGN}{DECIMAL}(?:{EXPONENT})?"
RANGE = rf"(?:[%％]?{SPACE}(?:±|[–−-]){SPACE}{VALUE})?"

# Prefixes and unit symbols are case-sensitive. Reject partial units in words like
# "models" or "standard" while allowing adjacent CJK prose and compound dimensions.
# Stop at femto: the atto prefix would swallow "as" in "use 2 as a baseline".
PREFIX = r"(?:da|[EPTGMkhdcmµμunpf])?"
SYMBOL = r"(?:Hz|Pa|Wb|mol|cd|lm|lx|rad|sr|Gy|Sv|Bq|eV|bit|bps|FLOPS?|[mgsAKWVFCHJNSTLΩB])"
UNIT = rf"(?:{PREFIX}{SYMBOL}|°[CF]|dBm?|min|fps|rpm|px|h)(?:{POWER})?"
COMPOUND = rf"{UNIT}(?:{SPACE}[/·]{SPACE}{UNIT}){{0,3}}(?![A-Za-z0-9_])"
QUANTITY = rf"{VALUE}{RANGE}(?:{SPACE}(?:[%％‰]|°(?![CF])|{COMPOUND}))?"

# Short indexed quantities and letter-digit metric codes, not all capitalized words.
SCRIPTS = rf"(?:{SUB}|{POWER})"
# Bound the chemical suffix so runs of malformed OCR symbols cannot rescan the entire line.
INDEXED = rf"(?:[a-zα-ωΑ-Ω]|(?:[A-Z][a-z]?){{1,4}}){SCRIPTS}(?:[A-Z][a-z]?{SCRIPTS}?){{0,8}}+"
CODE = rf"(?:[a-z]?[A-Z]{{1,6}}|[A-Z][a-z][A-Z]{{1,4}})@?{DECIMAL}(?:[-–:]{DECIMAL})?"
MIXED_CASE = r"(?:[a-z][A-Z]{2,4}|[A-Z][a-z][A-Z]{1,4})"
IDENTIFIER = rf"(?<![A-Za-z0-9_])(?:{INDEXED}|{CODE}|{MIXED_CASE})(?![A-Za-z0-9_])"
CITATION = r"\[\s*+\d++(?:\s*+[,;–-]\s*+\d++)*+\s*+\]"
LABEL = rf"(?:\(\d++[a-z]?\)|\d++{SPACE}\([a-zA-Z]\))"


def delimited(start: str, end: str) -> str:
    # Stop at another opener too, bounding work for malformed OCR with no closers.
    return rf"{start}(?:(?!{start}|{end}).)*+{end}"


EQUATION = delimited(r"\\begin\{(?:equation|align)\*?\}", r"\\end\{(?:equation|align)\*?\}")
DISPLAY = delimited(r"\\\[", r"\\\]")
INLINE = delimited(r"\\\(", r"\\\)")
TEX = rf"{EQUATION}|\$\$.*?\$\$|\$[^$\n]++\$|{DISPLAY}|{INLINE}"
LITERAL = re.compile(
    rf"⟦[^⟦⟧\n]++⟧|{TEX}|{CITATION}|{LABEL}|{IDENTIFIER}|{QUANTITY}",
    re.DOTALL,
)
