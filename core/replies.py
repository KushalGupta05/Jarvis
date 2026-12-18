"""Present the original answer as inert Markdown or as short, speakable prose."""

import re
from html import escape
from urllib.parse import urlsplit

from markdown_it import MarkdownIt

MD = MarkdownIt("commonmark", {"html": False, "breaks": True}).enable(["table", "strikethrough"])
# Do not allow a generated answer to fetch images or navigate when clicked.
MD.renderer.rules["image"] = lambda tokens, i, *_: escape(tokens[i].content)
MD.renderer.rules["link_open"] = lambda *_: '<span style="color:#72edda">'
MD.renderer.rules["link_close"] = lambda *_: "</span>"

MARKUP = re.compile(
    r"(?m)^\s*(?:#{1,6} |[*+-] |\d+[.)] |> |\||~~~|[-*_]{3,}$)|[*\x60]|\]\(|~~|__\S"
)
URL = re.compile(r"(?:https?://|www\.)[^\s<>]+", re.I)
CITATION = re.compile(r"\[(?:Page \d+|Table \d+|Text|Body|Web \d+)(?:\s*·\s*\d+)?\]", re.I)
DECORATION = re.compile(r"[\U0001F300-\U0001FAFF\u2600-\u27bf\ufe0f\u200d]")
DASHES = re.compile(r"\s*(?:[-_]{2,}|[—–]+)\s*|\s+-\s+")


def formatted_reply(text):
    body, _, sources = text.rpartition("\n\nWeb sources\n")
    if sources:
        rows = []
        for source in sources.split("\n\n"):
            title, _, url = source.partition("\n")
            if not re.fullmatch(r"\[Web \d+\] .+", title) or not re.fullmatch(
                r"https?://[^\s\\]+", url
            ):
                break
            try:
                parts = urlsplit(url)
                if not parts.hostname or parts.username is not None:
                    break
            except ValueError:
                break
            rows.append(
                f'<p>{escape(title)}<br><a href="{escape(url)}" style="color:#72edda">'
                f"{escape(parts.netloc)} ↗</a></p>"
            )
        else:
            return MD.render(body) + "<p><strong>Web sources</strong></p>" + "".join(rows)
    if not MARKUP.search(text):
        return None
    return MD.render(text)


def clean_line(line):
    line = URL.sub("", line)
    line = CITATION.sub("", line)
    line = DECORATION.sub("", line)
    line = re.sub(r"^\s*(?:[•▪●✓]|[-*+]|\[[ xX]\])\s+", "", line)
    line = re.sub(r"(?<=\d)\s*\*\s*(?=\d)", " times ", line)
    line = re.sub(r"(?<=\d)\s+-\s+(?=\d)", " minus ", line)
    line = re.sub(r"[*\x60~|]+", " ", line)
    line = re.sub(r"(?<!\w)#(?=\d)", "number ", line)
    line = re.sub(r"^#+\s*", "", line)
    line = DASHES.sub(", ", line)
    line = re.sub(r"\s+([.,!?।])", r"\1", line)
    line = re.sub(r"\s+", " ", line).strip(" ,:;")
    if not re.search(r"\w", line) or line.casefold() in {"url", "link"}:
        return ""
    return line if line.endswith((".", "!", "?", "।", "…")) else line + "."


def spoken_reply(text, limit=1200):
    """Skip markup, repeated adjacent lines, code listings and source footers."""
    text = re.split(r"\n\n(?:[^\n]+ · Excerpts used|Web sources)\n", text, maxsplit=1)[0]
    lines = []
    row = None
    headers = []
    in_header = False
    code = False
    for block in MD.parse(text):
        if block.type in {"fence", "code_block"}:
            code = True
        elif block.type == "table_open":
            headers = []
        elif block.type == "tr_open":
            row = []
        elif block.type == "th_open":
            in_header = True
        elif block.type == "tr_close":
            if in_header:
                headers = row
                in_header = False
            else:
                cells = [
                    f"{label} {value}" for label, value in zip(headers, row, strict=False) if value
                ]
                lines.append(", ".join(cells))
            row = None
        elif block.type == "inline":
            parts = []
            deleted = False
            for token in block.children:
                if token.type in {"s_open", "s_close"}:
                    deleted = token.type == "s_open"
                elif not deleted:
                    if token.type in {"text", "code_inline", "image"}:
                        parts.append(token.content)
                    elif token.type in {"softbreak", "hardbreak"}:
                        parts.append("\n")
            value = "".join(parts)
            if row is not None:
                row.append(value.strip())
            else:
                lines.extend(value.splitlines())
    spoken = []
    for raw in lines:
        line = clean_line(raw)
        if line and (not spoken or line.casefold() != spoken[-1].casefold()):
            spoken.append(line)
    if not spoken and code:
        return "The code is in the chat."
    result = " ".join(spoken)
    if len(result) <= limit:
        return result
    tail = " The rest is in the chat."
    sample = result[: limit - len(tail) - 1]
    end = max(sample.rfind(p) for p in (". ", "? ", "! ", "। "))
    if end > len(sample) // 2:
        return sample[: end + 1] + tail
    return sample.rsplit(" ", 1)[0].rstrip(",.") + "…" + tail
