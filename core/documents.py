"""Read a user-selected document into a session-only, read-only question context."""

import re
from pathlib import Path
from zipfile import ZipFile

from core import research
from memory import embeddings

EXTENSIONS = {".pdf", ".docx", ".txt", ".md"}
MAX_CHARS = 250_000


def extract(source):
    path = Path(source).expanduser()
    if path.drive.startswith("\\\\") or path.suffix.lower() not in EXTENSIONS:
        raise ValueError("Choose a local PDF, DOCX, TXT or Markdown file.")
    if not path.is_file() or path.stat().st_size > 20_000_000:
        raise ValueError("Choose a readable document under 20 MB.")
    kind = path.suffix.lower()
    if kind == ".pdf":
        from pypdf import PdfReader

        pdf = PdfReader(str(path))
        if pdf.is_encrypted:
            raise ValueError("Choose an unlocked PDF.")
        if len(pdf.pages) > 250:
            raise ValueError("Choose a PDF with at most 250 pages.")
        for page_no, page in enumerate(pdf.pages, 1):
            yield f"Page {page_no}", page.extract_text() or ""
    elif kind == ".docx":
        from docx import Document

        with ZipFile(path) as archive:
            if sum(file.file_size for file in archive.infolist()) > 50_000_000:
                raise ValueError("The Word document expands beyond 50 MB.")
        doc = Document(path)
        yield "Body", "\n".join(p.text for p in doc.paragraphs)
        for index, table in enumerate(doc.tables, 1):
            yield (
                f"Table {index}",
                "\n".join(" | ".join(cell.text for cell in row.cells) for row in table.rows),
            )
    else:
        yield "Text", path.read_text(encoding="utf-8-sig")


class Document:
    def __init__(self, path):
        self.name = Path(path).name
        self.chunks = []
        self.vectors = None
        length = 0
        for label, text in extract(path):
            text = re.sub(r"\s+", " ", text).strip()
            length += len(text)
            if length > MAX_CHARS:
                raise ValueError("Select a shorter document (up to 250,000 characters).")
            for offset in range(0, len(text), 720):
                self.chunks.append(
                    (f"{label} · {len(self.chunks) + 1}", text[offset : offset + 840])
                )
                if offset + 840 >= len(text):
                    break
        if not self.chunks:
            raise ValueError("No readable text found. Scanned PDFs need OCR first.")

    def passages(self, query, semantic=True):
        if len(self.chunks) <= 6:
            indices = range(len(self.chunks))
        elif re.search(r"\b(?:summari[sz]e|summary|overview|saar)\b", query, re.I):
            indices = [round(i * (len(self.chunks) - 1) / 5) for i in range(6)]
        else:
            terms = set(re.findall(r"\w{3,}", query.casefold()))
            scores = [
                len(terms.intersection(re.findall(r"\w+", text.casefold())))
                for _, text in self.chunks
            ]
            if semantic and embeddings.model_folder():
                try:
                    if self.vectors is None:
                        self.vectors = embeddings.encode([c[1] for c in self.chunks])
                    similarities = self.vectors @ embeddings.encode([query])[0]
                    scores = [
                        float(v) + 0.08 * n for v, n in zip(similarities, scores, strict=True)
                    ]
                except (ImportError, OSError, RuntimeError, ValueError):
                    pass
            indices = sorted(sorted(range(len(scores)), key=scores.__getitem__, reverse=True)[:6])
        return [self.chunks[i] for i in indices]

    def answer(self, question, brain, semantic=True):
        parts = self.passages(question, semantic)
        context = "\n\n".join(f"[{label}] {body}" for label, body in parts)
        search = research.document_query(question, context)
        assessment = research.course_assessment(question, context)
        if (facts := research.calendar_facts(context)) and re.search(
            r"\b(?:date[s]?|year|when|today|time|future|past|expired?|expiry|duration|month)\b",
            question,
            re.I,
        ):
            context = f"Calendar check based on the local clock: {facts}\n\n{context}"
        sources = ", ".join(label for label, _ in parts)
        footer = f"\n\n{self.name} · Excerpts used\n{sources}"
        if search is not None:
            query, domain = search
            return research.answer(
                question,
                brain,
                query,
                domain=domain,
                context=context,
                footer=footer,
                assessment=assessment,
            )
        if assessment:
            return assessment + footer
        return brain.read_only(question, context=context) + footer
