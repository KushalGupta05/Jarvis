"""Search with public topics or terms supplied by the user, never model-generated document text."""

import re
from datetime import date
from textwrap import shorten

from tools import web

LOCAL_ONLY = re.compile(
    r"\b(?:offline|(?:no|without|avoid|skip|don['’]?t use|do not use) (?:using )?(?:the )?(?:web|internet|online)"
    r"|(?:do not|don['’]?t) (?:search|browse|look up)|(?:document|pdf|file) only"
    r"|only (?:use |from )?(?:the |this )?(?:document|pdf|file|text))\b",
    re.I,
)
WEB = re.compile(
    r"\b(?:(?:search|check|use|browse|look (?:it )?up|verify|research) "
    r"(?:(?:on|in|using) )?(?:the )?(?:web|internet|net|google|online)"
    r"|(?:web|internet|online|google|external) search(?:es)?|look (?:this|it) up|fact[- ]?check"
    r"|(?:search|verify|check|find|research)\b.{0,60}\b(?:online|on (?:the )?(?:web|internet|google)))\b",
    re.I,
)
CURRENT = re.compile(
    r"\b(?:latest(?! (?:file|email|document|message|task|reminder|photo|download|screenshot|note)s?\b)"
    r"|recent news|current (?:price|rate|version|news|president|ceo|score|release)"
    r"|today['’]?s (?:news|price|headlines|score)|breaking news|live (?:score|price|results))\b",
    re.I,
)
ASSESS = re.compile(
    r"\b(?:valid(?:ity)?|useful(?:ness)?|worth|value|valuable|relevant|legit(?:imate)?|beneficial|genuine|"
    r"real|fake|authentic(?:ity)?|recognized|recognised|verify|verification|resume|cv|helpful)\b",
    re.I,
)
CREDENTIAL = re.compile(r"\b(?:certificat\w*|credential|diploma|certified|certify)\b", re.I)
# Only canonical public topics may leave a document automatically. Extra words,
# names, IDs, filenames and instructions in excerpts cannot alter these strings.
PROGRAMS = (
    (r"\btalent\s*next\b", '"TalentNext" Wipro', "wipro.com"),
    (
        r"\baws certified cloud practitioner\b",
        '"AWS Certified Cloud Practitioner"',
        "aws.amazon.com",
    ),
    (
        r"\baws certified solutions architect\b",
        '"AWS Certified Solutions Architect"',
        "aws.amazon.com",
    ),
    (r"\bazure fundamentals\b", '"Azure Fundamentals"', "learn.microsoft.com"),
    (r"\bgoogle data analytics\b", '"Google Data Analytics" certificate', "grow.google"),
    (r"\bcisco certified network associate\b|\bccna\b", '"CCNA" certification', "cisco.com"),
)
PUBLISHER_PAGES = {
    (
        "wipro.com",
        "TalentNext",
    ): "https://www.wipro.com/newsroom/press-releases/2019/wipro-partners-with-nasscom-to-unveil-futureskills-platform/",
}
MONTHS = (
    "January February March April May June July August September October November December".split()
)
MONTH_YEAR = re.compile(
    r"\b("
    + "|".join(word[:3] + "(?:" + word[3:] + ")?" for word in MONTHS)
    + r")\.?\s*,?\s+((?:19|20)\d\d)\b",
    re.I,
)


def calendar_facts(context, today=None):
    today = today or date.today()
    facts = []
    for month, year in MONTH_YEAR.findall(context):
        number = next(i for i, m in enumerate(MONTHS, 1) if m.lower().startswith(month.lower()))
        delta = (int(year) - today.year) * 12 + number - today.month
        relation = "in the past" if delta < 0 else "in the future" if delta else "this month"
        fact = f"{MONTHS[number - 1]} {year} is {relation}."
        if fact not in facts:
            facts.append(fact)
        if len(facts) == 8:
            break
    return " ".join(facts)


def course_assessment(question, context):
    """Keep date arithmetic and the limits of credential verification out of model guesses."""
    if not (CREDENTIAL.search(context) and ASSESS.search(question)):
        return ""
    if re.search(
        r"\b(?:summari[sz]e|translate|rewrite|draft|write|extract|compare|list)\b", question, re.I
    ):
        return ""
    if not re.search(r"\b(?:complet(?:ed|ion)|course|training)\b", context, re.I):
        return ""
    if re.search(r"\b(?:expir\w+|valid (?:until|through|till))\b", context, re.I):
        return ""
    advice = []
    if re.search(
        r"\b(?:useful\w*|worth|valu\w*|relevant|beneficial|resume|cv|helpful)\b", question, re.I
    ):
        course = re.search(
            r"\b(?:course|training|program(?:me)?) (?:on|in) [“'\"]?([\w +#&-]{2,65}?)"
            r"(?=\s+(?:from|during|between|conducted|held|for|by|in|on|with)\b|[”'\",.()]|$)",
            context,
            re.I,
        )
        subject = course[1].strip() if course else "this subject"
        advice.append(
            f"It can help when the role calls for {subject}. List it under Training with the "
            "provider and course name. Pair it with a project that shows what you can build."
        )
    if dates := calendar_facts(context):
        advice.append(
            f"As of {date.today():%d %B %Y}, {dates} A course end date is not an expiry date."
        )
    advice.append(
        "Public program information cannot verify an individual certificate. For proof of "
        "authenticity, use the issuer’s verification link or contact the issuer directly."
    )
    return "\n\n".join(advice)


def document_query(question, context):
    """Return None for local reading, empty terms when a public topic is missing."""
    if LOCAL_ONLY.search(question):
        return None
    explicit = WEB.search(question) or re.search(r"\b(?:look up|search for)\b", question, re.I)
    credential = CREDENTIAL.search(context)
    if not (explicit or CURRENT.search(question) or (credential and ASSESS.search(question))):
        return None
    # Honor a specific typed search even if the attachment describes another subject.
    if explicit or CURRENT.search(question):
        terms = (question[explicit.end() :] if explicit else question).strip(" :,.?!")
        terms = re.sub(r"^(?:about|for|on)\s+", "", terms, flags=re.I)
        if (
            terms
            and len(terms) <= 180
            and not re.search(
                r"\b(?:this|my|it|that|the document|the certificate|me|tell)\b|^(?:and|for|about)\b|@|[\\/]|"
                r"\b(?:id|number|holder|recipient)\b|\d{5,}",
                terms,
                re.I,
            )
        ):
            return terms, ""
    for pattern, query, domain in PROGRAMS:
        if re.search(pattern, context, re.I):
            if re.search(r"\bjava\s+full\s*stack\b", context, re.I):
                query += " Java Full Stack training"
            return query, domain
    return ("", "") if explicit or CURRENT.search(question) else None


def lookup(query, domain):
    if domain:
        topic = re.search(r'"([^"]+)"', query)[1]
        try:
            official = web.search_results(f'site:{domain} "{topic}"', limit=1)
        except Exception:
            official = []
        if official:
            return official
        if url := PUBLISHER_PAGES.get((domain, topic)):
            try:
                if source := web.publisher_excerpt(url, topic):
                    return [source]
            except OSError:
                pass
    return web.search_results(query)


def answer(question, brain, query, *, domain="", context="", footer="", assessment=""):
    if not query:
        return (
            "Which public topic should I search for? Try ‘Search web for’ followed by "
            "the course or organization name. The attachment stays local."
        )
    brain.status("searching")
    failure = "I found no matching web sources. Try a different public topic."
    try:
        results = lookup(query, domain)
    except Exception:
        results = []
        failure = "Could not reach the web search service. Try again in a moment."
    finally:
        brain.status("thinking")
    if not results:
        if assessment:
            return (
                failure
                + "\n\nFrom the document alone, "
                + assessment[:1].lower()
                + assessment[1:]
                + footer
            )
        return failure
    excerpts = "\n".join(
        f"[Web {i}] {r.host} | {r.title}\n{r.snippet}" for i, r in enumerate(results, 1)
    )
    sources = web.source_list(results)
    if assessment:
        source = results[0]
        evidence = shorten(source.snippet, width=200, placeholder="…")
        return f"{assessment}\n\n**Web excerpt** [Web 1]\n{evidence}" + footer + sources
    try:
        reply = brain.read_only(question, context=context, web_context=excerpts)
    except (ConnectionError, RuntimeError):
        return (
            "I found web results, but the local model could not summarize them.\n"
            + excerpts
            + sources
        )
    return reply + footer + sources
