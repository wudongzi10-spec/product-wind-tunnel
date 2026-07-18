"""Render judge-facing Markdown into polished PDF/DOCX attachments.

All inputs and outputs stay inside this repository. The renderer intentionally
uses only bundled document dependencies and Windows fonts.
"""

from __future__ import annotations

import html
import re
from pathlib import Path

from docx import Document
from docx.enum.section import WD_SECTION
from docx.enum.table import WD_CELL_VERTICAL_ALIGNMENT, WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Inches, Pt, RGBColor
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas
from reportlab.platypus import (
    Image,
    Frame,
    KeepTogether,
    NextPageTemplate,
    PageBreak,
    PageTemplate,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)


ROOT = Path(__file__).resolve().parents[1]
SUBMISSION = ROOT / "submission"
FONT_REGULAR = Path(r"C:\Windows\Fonts\msyh.ttc")
FONT_BOLD = Path(r"C:\Windows\Fonts\msyhbd.ttc")

NAVY = colors.HexColor("#102A43")
NAVY_2 = colors.HexColor("#173F5F")
BLUE = colors.HexColor("#2563EB")
CYAN = colors.HexColor("#18A6A6")
ORANGE = colors.HexColor("#F59E0B")
RED = colors.HexColor("#C2413B")
INK = colors.HexColor("#172B4D")
MUTED = colors.HexColor("#52667A")
PALE_BLUE = colors.HexColor("#EAF2FF")
PALE_CYAN = colors.HexColor("#E9F8F6")
PALE_RED = colors.HexColor("#FFF1F0")
PALE_GREY = colors.HexColor("#F4F7FA")
LINE = colors.HexColor("#D7E0EA")


def register_fonts() -> None:
    pdfmetrics.registerFont(TTFont("YaHei", str(FONT_REGULAR)))
    pdfmetrics.registerFont(TTFont("YaHei-Bold", str(FONT_BOLD)))
    pdfmetrics.registerFontFamily(
        "YaHei", normal="YaHei", bold="YaHei-Bold", italic="YaHei", boldItalic="YaHei-Bold"
    )


def pdf_styles():
    base = getSampleStyleSheet()
    styles = {
        "cover_title": ParagraphStyle(
            "cover_title", parent=base["Title"], fontName="YaHei-Bold", fontSize=30,
            leading=40, textColor=colors.white, alignment=TA_LEFT, spaceAfter=9 * mm,
            wordWrap="CJK",
        ),
        "cover_tag": ParagraphStyle(
            "cover_tag", parent=base["Heading2"], fontName="YaHei", fontSize=17,
            leading=26, textColor=colors.HexColor("#A8E6E6"), alignment=TA_LEFT,
            spaceAfter=9 * mm, wordWrap="CJK",
        ),
        "cover_body": ParagraphStyle(
            "cover_body", parent=base["BodyText"], fontName="YaHei", fontSize=11,
            leading=19, textColor=colors.white, alignment=TA_LEFT, spaceAfter=5 * mm,
            wordWrap="CJK",
        ),
        "h1": ParagraphStyle(
            "h1", parent=base["Heading1"], fontName="YaHei-Bold", fontSize=18,
            leading=25, textColor=NAVY, spaceBefore=1 * mm, spaceAfter=5 * mm,
            wordWrap="CJK", keepWithNext=True,
        ),
        "h2": ParagraphStyle(
            "h2", parent=base["Heading2"], fontName="YaHei-Bold", fontSize=12.5,
            leading=18, textColor=BLUE, spaceBefore=3 * mm, spaceAfter=2 * mm,
            wordWrap="CJK", keepWithNext=True,
        ),
        "h3": ParagraphStyle(
            "h3", parent=base["Heading3"], fontName="YaHei-Bold", fontSize=10,
            leading=15, textColor=NAVY_2, spaceBefore=2 * mm, spaceAfter=1.5 * mm,
            wordWrap="CJK", keepWithNext=True,
        ),
        "body": ParagraphStyle(
            "body", parent=base["BodyText"], fontName="YaHei", fontSize=8.8,
            leading=14.2, textColor=INK, alignment=TA_LEFT, spaceAfter=2.2 * mm,
            wordWrap="CJK", allowWidows=0, allowOrphans=0,
        ),
        "bullet": ParagraphStyle(
            "bullet", parent=base["BodyText"], fontName="YaHei", fontSize=8.6,
            leading=13.7, textColor=INK, leftIndent=5 * mm, firstLineIndent=-3.5 * mm,
            bulletIndent=1.5 * mm, spaceAfter=1.1 * mm, wordWrap="CJK",
        ),
        "quote": ParagraphStyle(
            "quote", parent=base["BodyText"], fontName="YaHei-Bold", fontSize=10.2,
            leading=17, textColor=NAVY, leftIndent=6 * mm, rightIndent=6 * mm,
            borderColor=CYAN, borderWidth=0, borderPadding=7, backColor=PALE_CYAN,
            spaceBefore=3 * mm, spaceAfter=4 * mm, wordWrap="CJK",
        ),
        "code": ParagraphStyle(
            "code", parent=base["Code"], fontName="YaHei", fontSize=7.6,
            leading=12, textColor=NAVY_2, leftIndent=3 * mm, rightIndent=3 * mm,
            borderPadding=6, backColor=PALE_GREY, spaceBefore=2 * mm,
            spaceAfter=3 * mm, wordWrap="CJK",
        ),
        "caption": ParagraphStyle(
            "caption", parent=base["BodyText"], fontName="YaHei", fontSize=7,
            leading=10.5, textColor=MUTED, alignment=TA_CENTER, spaceAfter=2 * mm,
            wordWrap="CJK",
        ),
        "table": ParagraphStyle(
            "table", parent=base["BodyText"], fontName="YaHei", fontSize=7.15,
            leading=10.7, textColor=INK, wordWrap="CJK",
        ),
        "table_head": ParagraphStyle(
            "table_head", parent=base["BodyText"], fontName="YaHei-Bold", fontSize=7.3,
            leading=10.8, textColor=colors.white, wordWrap="CJK", alignment=TA_LEFT,
        ),
    }
    return styles


def inline_pdf(text: str) -> str:
    tokens: dict[str, str] = {}

    def keep(value: str) -> str:
        key = f"@@TOKEN{len(tokens)}@@"
        tokens[key] = value
        return key

    def link_repl(match: re.Match[str]) -> str:
        label, url = match.group(1), match.group(2)
        return keep(f'<link href="{html.escape(url, quote=True)}" color="#2563EB">{html.escape(label)}</link>')

    def auto_link(match: re.Match[str]) -> str:
        url = match.group(1)
        return keep(f'<link href="{html.escape(url, quote=True)}" color="#2563EB">{html.escape(url)}</link>')

    text = re.sub(r"\[([^\]]+)\]\(([^)]+)\)", link_repl, text)
    text = re.sub(r"<(https?://[^>]+)>", auto_link, text)
    text = html.escape(text)
    text = re.sub(r"\*\*([^*]+)\*\*", r"<b>\1</b>", text)
    text = re.sub(
        r"`([^`]+)`",
        r'<font color="#173F5F" backColor="#EAF2FF">\1</font>',
        text,
    )
    text = text.replace("  ", " ")
    for key, value in tokens.items():
        text = text.replace(html.escape(key), value)
    return text


def parse_pipe_row(line: str) -> list[str]:
    return [cell.strip() for cell in line.strip().strip("|").split("|")]


def is_table_separator(line: str) -> bool:
    cells = parse_pipe_row(line)
    return bool(cells) and all(re.fullmatch(r":?-{3,}:?", cell.replace(" ", "")) for cell in cells)


def image_flowable(line: str, base_dir: Path, styles, max_width: float):
    match = re.fullmatch(r"!\[([^\]]*)\]\(([^)]+)\)", line.strip())
    if not match:
        return None
    caption, target = match.groups()
    image_path = (base_dir / target).resolve()
    if not image_path.exists():
        return Paragraph(f"[图片缺失：{inline_pdf(target)}]", styles["caption"])
    img = Image(str(image_path))
    max_height = 56 * mm
    scale = min(max_width / img.imageWidth, max_height / img.imageHeight, 1.0)
    img.drawWidth = img.imageWidth * scale
    img.drawHeight = img.imageHeight * scale
    img.hAlign = "CENTER"
    return KeepTogether([img, Spacer(1, 1.2 * mm), Paragraph(inline_pdf(caption), styles["caption"])])


def markdown_flowables(text: str, base_dir: Path, styles, max_width: float):
    lines = text.splitlines()
    flow = []
    i = 0
    paragraph_buf: list[str] = []

    def flush_paragraph() -> None:
        if paragraph_buf:
            joined = " ".join(part.strip() for part in paragraph_buf if part.strip())
            if joined:
                flow.append(Paragraph(inline_pdf(joined), styles["body"]))
            paragraph_buf.clear()

    while i < len(lines):
        raw = lines[i]
        stripped = raw.strip()

        if not stripped:
            flush_paragraph()
            i += 1
            continue

        if stripped.startswith("```"):
            flush_paragraph()
            language = stripped[3:].strip()
            i += 1
            code_lines = []
            while i < len(lines) and not lines[i].strip().startswith("```"):
                code_lines.append(lines[i])
                i += 1
            i += 1 if i < len(lines) else 0
            prefix = f"[{language}]<br/>" if language else ""
            content = "<br/>".join(html.escape(line).replace(" ", "&nbsp;") for line in code_lines)
            flow.append(Paragraph(prefix + content, styles["code"]))
            continue

        if stripped.startswith("|") and i + 1 < len(lines) and is_table_separator(lines[i + 1].strip()):
            flush_paragraph()
            rows = [parse_pipe_row(stripped)]
            i += 2
            while i < len(lines) and lines[i].strip().startswith("|"):
                rows.append(parse_pipe_row(lines[i].strip()))
                i += 1
            col_count = max(len(row) for row in rows)
            normalized = [row + [""] * (col_count - len(row)) for row in rows]
            data = []
            for ridx, row in enumerate(normalized):
                style = styles["table_head"] if ridx == 0 else styles["table"]
                data.append([Paragraph(inline_pdf(cell), style) for cell in row])
            if col_count == 2:
                col_widths = [max_width * 0.32, max_width * 0.68]
            elif col_count == 3:
                col_widths = [max_width * 0.28, max_width * 0.36, max_width * 0.36]
            elif col_count == 4:
                col_widths = [max_width * 0.18, max_width * 0.27, max_width * 0.27, max_width * 0.28]
            else:
                col_widths = [max_width / col_count] * col_count
            table = Table(data, colWidths=col_widths, repeatRows=1, hAlign="LEFT")
            table.setStyle(TableStyle([
                ("BACKGROUND", (0, 0), (-1, 0), NAVY_2),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("GRID", (0, 0), (-1, -1), 0.35, LINE),
                ("BACKGROUND", (0, 1), (-1, -1), colors.white),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, PALE_GREY]),
                ("LEFTPADDING", (0, 0), (-1, -1), 5),
                ("RIGHTPADDING", (0, 0), (-1, -1), 5),
                ("TOPPADDING", (0, 0), (-1, -1), 4),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
            ]))
            flow.extend([table, Spacer(1, 3 * mm)])
            continue

        image_item = image_flowable(stripped, base_dir, styles, max_width)
        if image_item is not None:
            flush_paragraph()
            flow.extend([image_item, Spacer(1, 2 * mm)])
            i += 1
            continue

        heading = re.match(r"^(#{1,3})\s+(.+)$", stripped)
        if heading:
            flush_paragraph()
            level = len(heading.group(1))
            flow.append(Paragraph(inline_pdf(heading.group(2)), styles[f"h{level}"]))
            i += 1
            continue

        if stripped.startswith(">"):
            flush_paragraph()
            quote_lines = []
            while i < len(lines) and lines[i].strip().startswith(">"):
                quote_lines.append(lines[i].strip()[1:].strip())
                i += 1
            flow.append(Paragraph(inline_pdf(" ".join(quote_lines)), styles["quote"]))
            continue

        bullet = re.match(r"^[-*]\s+(.+)$", stripped)
        numbered = re.match(r"^(\d+)\.\s+(.+)$", stripped)
        checkbox = re.match(r"^-\s+\[([ xX])\]\s+(.+)$", stripped)
        if checkbox:
            flush_paragraph()
            mark = "☑" if checkbox.group(1).lower() == "x" else "□"
            flow.append(Paragraph(inline_pdf(f"{mark} {checkbox.group(2)}"), styles["bullet"]))
            i += 1
            continue
        if bullet:
            flush_paragraph()
            flow.append(Paragraph(inline_pdf(bullet.group(1)), styles["bullet"], bulletText="•"))
            i += 1
            continue
        if numbered:
            flush_paragraph()
            flow.append(
                Paragraph(inline_pdf(numbered.group(2)), styles["bullet"], bulletText=numbered.group(1) + ".")
            )
            i += 1
            continue

        paragraph_buf.append(raw)
        i += 1

    flush_paragraph()
    return flow


def draw_cover_page(canv, doc) -> None:
    width, height = A4
    canv.saveState()
    canv.setFillColor(NAVY)
    canv.rect(0, 0, width, height, stroke=0, fill=1)
    canv.setFillColor(colors.HexColor("#123B5D"))
    canv.circle(width * 0.93, height * 0.83, 78 * mm, stroke=0, fill=1)
    canv.setFillColor(colors.HexColor("#1B6074"))
    canv.circle(width * 0.98, height * 0.15, 55 * mm, stroke=0, fill=1)
    canv.setFillColor(CYAN)
    canv.rect(22 * mm, height - 31 * mm, 27 * mm, 2.4 * mm, stroke=0, fill=1)
    canv.setFont("YaHei", 7.5)
    canv.setFillColor(colors.HexColor("#B7C9DA"))
    canv.drawString(22 * mm, 15 * mm, "2026 AI 先锋未来人才大赛 · 安克创新赛题")
    canv.restoreState()


def draw_content_page(canv, doc) -> None:
    width, height = A4
    canv.saveState()
    canv.setStrokeColor(CYAN)
    canv.setLineWidth(1.2)
    canv.line(18 * mm, height - 15 * mm, 192 * mm, height - 15 * mm)
    canv.setFont("YaHei", 7)
    canv.setFillColor(MUTED)
    canv.drawString(18 * mm, height - 11.5 * mm, "产品风洞 · 可审计的 AI 原生产品定义 SOP")
    canv.drawRightString(192 * mm, 11 * mm, f"{doc.page - 1:02d}")
    canv.setStrokeColor(LINE)
    canv.setLineWidth(0.5)
    canv.line(18 * mm, 15 * mm, 192 * mm, 15 * mm)
    canv.restoreState()


def render_judge_pdf(md_path: Path, out_path: Path) -> None:
    register_fonts()
    styles = pdf_styles()
    page_width, page_height = A4
    left = right = 18 * mm
    top = 21 * mm
    bottom = 18 * mm
    max_width = page_width - left - right
    doc = SimpleDocTemplate(
        str(out_path), pagesize=A4, leftMargin=left, rightMargin=right,
        topMargin=top, bottomMargin=bottom, title="产品风洞｜开题补充材料（评委版）",
        author="产品风洞团队", subject="安克创新赛题 AI 原生产品定义 SOP",
    )
    doc.addPageTemplates([
        PageTemplate(
            id="cover",
            frames=[Frame(left, bottom, max_width, page_height - top - bottom, id="cover_frame", showBoundary=0)],
            onPage=draw_cover_page,
        ),
        PageTemplate(
            id="content",
            frames=[Frame(left, bottom, max_width, page_height - top - bottom, id="content_frame", showBoundary=0)],
            onPage=draw_content_page,
        ),
    ])

    parts = re.split(r"\n---\s*\n", md_path.read_text(encoding="utf-8"))
    story = []
    cover_lines = [line for line in parts[0].splitlines() if line.strip()]
    story.append(Spacer(1, 34 * mm))
    for line in cover_lines:
        stripped = line.strip()
        if stripped.startswith("# "):
            story.append(Paragraph(inline_pdf(stripped[2:]), styles["cover_title"]))
        elif stripped.startswith("## "):
            story.append(Paragraph(inline_pdf(stripped[3:]), styles["cover_tag"]))
        elif stripped.startswith(">"):
            story.extend([Spacer(1, 8 * mm), Paragraph(inline_pdf(stripped[1:].strip()), styles["cover_body"])])
        else:
            story.append(Paragraph(inline_pdf(stripped), styles["cover_body"]))
    story.extend([
        Spacer(1, 10 * mm),
        Table(
            [[
                Paragraph("<b>4</b><br/><font size=8>阶段闸门</font>", styles["cover_body"]),
                Paragraph("<b>3</b><br/><font size=8>项旧口径被撤回</font>", styles["cover_body"]),
                Paragraph("<b>2/5</b><br/><font size=8>首轮回测，诚实校准</font>", styles["cover_body"]),
            ]],
            colWidths=[52 * mm] * 3,
            style=TableStyle([
                ("BACKGROUND", (0, 0), (-1, -1), colors.Color(1, 1, 1, alpha=0.08)),
                ("BOX", (0, 0), (-1, -1), 0.6, colors.HexColor("#5C819D")),
                ("INNERGRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#5C819D")),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("ALIGN", (0, 0), (-1, -1), "CENTER"),
                ("TOPPADDING", (0, 0), (-1, -1), 8),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
            ]),
        ),
        NextPageTemplate("content"),
        PageBreak(),
    ])

    groups = [(1, 2), (3, 4), (5,), (6,), (7,), (8,), (9,), (10, 11)]
    for group_index, group in enumerate(groups):
        for part_index in group:
            if part_index < len(parts):
                story.extend(markdown_flowables(parts[part_index], md_path.parent, styles, max_width))
        if group_index < len(groups) - 1:
            story.append(PageBreak())
    doc.build(story)


def strip_inline_markdown(text: str) -> str:
    text = re.sub(r"!\[([^\]]*)\]\([^)]+\)", r"\1", text)
    text = re.sub(r"\[([^\]]+)\]\(([^)]+)\)", r"\1（\2）", text)
    text = re.sub(r"<(https?://[^>]+)>", r"\1", text)
    text = text.replace("**", "").replace("`", "")
    return text


def set_cell_shading(cell, fill: str) -> None:
    tc_pr = cell._tc.get_or_add_tcPr()
    shd = tc_pr.find(qn("w:shd"))
    if shd is None:
        shd = OxmlElement("w:shd")
        tc_pr.append(shd)
    shd.set(qn("w:fill"), fill)


def set_docx_font(run, size: float, bold: bool = False, color: str = "172B4D") -> None:
    run.font.name = "Microsoft YaHei"
    run._element.rPr.rFonts.set(qn("w:eastAsia"), "Microsoft YaHei")
    run.font.size = Pt(size)
    run.font.bold = bold
    run.font.color.rgb = RGBColor.from_string(color)


def configure_docx(document: Document) -> None:
    section = document.sections[0]
    section.page_width = Cm(21)
    section.page_height = Cm(29.7)
    section.top_margin = Cm(1.8)
    section.bottom_margin = Cm(1.7)
    section.left_margin = Cm(1.8)
    section.right_margin = Cm(1.8)
    for style_name, size, bold, color in [
        ("Normal", 9, False, "172B4D"),
        ("Title", 28, True, "102A43"),
        ("Heading 1", 18, True, "102A43"),
        ("Heading 2", 13, True, "2563EB"),
        ("Heading 3", 10.5, True, "173F5F"),
    ]:
        style = document.styles[style_name]
        style.font.name = "Microsoft YaHei"
        style._element.rPr.rFonts.set(qn("w:eastAsia"), "Microsoft YaHei")
        style.font.size = Pt(size)
        style.font.bold = bold
        style.font.color.rgb = RGBColor.from_string(color)
    document.styles["Normal"].paragraph_format.space_after = Pt(5)
    document.styles["Normal"].paragraph_format.line_spacing = 1.25


def render_judge_docx(md_path: Path, out_path: Path) -> None:
    document = Document()
    configure_docx(document)
    document.core_properties.title = "产品风洞｜开题补充材料（评委版）"
    document.core_properties.subject = "安克创新赛题 AI 原生产品定义 SOP"
    document.core_properties.author = "产品风洞团队"

    parts = re.split(r"\n---\s*\n", md_path.read_text(encoding="utf-8"))
    group_starts = {1, 3, 5, 6, 7, 8, 9, 10}
    for part_idx, part in enumerate(parts):
        if part_idx in group_starts:
            document.add_page_break()
        lines = part.splitlines()
        i = 0
        in_code = False
        code_lines: list[str] = []
        while i < len(lines):
            stripped = lines[i].strip()
            if not stripped:
                i += 1
                continue
            if stripped.startswith("```"):
                if not in_code:
                    in_code = True
                    code_lines = []
                else:
                    p = document.add_paragraph()
                    p.paragraph_format.left_indent = Cm(0.5)
                    p.paragraph_format.right_indent = Cm(0.5)
                    p.paragraph_format.space_after = Pt(6)
                    run = p.add_run("\n".join(code_lines))
                    set_docx_font(run, 8, False, "173F5F")
                    in_code = False
                i += 1
                continue
            if in_code:
                code_lines.append(lines[i])
                i += 1
                continue
            if stripped.startswith("|") and i + 1 < len(lines) and is_table_separator(lines[i + 1].strip()):
                rows = [parse_pipe_row(stripped)]
                i += 2
                while i < len(lines) and lines[i].strip().startswith("|"):
                    rows.append(parse_pipe_row(lines[i].strip()))
                    i += 1
                col_count = max(len(row) for row in rows)
                table = document.add_table(rows=len(rows), cols=col_count)
                table.alignment = WD_TABLE_ALIGNMENT.CENTER
                table.style = "Table Grid"
                for ridx, row in enumerate(rows):
                    for cidx in range(col_count):
                        cell = table.cell(ridx, cidx)
                        cell.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER
                        cell.text = ""
                        p = cell.paragraphs[0]
                        run = p.add_run(strip_inline_markdown(row[cidx] if cidx < len(row) else ""))
                        set_docx_font(run, 7.5, ridx == 0, "FFFFFF" if ridx == 0 else "172B4D")
                        set_cell_shading(cell, "173F5F" if ridx == 0 else ("F4F7FA" if ridx % 2 == 0 else "FFFFFF"))
                document.add_paragraph().paragraph_format.space_after = Pt(1)
                continue
            image_match = re.fullmatch(r"!\[([^\]]*)\]\(([^)]+)\)", stripped)
            if image_match:
                caption, target = image_match.groups()
                image_path = (md_path.parent / target).resolve()
                if image_path.exists():
                    p = document.add_paragraph()
                    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
                    p.add_run().add_picture(str(image_path), width=Inches(6.4))
                    cap = document.add_paragraph(strip_inline_markdown(caption))
                    cap.alignment = WD_ALIGN_PARAGRAPH.CENTER
                    for run in cap.runs:
                        set_docx_font(run, 7, False, "52667A")
                i += 1
                continue
            heading = re.match(r"^(#{1,3})\s+(.+)$", stripped)
            if heading:
                level = len(heading.group(1))
                text = strip_inline_markdown(heading.group(2))
                document.add_heading(text, level=0 if part_idx == 0 and level == 1 else level)
                i += 1
                continue
            if stripped.startswith(">"):
                p = document.add_paragraph()
                p.paragraph_format.left_indent = Cm(0.8)
                p.paragraph_format.right_indent = Cm(0.8)
                run = p.add_run(strip_inline_markdown(stripped[1:].strip()))
                set_docx_font(run, 10, True, "102A43")
                i += 1
                continue
            checkbox = re.match(r"^-\s+\[([ xX])\]\s+(.+)$", stripped)
            bullet = re.match(r"^[-*]\s+(.+)$", stripped)
            numbered = re.match(r"^(\d+)\.\s+(.+)$", stripped)
            if checkbox:
                text = ("☑ " if checkbox.group(1).lower() == "x" else "□ ") + checkbox.group(2)
                p = document.add_paragraph(style="List Bullet")
                p.add_run(strip_inline_markdown(text))
            elif bullet:
                p = document.add_paragraph(style="List Bullet")
                p.add_run(strip_inline_markdown(bullet.group(1)))
            elif numbered:
                p = document.add_paragraph(style="List Number")
                p.add_run(strip_inline_markdown(numbered.group(2)))
            else:
                p = document.add_paragraph()
                p.add_run(strip_inline_markdown(stripped))
            for run in p.runs:
                set_docx_font(run, 9, False, "172B4D")
            i += 1

    for section in document.sections:
        footer = section.footer.paragraphs[0]
        footer.alignment = WD_ALIGN_PARAGRAPH.CENTER
        run = footer.add_run("产品风洞 · Product Wind Tunnel")
        set_docx_font(run, 7, False, "7A8DA0")
    document.save(out_path)


def split_for_canvas(text: str, font_name: str, font_size: float, max_width: float) -> list[str]:
    lines: list[str] = []
    current = ""
    for char in text:
        if char == "\n":
            lines.append(current)
            current = ""
            continue
        trial = current + char
        if pdfmetrics.stringWidth(trial, font_name, font_size) <= max_width:
            current = trial
        else:
            if current:
                lines.append(current)
            current = char
    if current:
        lines.append(current)
    return lines


def draw_text_block(c, text, x, y, width, font="YaHei", size=9, color=INK, leading=14):
    c.setFont(font, size)
    c.setFillColor(color)
    for line in split_for_canvas(text, font, size, width):
        c.drawString(x, y, line)
        y -= leading
    return y


def draw_card(c, x, y, w, h, title, body, accent=BLUE, fill=colors.white):
    c.setFillColor(fill)
    c.setStrokeColor(LINE)
    c.roundRect(x, y - h, w, h, 4 * mm, stroke=1, fill=1)
    c.setFillColor(accent)
    c.roundRect(x, y - h, 3 * mm, h, 1.5 * mm, stroke=0, fill=1)
    c.setFont("YaHei-Bold", 9)
    c.setFillColor(NAVY)
    c.drawString(x + 7 * mm, y - 8 * mm, title)
    draw_text_block(c, body, x + 7 * mm, y - 15 * mm, w - 12 * mm, size=7.4, color=MUTED, leading=10.5)


def render_one_pager(out_path: Path) -> None:
    register_fonts()
    width, height = landscape(A4)
    c = canvas.Canvas(str(out_path), pagesize=(width, height), pageCompression=1)
    c.setTitle("产品风洞｜评委30秒速览")
    c.setAuthor("产品风洞团队")

    c.setFillColor(colors.HexColor("#F5F8FC"))
    c.rect(0, 0, width, height, stroke=0, fill=1)
    c.setFillColor(NAVY)
    c.rect(0, height - 43 * mm, width, 43 * mm, stroke=0, fill=1)
    c.setFillColor(CYAN)
    c.rect(14 * mm, height - 13 * mm, 21 * mm, 2.2 * mm, stroke=0, fill=1)
    c.setFont("YaHei-Bold", 25)
    c.setFillColor(colors.white)
    c.drawString(14 * mm, height - 24 * mm, "产品风洞")
    c.setFont("YaHei", 10)
    c.setFillColor(colors.HexColor("#A8E6E6"))
    c.drawString(64 * mm, height - 23 * mm, "PRODUCT WIND TUNNEL")
    c.setFont("YaHei-Bold", 12)
    c.setFillColor(colors.white)
    c.drawString(14 * mm, height - 34 * mm, "让 AI 不只给答案，也负责推翻答案")
    c.setFont("YaHei", 8)
    c.setFillColor(colors.HexColor("#C6D7E6"))
    c.drawRightString(width - 14 * mm, height - 16 * mm, "可审计 · 可对抗 · 可证伪的 AI 原生产品定义 SOP")

    margin = 14 * mm
    gap = 4 * mm
    card_w = (width - 2 * margin - 3 * gap) / 4
    y_top = height - 50 * mm
    stage_specs = [
        ("S1 搜证", "审来源、分母与偏差\n交付：证据卡", BLUE),
        ("S2 塑形", "分开使用者/付费者/拒绝者\n交付：替身与概念池", CYAN),
        ("S3 对抗", "红队 KPI = 致命缺陷\n交付：Kill / Fix / Pass", ORANGE),
        ("S4 定型", "六席压力测试 + 真实实验\n交付：决策账本", colors.HexColor("#7C3AED")),
    ]
    for idx, (title, body, accent) in enumerate(stage_specs):
        draw_card(c, margin + idx * (card_w + gap), y_top, card_w, 31 * mm, title, body, accent)

    y_mid = y_top - 37 * mm
    left_w = (width - 2 * margin - gap) * 0.56
    right_w = width - 2 * margin - gap - left_w
    c.setFillColor(PALE_RED)
    c.setStrokeColor(colors.HexColor("#F2B8B5"))
    c.roundRect(margin, y_mid - 48 * mm, left_w, 48 * mm, 4 * mm, stroke=1, fill=1)
    c.setFont("YaHei-Bold", 11)
    c.setFillColor(RED)
    c.drawString(margin + 7 * mm, y_mid - 9 * mm, "最有说服力的结果：审计否决了我们自己")
    c.setFont("YaHei-Bold", 15)
    c.setFillColor(NAVY)
    c.drawString(margin + 7 * mm, y_mid - 21 * mm, "1,204 个设备   ×     27.3%   ×     78 倍   ×")
    audit_text = "产品误分类 / 循环选样 / 不对称检索。三个漂亮数字全部从主材料撤回，候选池只用于生成假设。"
    draw_text_block(c, audit_text, margin + 7 * mm, y_mid - 31 * mm, left_w - 14 * mm, size=8.2, color=MUTED, leading=12)
    c.setFont("YaHei-Bold", 8.5)
    c.setFillColor(RED)
    c.drawString(margin + 7 * mm, y_mid - 43 * mm, "数据有权否决直觉，包括我们自己的。")

    draw_card(
        c, margin + left_w + gap, y_mid, right_w, 48 * mm,
        "验收样例 · eufy Care",
        "毫米波 + 本地处理；无影像、无穿戴，核心报警不依赖月费。当前是待验证概念，不是已验证医疗器械。下一步：6 周假门 + 10 户原型 + 断网断电/照护链演练。",
        CYAN, colors.white,
    )

    y_bottom = y_mid - 54 * mm
    bottom_w = (width - 2 * margin - 2 * gap) / 3
    draw_card(
        c, margin, y_bottom, bottom_w, 39 * mm,
        "已经做过",
        "扫描 26,125,466 条公开评论；四阶段示范、七角色提示词、编排原型、案例回放、证据审计与 SOP v2。",
        BLUE,
    )
    draw_card(
        c, margin + bottom_w + gap, y_bottom, bottom_w, 39 * mm,
        "诚实校准",
        "门铃主题预测首轮只命中 2/5；该结果用于演示“预测—对账—复盘”，不冒充方法有效性证明。",
        ORANGE,
    )
    draw_card(
        c, margin + 2 * (bottom_w + gap), y_bottom, bottom_w, 39 * mm,
        "企业如何验收",
        "同 brief、同人时、同模板匿名盲评：可审计率、独立盲点、可执行性与返工。只增文档、不改决策，就不做 SOP。",
        colors.HexColor("#7C3AED"),
    )

    c.setFillColor(NAVY)
    c.rect(0, 0, width, 13 * mm, stroke=0, fill=1)
    c.setFont("YaHei", 7.4)
    c.setFillColor(colors.white)
    c.drawString(margin, 5 * mm, "GitHub  github.com/wudongzi10-spec/product-wind-tunnel")
    c.drawRightString(width - margin, 5 * mm, "深读顺序：证据审计 → 风洞对抗 → eufy Care → SOP v2")
    c.showPage()
    c.save()


def main() -> None:
    source = SUBMISSION / "开题补充材料_评委版.md"
    render_judge_pdf(source, SUBMISSION / "产品风洞_开题补充材料_评委版.pdf")
    render_judge_docx(source, SUBMISSION / "产品风洞_开题补充材料_评委版.docx")
    render_one_pager(SUBMISSION / "产品风洞_评委30秒速览.pdf")
    print("Rendered judge PDF, DOCX, and one-page PDF inside submission/.")


if __name__ == "__main__":
    main()
