import urllib.parse
import webbrowser

import requests
from bs4 import BeautifulSoup


def web_search(query):
    try:
        from duckduckgo_search import DDGS

        results = []
        with DDGS() as ddgs:
            for r in ddgs.text(query, max_results=3):
                results.append(f"Title: {r['title']}\nSnippet: {r['body']}\nURL: {r['href']}\n")
        if not results:
            return f"No results found for {query}"
        return "".join(results)
    except Exception as e:
        return f"Error searching: {e}"


def validate_url(url):
    parts = urllib.parse.urlsplit(url)
    if parts.scheme not in {"http", "https"} or not parts.hostname or parts.username:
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
        from duckduckgo_search import DDGS

        results = []
        with DDGS() as ddgs:
            for r in ddgs.videos(query, max_results=3):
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
