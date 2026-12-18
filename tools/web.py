import re
import urllib.parse
import webbrowser
from dataclasses import dataclass

import requests
from bs4 import BeautifulSoup


@dataclass(frozen=True)
class Result:
    title: str
    snippet: str
    url: str

    @property
    def host(self):
        return urllib.parse.urlsplit(self.url).hostname or ""


def publisher_excerpt(url, topic):
    """Read a fixed public reference when the search index misses the publisher."""
    response = requests.get(url, timeout=5, allow_redirects=False)
    response.raise_for_status()
    if response.status_code != 200:
        return None
    page = BeautifulSoup(response.content, "html.parser")
    for p in page.find_all("p"):
        body = " ".join(p.get_text(" ", strip=True).split())
        if topic.casefold() in body.casefold() and page.title:
            return Result(page.title.get_text(strip=True), body[:520], url)
    return None


def search_results(query, limit=3):
    """Keep provider links separate from untrusted text and never fetch result pages."""
    from ddgs import DDGS
    from ddgs.exceptions import DDGSException

    try:
        rows = DDGS(timeout=6).text(
            query, region="in-en", backend="startpage,duckduckgo,yahoo,brave", max_results=12
        )
    except DDGSException as exc:
        if "no results found" in str(exc).casefold():
            return []
        raise
    results = []
    seen = set()
    site = re.search(r"\bsite:([\w.-]+)", query, re.I)
    terms = re.findall(r'"([^"]+)"', query)
    for row in rows:
        url = (row.get("href") or "").strip()
        try:
            validate_url(url)
        except ValueError:
            continue
        title = " ".join((row.get("title") or "").split())[:180]
        body = " ".join((row.get("body") or "").split())[:520]
        if not title or not body or url in seen:
            continue
        result = Result(title, body, url)
        if result.host.endswith(".bing.com") and urllib.parse.urlsplit(url).path == "/aclick":
            continue
        if site and not ("." + result.host).endswith("." + site[1].lower()):
            continue
        if terms and any(term.casefold() not in (title + " " + body).casefold() for term in terms):
            continue
        results.append(result)
        seen.add(url)
    # Prefer pages mentioning the full subject over generic company landing pages.
    keywords = set(re.findall(r"\w{4,}", query.casefold())) - {
        "what",
        "where",
        "when",
        "which",
        "about",
        "please",
        "search",
        "site",
        "with",
        "from",
    }

    def relevance(result):
        text = (result.title + " " + result.snippet).casefold()
        return sum(word in text for word in keywords)

    if len(keywords) > 1:
        results.sort(key=relevance, reverse=True)
    return results[:limit]


def source_list(results):
    return "\n\nWeb sources\n" + "\n\n".join(
        f"[Web {i}] {r.title}\n{r.url}" for i, r in enumerate(results, 1)
    )


def web_search(query):
    try:
        results = search_results(query)
    except Exception:
        return "Could not reach the web search service. Try again in a moment."
    if not results:
        return "No matching web sources found. Try more specific search terms."
    summary = "\n\n".join(f"{r.snippet} [Web {i}]" for i, r in enumerate(results, 1))
    return summary + source_list(results)


def validate_url(url):
    parts = urllib.parse.urlsplit(url)
    if (
        parts.scheme not in {"http", "https"}
        or not parts.hostname
        or parts.username is not None
        or re.search(r"[\s\\]", url)
    ):
        raise ValueError("Enter an HTTP or HTTPS address without credentials.")


def open_url(url):
    try:
        validate_url(url)
        if not webbrowser.open(url):
            return "Could not open your browser."
        return f"Opened {url} in browser."
    except Exception as e:
        return f"Error opening url: {e}"


def scrape_page(url):
    try:
        validate_url(url)
        headers = {"User-Agent": "Mozilla/5.0"}
        response = requests.get(url, headers=headers, timeout=5)
        response.raise_for_status()
        soup = BeautifulSoup(response.text, "html.parser")
        text = soup.get_text(separator=" ", strip=True)
        return text[:3000]  # return first 3000 chars to avoid LLM context overflow
    except Exception as e:
        return f"Error scraping: {e}"


def youtube_search(query):
    try:
        # DuckDuckGo video search as a proxy for youtube search
        from ddgs import DDGS

        results = []
        for r in DDGS(timeout=6).videos(query, max_results=3):
            if "youtube.com" in r["content"]:
                results.append(f"Title: {r['title']}\nURL: {r['content']}\n")
        if not results:
            return f"No YouTube results found for {query}"
        return "".join(results)
    except Exception as e:
        return f"Error finding videos: {e}"


def play_youtube(query):
    try:
        # Just open the youtube search page with the query
        url = f"https://www.youtube.com/results?search_query={urllib.parse.quote(query)}"
        webbrowser.open(url)
        return f"Opened YouTube search for {query}"
    except Exception as e:
        return f"Error playing youtube: {e}"


def get_weather(city):
    try:
        url = f"https://wttr.in/{urllib.parse.quote(city)}?format=3"
        response = requests.get(url, timeout=8)
        response.raise_for_status()
        return response.text.strip()
    except Exception as e:
        return f"Error getting weather: {e}"


def wikipedia_summary(topic):
    try:
        topic_encoded = urllib.parse.quote(topic.replace(" ", "_"))
        url = f"https://en.wikipedia.org/api/rest_v1/page/summary/{topic_encoded}"
        response = requests.get(url, timeout=8, headers={"User-Agent": "JarvisLocalAssistant/1.0"})
        response.raise_for_status()
        data = response.json()
        extract = data.get("extract")
        page_url = data.get("content_urls", {}).get("desktop", {}).get("page", "")
        if not extract:
            return f"No Wikipedia summary found for {topic}."
        return f"{extract[:1200]}\n{page_url}"
    except Exception as e:
        return f"Error getting Wikipedia summary: {e}"


def open_netflix():
    return open_url("https://www.netflix.com")


def play_spotify(query):
    url = f"https://open.spotify.com/search/{urllib.parse.quote(query)}"
    webbrowser.open(url)
    return f"Opened Spotify search for {query}."
