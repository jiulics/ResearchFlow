"""Synthetic, interleaved PDF lines, a formula, a reference and a text-only second page."""

import sys
from io import BytesIO

from reportlab.pdfgen.canvas import Canvas


def paper(title="Two columns", revision="A"):
    output = BytesIO()
    pdf = Canvas(output, pagesize=(600, 800), invariant=1)
    pdf.setTitle(title)
    pdf.setFont("Helvetica-Bold", 17)
    pdf.drawString(40, 758, "ResearchFlow synthetic two-column layout and measurements")
    pdf.setFont("Helvetica", 11)
    for y, left, right in [
        (700, "Left opening for revision " + revision, "Right opening"),
        (685, "continues on the next line.", "continues here."),
        (650, "Accuracy was 93.5% [12].", "Result $E=mc^2$ (3)."),
        (555, "Final left paragraph.", "Final right paragraph."),
    ]:
        pdf.drawString(40, y, left)
        pdf.drawString(320, y, right)
    pdf.showPage()
    pdf.setFont("Helvetica", 12)
    pdf.drawString(40, 710, "Summary page " + revision)
    pdf.save()
    return output.getvalue()


if __name__ == "__main__":
    sys.stdout.buffer.write(paper(*sys.argv[1:]))
