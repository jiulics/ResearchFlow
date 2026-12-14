"""Draw the example paper from the same CSV columns used by the workbench."""

from hashlib import sha256
from io import BytesIO

from pypdf import PdfReader
from reportlab.lib.colors import HexColor
from reportlab.lib.utils import simpleSplit
from reportlab.pdfgen.canvas import Canvas

from ..library.files import Document
from ..services.paragraphs import layout

TITLE = "Orchard Detection: An Augmentation Study"
CONDITION = "Both runs use the same validation split and training seed."
AUTHOR = "ResearchFlow"
BLUE = "#214ee1"
GREEN = "#038674"
INK = "#172b48"


def chart(canvas: Canvas, logs: dict[str, bytes]):
    canvas.setLineWidth(0.7)
    canvas.setStrokeColor(HexColor("#dae2f4"))
    for i in range(5):
        y = 210 + i * 42
        canvas.line(80, y, 556, y)
        canvas.setFont("Helvetica", 10)
        canvas.setFillColor(HexColor("#5a6f8c"))
        canvas.drawRightString(65, y - 3, f"{i * 0.2:.1f}")
    for name, color in [("Augment", BLUE), ("Baseline", GREEN)]:
        canvas.setStrokeColor(HexColor(color))
        canvas.setLineWidth(2)
        path = canvas.beginPath()
        for index, record in enumerate(logs[name].decode().splitlines()[1:]):
            epoch, value, *_ = record.split(",")
            x = 80 + 476 * (int(epoch) - 1) / 99
            y = 210 + float(value) * 210
            if index:
                path.lineTo(x, y)
            else:
                path.moveTo(x, y)
            if name == "Augment" and epoch == "74":
                canvas.setFillColor(HexColor(color))
                canvas.circle(x, y, 4, fill=1, stroke=0)
        canvas.drawPath(path)


def article(logs):
    buffer = BytesIO()
    canvas = Canvas(buffer, pagesize=(608, 770), invariant=1)
    canvas.setTitle(TITLE)
    canvas.setAuthor(AUTHOR)
    translated = {}

    def block(top, en, zh, size=15, font="Times-Roman", color=INK):
        translated[en] = zh
        canvas.setFillColor(HexColor(color))
        canvas.setFont(font, size)
        for line in simpleSplit(en, font, size, 514):
            canvas.drawString(46, 770 - top, line)
            top += size * 1.3

    block(
        47,
        "RESEARCHFLOW     /     SYNTHETIC EXAMPLE",
        "研流    /    合成示例",
        11,
        "Helvetica-Bold",
        BLUE,
    )
    canvas.setStrokeColor(HexColor("#d9e2ee"))
    canvas.line(46, 708, 560, 708)
    block(108, "Orchard Detection", "果园目标检测", 35, "Times-Bold")
    block(144, "An Augmentation Study", "一组数据增强对照实验", 23)
    block(189, "01    Experimental design", "01    实验设计", 16, "Helvetica-Bold", BLUE)
    block(
        224,
        "We compare a baseline detector with an augmented training pipeline.",
        "我们对比了基线检测器和采用数据增强的训练流程。",
    )
    block(254, CONDITION, "两次实验使用相同的验证集划分和训练种子。")
    block(
        284,
        "We track validation mAP50-95 across 100 epochs. The logs are synthetic.",
        "我们记录 100 轮训练的验证集 mAP50-95。文中的训练日志均为合成数据。",
    )
    block(330, "02    Validation curves", "02    验证曲线", 16, "Helvetica-Bold", BLUE)
    block(362, "Augment", "数据增强", 12, "Helvetica-Bold", BLUE)
    canvas.setFillColor(HexColor(GREEN))
    canvas.setFont("Helvetica-Bold", 12)
    canvas.drawString(168, 408, "Baseline")
    translated["Augment Baseline"] = "数据增强    基线"
    translated["Baseline"] = "基线"
    chart(canvas, logs)
    block(
        600,
        "Figure 1. Validation mAP50-95 by epoch. The blue dot marks epoch 74.",
        "图 1. 各轮验证集 mAP50-95。蓝色圆点标出第 74 轮。",
        14,
        "Times-Italic",
    )
    block(
        648,
        "Both curves describe one seed. Repeated trials would be needed to assess variability.",
        "两条曲线只对应一个训练种子。评估变异程度还需要重复实验。",
    )
    block(
        723,
        "RESEARCHFLOW     /     VISION     01",
        "研流    /    计算机视觉    01",
        11,
        "Helvetica-Bold",
        BLUE,
    )
    canvas.showPage()
    canvas.save()
    content = buffer.getvalue()
    doc = Document("orchard.pdf", content, sha256(content).hexdigest(), 1, TITLE, [AUTHOR])
    items = layout(PdfReader(BytesIO(content)).pages[0])["items"]
    paragraphs = [item["original"] for item in items]
    pairs = {" ".join(k.split()): v for k, v in translated.items()}
    pairs.update({f"{i * 0.2:.1f}": f"{i * 0.2:.1f}" for i in range(5)})
    target = [pairs[" ".join(text.split())] for text in paragraphs]
    return doc, paragraphs, target
