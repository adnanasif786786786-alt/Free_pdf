"""Office, HTML and table-PDF fixtures (generated, never committed)."""

from __future__ import annotations

from pathlib import Path

RED = "#ff0000"


def make_docx(path: Path) -> Path:
    import docx

    doc = docx.Document()
    doc.add_heading("Quarterly Report", level=1)
    doc.add_paragraph("Revenue grew steadily across every region this quarter.")
    table = doc.add_table(rows=3, cols=2)
    for r, (a, b) in enumerate([("Region", "Sales"), ("North", "1200"), ("South", "950")]):
        table.cell(r, 0).text, table.cell(r, 1).text = a, b
    doc.save(str(path))
    return path


def make_xlsx(path: Path) -> Path:
    import openpyxl

    wb = openpyxl.Workbook()
    ws = wb.active
    assert ws is not None
    ws.title = "Budget"
    for row in [("Item", "Cost"), ("Paper", 12.5), ("Ink", 30)]:
        ws.append(row)
    wb.save(path)
    return path


def make_pptx(path: Path, slides: int = 2) -> Path:
    from pptx import Presentation

    deck = Presentation()
    for i in range(slides):
        slide = deck.slides.add_slide(deck.slide_layouts[1])
        slide.shapes.title.text = f"Slide title {i + 1}"
    deck.save(str(path))
    return path


def make_html(path: Path, extra: str = "") -> Path:
    # 1x1 blue PNG as a data URI so the test needs no network.
    blue = (
        "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAIAAACQd1PeAAAADElEQVR4nGNgYPgPAAEDAQAIicLsAAAAAElFTkSuQmCC"
    )
    path.write_text(
        f"""<!DOCTYPE html><html><head><style>
        body {{ font-family: sans-serif; margin: 0; }}
        .banner {{ background: {RED}; color: white; height: 150px; font-size: 40px; }}
        img {{ width: 200px; height: 200px; image-rendering: pixelated; }}
        </style></head><body>
        <div class="banner">Styled banner</div><p>Hello from HTML</p>
        <img alt="blue" src="data:image/png;base64,{blue}">{extra}
        </body></html>""",
        encoding="utf-8",
    )
    return path


def make_table_pdf(path: Path) -> Path:
    """Heading, paragraph and a ruled table (for PDF → Word / Excel)."""
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import getSampleStyleSheet
    from reportlab.platypus import Paragraph, SimpleDocTemplate, Table, TableStyle

    styles = getSampleStyleSheet()
    table = Table([["Product", "Units", "Price"], ["Apples", "1,200", "2.50"], ["Pears", "300", "3.75"]])
    table.setStyle(TableStyle([("GRID", (0, 0), (-1, -1), 1, colors.black)]))
    SimpleDocTemplate(str(path), pagesize=A4).build([
        Paragraph("Sales Summary", styles["Heading1"]),
        Paragraph("This paragraph explains the figures in the table below.", styles["BodyText"]),
        table,
    ])
    return path
