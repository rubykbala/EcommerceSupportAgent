"""Build the sample FAQ PDF from its readable Markdown source."""
from pathlib import Path
import re

from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, PageBreak
from xml.sax.saxutils import escape

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "data" / "faq" / "faq.md"
OUTPUT = ROOT / "data" / "faq" / "faq.pdf"


def main():
    """Convert the FAQ Markdown source into a formatted PDF document."""
    styles = getSampleStyleSheet()
    styles.add(ParagraphStyle(name="FaqTitle", parent=styles["Title"], textColor=colors.HexColor("#233B50"), spaceAfter=18))
    styles.add(ParagraphStyle(name="FaqH2", parent=styles["Heading2"], textColor=colors.HexColor("#336B87"), spaceBefore=13, spaceAfter=7))
    styles.add(ParagraphStyle(name="FaqH3", parent=styles["Heading3"], textColor=colors.HexColor("#233B50"), spaceBefore=8, spaceAfter=4))
    styles.add(ParagraphStyle(name="FaqBody", parent=styles["BodyText"], leading=15, spaceAfter=8))
    story = []
    for line in SOURCE.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line:
            story.append(Spacer(1, 3))
        elif line.startswith("### "):
            story.append(Paragraph(escape(line[4:]), styles["FaqH3"]))
        elif line.startswith("## "):
            if line == "## Cart and checkout":
                story.append(PageBreak())
            story.append(Paragraph(escape(line[3:]), styles["FaqH2"]))
        elif line.startswith("# "):
            story.append(Paragraph(escape(line[2:]), styles["FaqTitle"]))
        else:
            line = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", escape(line))
            story.append(Paragraph(line, styles["FaqBody"]))
    doc = SimpleDocTemplate(str(OUTPUT), pagesize=letter, rightMargin=.72 * inch, leftMargin=.72 * inch, topMargin=.7 * inch, bottomMargin=.7 * inch)
    doc.build(story)
    print(f"Created {OUTPUT}")


if __name__ == "__main__":
    main()
