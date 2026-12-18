"""Direct user commands only. Model proposals always go through ToolRouter."""

import re
import webbrowser
from collections.abc import Callable
from dataclasses import dataclass
from functools import partial
from urllib.parse import urlencode

from core import commands
from tools import pc_control, web

CHROME = r"(?:google\s+)?(?:chrome|क्रोम)(?:\s+browser)?"
YOUTUBE = r"(?:you\s*tube|यूट्यूब|यू ट्यूब)(?:\.com)?"
OPEN = r"(?:open|launch|start|go to|visit)"
KHOLO = r"(?:kholo|khol do|खोलो|खोल दो)"
JOIN = r"(?:\s*[,.;]\s*|\s+)(?:(?:and(?: then)?|then|aur(?: phir)?|phir|fir|और(?: फिर)?|फिर|&)\s+)?"
START_CHROME = re.compile(
    rf"^(?:{OPEN} (?:the )?{CHROME}|{CHROME} {KHOLO})(?:{JOIN}(?P<rest>.+))?$", re.I
)
SEARCH = r"(?:search|find|look up)"
SITE = rf"(?P<site>{YOUTUBE}|google)"
KARO = r"(?:search (?:karo|kar do)|सर्च (?:करो|कर दो))"
# Don't transmit a second instruction as part of a query.
EXTRA_STEP = re.compile(
    r"\s+(?:and|aur|और|then|phir|फिर|&)\s+(?:then\s+)?"
    r"(?:open|launch|search|run|execute|type|close|send|delete|remove|clear|take|start|shut|confirm|cancel|play|add|set)\b"
    r"|[\r\n;]|\s+(?:then|aur phir|phir|फिर)\s+",
    re.I,
)


@dataclass(frozen=True)
class Shortcut:
    summary: str
    run: Callable[[], str]


def browse(site, query, chrome):
    url = ""
    if site == "YouTube":
        url = "https://www.youtube.com/"
        if query:
            url += "results?" + urlencode({"search_query": query})
    elif site == "Google":
        url = "https://www.google.com/"
        if query:
            url += "search?" + urlencode({"q": query})
    summary = f"Search {site} for “{query}”" if query else f"Open {site}"
    if chrome and site != "Chrome":
        summary += " in Chrome"

    def launch():
        try:
            if chrome:
                path = pc_control.installed_app("chrome")
                if not path:
                    return "Could not find Google Chrome. Check that Chrome is installed."
                pc_control.launch_installed(path, url)
            elif not webbrowser.open(url):
                return "Could not open your default browser."
        except OSError as exc:
            return f"Could not open {site}. {exc}"
        if query:
            return f"Opened {site} results for “{query}”."
        return f"Opened {site}."

    return Shortcut(summary, launch)


def browser_shortcut(text):
    """Fuse the browser and destination into one launch, preserving the original search terms."""
    chrome = False
    if match := START_CHROME.fullmatch(text):
        chrome = True
        text = match["rest"]
        if not text:
            return browse("Chrome", "", True)
    elif match := re.fullmatch(rf"(.+?) (?:in|on) {CHROME}", text, re.I):
        chrome = True
        text = match[1]
    elif match := re.fullmatch(rf"{CHROME} (?:mein|me|में|pe|par) (.+)", text, re.I):
        chrome = True
        text = match[1]

    # "Search YouTube" goes directly to the service. "Search for YouTube"
    # in Chrome is a Google search, as is a generic search with no named site.
    for pattern in (
        rf"{OPEN} {SITE}{JOIN}{SEARCH} (?:for )?(?P<query>.+)",
        rf"{OPEN} {SITE}",
        rf"{SITE} {KHOLO}",
        rf"{SITE} (?:pe|par|पर|पे) (?P<query>.+?) {KARO}",
        rf"{SITE} {KARO}",
        rf"{SEARCH} (?:for )?(?P<query>.+?) (?:on|in) {SITE}",
        rf"{SEARCH} (?:on |in )?{SITE}(?: (?:for )?(?P<query>.+))?",
        rf"{SITE} search (?:for )?(?P<query>.+)",
    ):
        if match := re.fullmatch(pattern, text, re.I):
            fields = match.groupdict()
            site = "Google" if fields["site"].casefold() == "google" else "YouTube"
            query = fields.get("query") or ""
            break
    else:
        if not chrome:
            return None
        if re.fullmatch(YOUTUBE, text, re.I):
            return browse("YouTube", "", True)
        match = re.fullmatch(rf"{SEARCH} (?:the web )?(?:for )?(.+)|(.+?) {KARO}", text, re.I)
        if not match:
            return None
        site, query = "Google", match[1] or match[2]
    if EXTRA_STEP.search(query) or re.match(r"^(?:and|then|aur|phir|और|फिर)\s", query, re.I):
        return None
    query = query.strip().strip('"“”')
    return browse(site, query, chrome)


def match_shortcut(phrase):
    text = commands.normalize(phrase)
    text = re.sub(
        r"^(?:(?:can|could|would) you |please |(?:hey )?jarvis[, ]+)+", "", text, flags=re.I
    )
    if "\n" in text or "\r" in text:
        return None
    text = re.sub(r"\s+", " ", text)
    if navigation := browser_shortcut(text):
        return navigation
    if name := commands.app_to_open(text):
        if path := pc_control.installed_app(name):

            def launch():
                try:
                    pc_control.launch_installed(path)
                    return f"Opened {name}."
                except OSError as exc:
                    return f"Could not launch {name}. {exc}"

            return Shortcut(f"Open {name}", launch)
    command = commands.ALIASES.get(text.casefold(), text.casefold())
    if command in commands.MEDIA:
        return Shortcut(command.capitalize(), getattr(pc_control, commands.MEDIA[command]))
    if match := re.fullmatch(r"search (?:the )?web(?: for)? (.+)", text, re.I):
        return Shortcut(f"Search the web for “{match[1]}”", partial(web.web_search, match[1]))
    return None
