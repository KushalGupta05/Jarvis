"""Create an actual Word package in memory before touching the destination."""

import re
from datetime import date
from io import BytesIO
from textwrap import shorten
from zipfile import ZipFile

from docx import Document
from docx.opc.constants import RELATIONSHIP_TYPE as RT
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Pt, RGBColor
from markdown_it import MarkdownIt

from tools import web


def document():
    doc = Document()
    doc.core_properties.author = "Jarvis"
    section = doc.sections[0]
    section.top_margin = section.bottom_margin = Inches(0.8)
    for style in ("Normal", "Title", "Heading 1", "Heading 2", "Heading 3"):
        fmt = doc.styles[style]
        fmt.font.name = "Calibri"
        fmt.font.size = Pt({"Normal": 11.5, "Title": 24, "Heading 1": 17}.get(style, 14))
        fmt.font.color.rgb = RGBColor.from_string(
            "000000" if style == "Title" else "20334B" if style == "Normal" else "155864"
        )
        for border in fmt.element.xpath("./w:pPr/w:pBdr"):
            border.getparent().remove(border)
    return doc


def link(paragraph, label, url):
    try:
        web.validate_url(url)
    except ValueError:
        paragraph.add_run(label)
        return
    element = OxmlElement("w:hyperlink")
    element.set(qn("r:id"), paragraph.part.relate_to(url, RT.HYPERLINK, is_external=True))
    run = paragraph.add_run(label)
    run.font.color.rgb = RGBColor.from_string("076775")
    run.underline = True
    element.append(run._r)
    paragraph._p.append(element)


def inline(paragraph, tokens):
    bold = italic = False
    url = None
    for token in tokens:
        kind = token.type
        if kind in {"strong_open", "strong_close"}:
            bold = kind == "strong_open"
        elif kind in {"em_open", "em_close"}:
            italic = kind == "em_open"
        elif kind == "link_open":
            url = token.attrGet("href")
        elif kind == "link_close":
            url = None
        elif kind in {"softbreak", "hardbreak"}:
            paragraph.add_run().add_break()
        elif kind in {"text", "code_inline", "image"}:
            if not token.content:
                continue
            if url:
                link(paragraph, token.content, url)
                continue
            run = paragraph.add_run(token.content)
            if bold:
                run.bold = True
            if italic:
                run.italic = True
            if kind == "code_inline":
                run.font.name = "Consolas"


def package(doc):
    if not any(p.text.strip() for p in doc.paragraphs) and not doc.tables:
        raise ValueError("Enter some content for the Word document.")
    out = BytesIO()
    doc.save(out)
    with ZipFile(out) as archive:
        if archive.testzip() is not None:
            raise ValueError("The Word package failed validation.")
    out.seek(0)
    Document(out)
    return out.getvalue()


def encode(content):
    doc = document()
    content = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f]", "", content)
    lists = []
    style = None
    table = row = cell = None
    for token in MarkdownIt("commonmark", {"html": False}).enable("table").parse(content):
        kind = token.type
        if kind == "heading_open":
            level = int(token.tag[1:])
            style = "Title" if level == 1 and not doc.paragraphs else f"Heading {level}"
        elif kind in ("bullet_list_open", "ordered_list_open"):
            lists.append("List Bullet" if kind == "bullet_list_open" else "List Number")
        elif kind in ("bullet_list_close", "ordered_list_close"):
            lists.pop()
        elif kind == "table_open":
            table = doc.add_table(rows=0, cols=0)
            table.style = "Table Grid"
        elif kind == "tr_open":
            row = table.add_row()
            index = 0
        elif kind in {"th_open", "td_open"}:
            if index == len(table.columns):
                table.add_column(Inches(1))
            cell = row.cells[index].paragraphs[0]
            index += 1
        elif kind in {"th_close", "td_close"}:
            cell = None
        elif kind == "inline":
            paragraph = (
                cell
                if cell is not None
                else doc.add_paragraph(style=style or (lists[-1] if lists else None))
            )
            inline(paragraph, token.children)
            style = None
        elif kind in {"fence", "code_block"}:
            doc.add_paragraph().add_run(token.content.rstrip()).font.name = "Consolas"
    return package(doc)


def course_topic(text):
    match = re.fullmatch(
        r"(?:please )?(?:make|create|generate|write) (?:me )?(?:a |an )?(?:ms |microsoft )?"
        r"(?:word (?:doc(?:ument)?|file)|docx(?: file)?)\s+"
        r"(?:(?:that|which) (?:contains|lists|includes) |(?:with|containing|listing|of|on|about|for) )?"
        r"(?:(?:the |a )?list of )?([\w +#.-]{1,70}?)\s+(?:courses|tutorials)[.!?]?",
        text,
        re.I,
    )
    if match:
        return re.sub(r"\brest\s*api\b", "REST API", match[1], flags=re.I)
    return None


def courses(topic):
    """Use real search references instead of generating plausible course URLs or fees."""
    try:
        results = web.search_results(f"{topic} courses", limit=8)
    except Exception as exc:
        raise RuntimeError(
            "Web search failed. I couldn’t collect course links or save a file."
        ) from exc
    doc = document()
    doc.add_heading(f"{topic} courses and learning resources", level=0)
    doc.add_paragraph(
        f"Found on {date.today():%d %B %Y}. Check the provider’s page for fees, dates and enrollment."
    )
    sites = set()
    for result in results:
        if result.host in sites or len(result.url) > 450:
            continue
        sites.add(result.host)
        heading = doc.add_heading(result.title, level=2)
        heading.paragraph_format.keep_with_next = True
        doc.add_paragraph(
            shorten(result.snippet, width=140, placeholder="…")
        ).paragraph_format.keep_with_next = True
        link(doc.add_paragraph(), result.host, result.url)
        if len(sites) == 5:
            break
    if not sites:
        raise ValueError("No usable course links found. Try a different topic. No file saved.")
    return package(doc)
