"""Synthetic proceedings. «…» marks protected spans independently of the runtime parser."""

import re
from dataclasses import dataclass
from io import BytesIO
from pathlib import Path

from matplotlib import get_data_path
from PIL import Image
from reportlab.lib.utils import ImageReader
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen.canvas import Canvas

TITLE = "Synthetic proceedings"
FONT = "ResearchFlowSyntheticSource"


@dataclass(frozen=True)
class Passage:
    column: str
    y: int
    marked: str
    size: int = 10
    centered: bool = False

    @property
    def lines(self):
        return self.marked.replace("«", "").replace("»", "").splitlines()

    @property
    def original(self):
        return " ".join(self.lines)

    @property
    def prompt(self):
        indices = iter(range(1, self.marked.count("«") + 1))
        return re.sub(r"«[^»]+»", lambda _: f"⟦{next(indices)}⟧", self.marked.replace("\n", " "))


ALGORITHMS = (
    Passage("body", 746, "Learning curves and uncertainty under cross validation", 14),
    Passage("left", 700, "The «mAP50-95» score was «93.5 ± 0.4%»\non the test data «[1, 3–5]»."),
    Passage("left", 632, "The «F1» score follows «$F_1=2pr/(p+r)$» «(3)»."),
    Passage("left", 580, "Fig. «2(a)» shows the validation split."),
    Passage("right", 700, "Inference took «12.5 ms» per image\non the held-out dataset."),
    Passage("right", 632, "We report «R²» and «IoU» alongside «F1»."),
    Passage("right", 580, "Training used «4» folds as in «[12]»."),
)


def layer(n):
    return f"Layer «{n}» was held at «25 °C» for «2 h» to retain the same surface area before measurement."


MATERIALS = (
    Passage("body", 746, "Diffusion in layered materials", 14),
    Passage(
        "body", 704, "For «CO₂» and «H₂O», the concentration reached «1.2 × 10⁻³ mol/L» «[6, 8–9]»."
    ),
    Passage(
        "body", 670, r"The relation «$D=\frac{x^2}{2t}$» gives the diffusion coefficient «(12a)»."
    ),
    Passage("body", 638, "\n".join(layer(i) for i in range(1, 43))),
    Passage("body", 112, "Table «3(b)» reports a thickness of «0.25 µm» for the outer layer."),
)

SIGNALS = (
    Passage("body", 746, "Channel estimates in the frequency and time domains", 14),
    Passage("left", 700, "We sampled at «4.8 GHz» for «5 ms»."),
    Passage("left", 634, "The input spans «2.4–5.0 GHz» «[13]»."),
    Passage("right", 700, "Power dropped by «−3.2 dB» in the passband."),
    Passage("right", 634, "The error was «−2.4e−5» at «+3.3 V»."),
    Passage("body", 464, "Fig. «7(b)»", centered=True),
    Passage("left", 400, "A low-pass filter removes aliasing."),
    Passage("left", 330, r"Apply «\(y[n]=x[n]-x[n-1]\)» to each trace."),
    Passage("right", 400, "Motion was controlled at «10 m/s»."),
    Passage("right", 330, "Acceleration reached «9.81 m/s²» «[14–16]»."),
)

PAGES = (ALGORITHMS, MATERIALS, SIGNALS)


def draw_text(pdf, passages):
    lines = []
    for block in passages:
        for index, text in enumerate(block.lines):
            width = pdfmetrics.stringWidth(text, FONT, block.size)
            assert width < (515 if block.column == "body" else 241), text
            x = 318 if block.column == "right" else 42
            if block.centered:
                x = (600 - width) / 2
            lines.append((block.y - index * 12, x, block.size, text))
    # Write the right column first at each baseline so stream order is not reading order.
    for y, x, size, text in sorted(lines, reverse=True):
        pdf.setFont(FONT, size)
        pdf.drawString(x, y, text)


def draw_figure(pdf, number):
    y = 485 if number == 3 else 36
    pdf.setStrokeColorRGB(0.14, 0.34, 0.5)
    pdf.rect(42, y, 516, 55)
    pdf.bezier(52, y + 8, 119, y + 82, 240, y - 25, 436, y + 42)
    image = Image.new("RGB", (24, 12))
    image.putdata([(x * 10, row * 20, number * 60) for row in range(12) for x in range(24)])
    pdf.drawImage(ImageReader(image), 452, y + 5, width=90, height=45)


def paper():
    if FONT not in pdfmetrics.getRegisteredFontNames():
        path = Path(get_data_path()) / "fonts/ttf/DejaVuSans.ttf"
        pdfmetrics.registerFont(TTFont(FONT, str(path)))
    stream = BytesIO()
    pdf = Canvas(stream, pagesize=(600, 800), invariant=1)
    pdf.setTitle(TITLE)
    for number, passages in enumerate(PAGES, 1):
        draw_text(pdf, passages)
        draw_figure(pdf, number)
        pdf.showPage()
    pdf.save()
    return stream.getvalue()
