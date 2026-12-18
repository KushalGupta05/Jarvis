"""Deterministic English and Hinglish commands. Keep the user's task text intact."""

import re

WORDS = {
    "नो": "9",
    "ek": "1",
    "do": "2",
    "teen": "3",
    "chaar": "4",
    "char": "4",
    "paanch": "5",
    "panch": "5",
    "chhe": "6",
    "saat": "7",
    "aath": "8",
    "nau": "9",
    "das": "10",
    "pandrah": "15",
    "bees": "20",
    "tees": "30",
    "aadha": "30",
    "एक": "1",
    "दो": "2",
    "तीन": "3",
    "चार": "4",
    "पांच": "5",
    "पाँच": "5",
    "छह": "6",
    "सात": "7",
    "आठ": "8",
    "नौ": "9",
    "दस": "10",
    "बीस": "20",
}
NUMBER = r"(?:\d{1,4}|" + "|".join(WORDS) + ")"
RELATIVE = re.compile(
    rf"(?P<count>{NUMBER})\s*(?P<unit>minutes?|mins?|ghant[ae]|hours?|hrs?|din|days?|मिनट|घंटे|घंटा|दिन)"
    r"\s+(?:ke baad|baad|mein|me|में|बाद|के बाद)(?=\s|$)",
    re.I,
)
CLOCK = re.compile(
    rf"(?:(?P<day>kal|aaj|कल|आज|tomorrow|today)\s+)?"
    rf"(?:(?P<part>subah|subha|shaam|sham|raat|dopahar|सुबह|शाम|रात|दोपहर)\s+)?"
    rf"(?P<hour>{NUMBER})(?:[:.](?P<minute>\d\d))?\s*(?P<ampm>am|pm)?\s*(?:baje|bajey|बजे)(?=\s|$)",
    re.I,
)
REMIND = re.compile(
    r"(?:yaad dila(?:na| dena| do|o)?|याद दिला(?:ना| देना| दो|ओ)?|reminder (?:laga|set kar)(?:na| do| dena)?)$",
    re.I,
)
PLAN_SPLIT = re.compile(r"\s+(?:and then|then|aur phir|phir|fir|फिर)\s+|\s*;\s+", re.I)


def number(word):
    return int(WORDS.get(word.casefold(), word))


def normalize(phrase):
    text = re.sub(r"^(?:(?:hey )?jarvis|please|प्लीज)[, ]+", "", phrase.strip(), flags=re.I)
    return text.rstrip(" .?!।")


def reminder(phrase):
    text = normalize(phrase)
    english = re.fullmatch(
        r"(?:remind me to|set a reminder to)\s+(.+?)\s+"
        r"(in \d+\s*\w+|(?:today|tomorrow)(?: at)? .+|at .+)",
        text,
        re.I,
    )
    if english:
        return english[1], re.sub(r"\bat\s+", "", english[2], flags=re.I)
    marker = REMIND.search(text)
    if not marker:
        return None
    content = text[: marker.start()].strip()
    # Whisper sometimes transcribes “कल सुबह नौ बजे” this way.
    content = re.sub(r"^खल (?=सुबह|शाम|रात|दोपहर)", "कल ", content)
    if match := RELATIVE.search(content):
        unit = match["unit"].casefold()
        count = number(match["count"])
        if unit.startswith(("h", "gh", "घ")):
            units = "minutes" if match["count"].casefold() == "aadha" else "hours"
        elif unit.startswith(("d", "दिन")):
            units = "days"
        else:
            units = "minutes"
        when = f"in {count} {units}"
    elif match := CLOCK.search(content):
        day = (match["day"] or "").casefold()
        day = "tomorrow " if day in {"tomorrow", "kal", "कल"} else "today " if day else ""
        part = (match["part"] or "").casefold()
        suffix = (match["ampm"] or "").casefold()
        if part:
            inferred = "am" if part in {"subah", "subha", "सुबह"} else "pm"
            if suffix and suffix != inferred:
                raise ValueError("Please check am or pm for the reminder.")
            suffix = inferred
        hour = number(match["hour"])
        if 1 <= hour <= 12 and not suffix:
            raise ValueError("Please specify subah, shaam, am or pm for the reminder.")
        when = f"{day}{hour}:{match['minute'] or '00'}{suffix}"
    else:
        raise ValueError("Include a time, for example ‘Kal subah 9 baje meeting yaad dilana’.")
    task = (content[: match.start()] + " " + content[match.end() :]).strip(" ,")
    task = re.sub(r"^(?:mujhe|mujko|mujhko|मुझे)\s+", "", task, flags=re.I).strip()
    return task, when


ALIASES = {
    "mere tasks dikhao": "my tasks",
    "mere reminders dikhao": "my reminders",
    "tasks dikhao": "my tasks",
    "reminders dikhao": "my reminders",
    "समय बताओ": "time",
    "time batao": "time",
    "kitne baje hain": "time",
    "system status dikhao": "system status",
    "screenshot lo": "take a screenshot",
    "स्क्रीनशॉट लो": "take a screenshot",
    "agla gaana chalao": "next track",
    "agla gana chalao": "next track",
    "अगला गाना चलाओ": "next track",
    "pichla gaana chalao": "previous track",
    "पिछला गाना चलाओ": "previous track",
    "gaana roko": "pause media",
    "गाना रोको": "pause media",
}
MEDIA = {
    "next track": "next_track",
    "previous track": "previous_track",
    "pause media": "pause_media",
}
APPS = {
    "chrome": "chrome",
    "क्रोम": "chrome",
    "notepad": "notepad",
    "calculator": "calculator",
    "vs code": "Visual Studio Code",
    "vscode": "Visual Studio Code",
    "spotify": "Spotify",
}


def app_to_open(text):
    match = re.fullmatch(r"(?:open|launch) (.+)|(.+?) (?:kholo|khol do|खोलो|खोल दो)", text, re.I)
    if match:
        return APPS.get((match[1] or match[2]).casefold())
    return None


def steps(text):
    # Do not split code, quoted content or language questions into commands.
    if re.search(r"""["`“”]|(?<!\w)'[^']+'(?!\w)""", text) or re.match(
        r"(?:run|execute|type|write|explain|translate|summarize|search|ask document|screen:)\b",
        text,
        re.I,
    ):
        return []
    parts = [s.strip(" ,") for s in PLAN_SPLIT.split(text)]
    if len(parts) < 2:
        return []
    if len(parts) > 5 or not all(parts):
        raise ValueError("Use between two and five non-empty steps.")
    return parts


def literal_action(text):
    """Keep user-provided commands and paths out of model generation."""
    text = re.sub(r"^(?:(?:hey )?jarvis|please)[, ]+", "", text.strip(), flags=re.I)
    if re.fullmatch(r"clear (?:saved )?memory[.!]?", text, re.I):
        return "clear_memory", {}
    if match := re.fullmatch(
        r"(?:run|execute) (python|powershell|terminal)(?:\s*:\s*|\s+)(.+)", text, re.I | re.S
    ):
        if match[1].casefold() == "python":
            return "run_python", {"code": match[2]}
        return "run_terminal", {"command": match[2]}
    if match := re.fullmatch(r"type(?: text)?(?:\s*:\s*|\s+)(.+)", text, re.I | re.S):
        return "type_text", {"text": match[1]}
    if match := re.fullmatch(r"press(?: key)?\s+([\w+ -]+)", text, re.I):
        return "press_key", {"key": match[1].strip()}
    if match := re.fullmatch(
        r"(?:delete|remove|recycle) (?:the )?(?:file|folder|directory)\s+(.+)", text, re.I
    ):
        return "delete_file", {"path": match[1].strip().strip('"')}
    if match := re.fullmatch(r"overwrite (?:file )?(.+?) with (.+)", text, re.I | re.S):
        return "overwrite_file", {"path": match[1].strip().strip('"'), "content": match[2]}
    return None
