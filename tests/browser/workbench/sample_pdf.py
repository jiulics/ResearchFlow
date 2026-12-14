"""Stream a three-page synthetic paper to Playwright, including a scan without a text layer."""

import sys
from io import BytesIO

from PIL import Image, ImageDraw, ImageFont
from reportlab.lib.utils import ImageReader
from reportlab.pdfgen.canvas import Canvas


def paper(title: str, revision: str, scans: int = 1) -> bytes:
    pdf = BytesIO()
    document = Canvas(pdf, pagesize=(530, 620), invariant=1)
    document.setTitle(title)
    document.setAuthor("Synthetic Author")
    for number, heading in enumerate(("Introduction", "Evidence"), start=1):
        document.setFont("Helvetica-Bold", 26)
        document.drawString(40, 545, heading)
        document.setFont("Helvetica", 15)
        document.drawString(40, 500, f"ResearchFlow synthetic example {revision}, page {number}")
        document.showPage()
    scan = Image.new("RGB", (1060, 1240), "white")
    draw = ImageDraw.Draw(scan)
    font = ImageFont.load_default(size=60)
    for i, text in enumerate(("RESEARCH FLOW", "SYNTHETIC DATA", "SAMPLE REPORT")):
        draw.text((90, 140 + 125 * i), text, fill="black", font=font)
    for _ in range(scans):
        document.drawImage(ImageReader(scan), 0, 0, width=530, height=620)
        document.showPage()
    document.save()
    return pdf.getvalue()


if __name__ == "__main__":
    copies = int(sys.argv[3]) if len(sys.argv) == 4 else 1
    sys.stdout.buffer.write(paper(sys.argv[1], sys.argv[2], copies))
