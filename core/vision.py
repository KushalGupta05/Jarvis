"""One-shot, local screen analysis. Never save screenshots to the chat database."""

import re
from io import BytesIO

from core.ollama_service import LocalModelError

SCREEN = re.compile(
    r"\b(?:(?:my|this|the|your|current|mere|meri|mera|apni|is)\s+(?:current\s+)?)?"
    r"(?:screen|display|monitor|desktop)\b|स्क्रीन|डिस्प्ले",
    re.I,
)
REQUEST = re.compile(
    r"^(?:analy[sz]e|describe|explain|inspect|review|scan|read|summari[sz]e|check|look at|"
    r"help me (?:understand|read|find)|tell me|identify|interpret|see|show me|find|"
    r"what(?:'s|s)?|where(?:'s|s)?|why|which|how (?:do|can) i|"
    r"(?:kya|ky[aā]) (?:hai|dikh|chal)|dekho)\b",
    re.I,
)
SCREEN_LOCATION = re.compile(
    r"\b(?:on|in|from|at|across)\s+(?:(?:my|the|this|your|current)\s+){0,2}"
    r"(?:screen|display|desktop|monitor)\b",
    re.I,
)


def question_for_screen(text):
    """Recognize requests to inspect the current view. Preserve the actual question."""
    if re.match(r"^screen\s*:", text, re.I):
        return (
            text.partition(":")[2].strip()
            or "Describe the visible screen and suggest the next step."
        )
    normalized = " ".join(text.casefold().replace("’", "'").split()).strip(" ,.!?।")
    if not SCREEN.search(normalized):
        return None
    normalized = re.sub(
        r"^(?:(?:(?:hey )?jarvis|please|can you|could you|would you|प्लीज)[, ]+)+", "", normalized
    )
    if re.search(r"\b(?:don't|do not|never|without)\b", normalized):
        return None
    if re.match(
        r"^(?:(?:mere|meri|mera|is|my|मेरी|मेरे|इस) )?(?:screen|स्क्रीन) "
        r"(?:samjhao|dekho|batao|padho|par|pe|mein|समझाओ|देखो|पर|पे|में)",
        normalized,
    ):
        return text
    if not REQUEST.match(normalized):
        return None
    if SCREEN_LOCATION.search(normalized) or re.match(
        r"^(?:analy[sz]e|describe|explain|inspect|review|scan|read|summari[sz]e|check|look at|see) "
        r"(?:(?:my|the|this|your|current|entire|whole) ){0,3}(?:screen|display|desktop|monitor)"
        r"(?:$|[,?]| (?:please|and|for|right now|now|contents|to|carefully)\b)",
        normalized,
    ):
        return text
    return None


def as_png(image):
    image.thumbnail((1440, 1000))
    buffer = BytesIO()
    image.convert("RGB").save(buffer, format="PNG")
    return buffer.getvalue()


def capture():
    from PIL import ImageGrab

    return as_png(ImageGrab.grab())


def review(pending, brain, question, capture_image):
    def analyze():
        try:
            brain.prepare_vision()
        except LocalModelError as exc:
            return f"I couldn't check the screen model. No snapshot was taken. {exc}"
        image = capture_image()
        return brain.read_only(question, image=image)

    return pending.request(
        "Share one snapshot of your primary display with local Qwen3.5? "
        "Hide private windows before confirming. Jarvis will not save the image.\n\n" + question,
        analyze,
    )
