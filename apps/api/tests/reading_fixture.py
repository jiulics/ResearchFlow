"""Synthetic journal with interleaved columns, equations, image objects and mixed rotations."""

import sys
from io import BytesIO

from PIL import Image, ImageDraw, ImageFont
from pypdf import PdfReader, PdfWriter
from reportlab.lib.utils import ImageReader
from reportlab.pdfgen.canvas import Canvas

ROTATIONS = {2: 90, 3: 180, 4: 270, 5: 90, 79: 90}


def figure():
    image = Image.new("RGB", (500, 160), "white")
    draw = ImageDraw.Draw(image)
    draw.line([(5, 140), (220, 55), (425, 110), (490, 24)], fill="#1755ad", width=6)
    draw.text((36, 8), "SYNTHETIC DATA", fill="black", font=ImageFont.load_default(size=32))
    return ImageReader(image)


def columns(pdf, page, chart):
    pdf.setFont("Helvetica-Bold", 16)
    pdf.drawString(45, 735, "Synthetic two-column research and evaluation methods")
    pdf.setFont("Helvetica", 12)
    lines = [
        (680, f"Left opening P{page}", f"Right opening P{page}"),
        (620, "Folded validation", "Result $E=mc^2$ (3)."),
        (605, f"split P{page}", ""),
        (520, f"Left final P{page}", f"Right final P{page}"),
    ]
    for y, left, right in lines:
        pdf.drawString(45, y, left)
        if right:
            pdf.drawString(320, y, right)
    pdf.drawImage(chart, 50, 250, width=480, height=150)


def paper(title="Rotated journal", count=80):
    stream = BytesIO()
    pdf = Canvas(stream, pagesize=(600, 800), invariant=1)
    chart = figure()
    for page in range(1, count + 1):
        if page == 5:
            # The content matrix undoes /Rotate to display this spread upright.
            pdf.setPageSize((800, 600))
            pdf.translate(800, 0)
            pdf.rotate(90)
        else:
            pdf.setPageSize((600, 800))
        if page in ROTATIONS or page == 1:
            columns(pdf, page, chart)
        elif page == 6:
            # Large origin after cropping a spread. The visible sheet is still 600 by 800.
            pdf.translate(12000, 8000)
            pdf.drawImage(chart, 50, 560, width=500, height=160)
        else:
            pdf.drawString(45, 710, f"Journal page {page}")
            pdf.drawString(45, 630, "Folded validation")
            pdf.drawString(45, 615, f"split P{page}")
        pdf.showPage()
    pdf.save()
    writer = PdfWriter()
    writer.add_metadata({"/Title": title, "/Author": "Synthetic fixture"})
    for number, page in enumerate(PdfReader(stream).pages, start=1):
        if number in ROTATIONS:
            page.rotate(ROTATIONS[number])
        if number in (2, 3, 4, 79):
            page.cropbox.lower_left = (20, 25)
            page.cropbox.upper_right = (580, 775)
        if number == 6:
            page.mediabox.lower_left = (12000, 8000)
            page.mediabox.upper_right = (12600, 8800)
        writer.add_page(page)
    output = BytesIO()
    writer.write(output)
    return output.getvalue()


if __name__ == "__main__":
    sys.stdout.buffer.write(paper(sys.argv[1]))
