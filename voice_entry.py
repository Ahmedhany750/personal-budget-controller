"""Parse a dictated transaction draft and delegate audio capture to Android."""
from dataclasses import dataclass
from datetime import date, timedelta
from decimal import Decimal
import re

from ledger import piastres
from locale_ui import translate as tr


@dataclass(frozen=True)
class VoiceDraft:
    description: str
    amount: str | None = None
    kind: str | None = None
    day: date | None = None


LANGUAGES = {"English": "en-GB", "Egyptian Arabic": "ar-EG", "French": "fr-FR"}

NUMBER = r"[0-9٠-٩۰-۹]+(?:[,٬][0-9٠-٩۰-۹]{3})*(?:[.,٫][0-9٠-٩۰-۹]{1,2})?"
CURRENCY = r"(?:EGP\b|Egyptian pounds?\b|pounds?\b|livres?(?:\s+égyptiennes?)?\b|جنيه(?:ًا|ات)?|جنيها)"
AMOUNT = re.compile(rf"{CURRENCY}\s*({NUMBER})|({NUMBER})\s*{CURRENCY}", re.IGNORECASE)
INCOME = re.compile(r"\b(?:income|received|earned|salary|revenu|reçu|reçue|gagné|salaire)\b|(?:دخل|استلمت|قبضت|راتب)", re.IGNORECASE)
EXPENSE = re.compile(r"\b(?:expense|spent|paid|bought|dépensé|payé|acheté|dépense)\b|(?:مصروف|دفعت|صرفت|اشتريت)", re.IGNORECASE)
RELATIVE = re.compile(r"\b(?:today|yesterday|hier|aujourd['’]hui)\b|النهارده|النهاردة|اليوم|امبارح|مبارح|أمس", re.IGNORECASE)
DATE = re.compile(r"\b\d{4}-\d{2}-\d{2}\b")
LEADING = re.compile(r"^(?:on|for|at|pour|sur|chez|على|في|مقابل)\s+", re.IGNORECASE)


def parse_draft(transcript, today=None):
    today = today or date.today()
    description = transcript.strip()
    dates = DATE.findall(description)
    relative = RELATIVE.findall(description)
    day = None
    if len(dates) == 1 and not relative:
        try:
            day = date.fromisoformat(dates[0])
        except ValueError:
            pass
        else:
            description = DATE.sub("", description)
    elif len(relative) == 1 and not dates:
        yesterday = relative[0].casefold() in ("yesterday", "hier", "امبارح", "مبارح", "أمس")
        day = today - timedelta(days=int(yesterday))
        description = RELATIVE.sub("", description)
    incoming, outgoing = bool(INCOME.search(description)), bool(EXPENSE.search(description))
    kind = ("Income" if incoming else "Expense") if incoming != outgoing else None
    if kind:
        description = re.sub(r"^(?:j['’]ai|j'ai|j’ai|je)\s+", "", description, flags=re.IGNORECASE)
        description = (INCOME if incoming else EXPENSE).sub("", description, count=1).strip()
    matches = list(AMOUNT.finditer(description))
    if not matches and re.match(rf"^{NUMBER}(?:\s|$)", description):
        matches = list(re.finditer(rf"^{NUMBER}", description))
    amount = None
    if len(matches) == 1:
        match = matches[0]
        raw = "".join(match.groups(default="")) or match.group()
        try:
            if "," in raw and len(raw.rsplit(",", 1)[1]) in (1, 2) and "." not in raw:
                integer, fraction = raw.rsplit(",", 1)
                raw = integer.replace(",", "") + "." + fraction
            value = piastres(raw.replace(",", "").replace("٬", ""))
        except ValueError:
            pass
        else:
            amount = f"{Decimal(value).scaleb(-2):.2f}"
            description = (description[:match.start()] + " " + description[match.end():]).strip()
    description = LEADING.sub("", " ".join(description.split())).strip(" .,:")
    return VoiceDraft(description or transcript.strip(), amount, kind, day)


def dictate(language, callback):
    from android import activity
    from jnius import autoclass

    recognizer = autoclass("android.speech.RecognizerIntent")
    intent_class = autoclass("android.content.Intent")
    host = autoclass("org.kivy.android.PythonActivity").mActivity
    request_code = 4813
    intent = intent_class(recognizer.ACTION_RECOGNIZE_SPEECH)
    intent.putExtra(recognizer.EXTRA_LANGUAGE_MODEL, recognizer.LANGUAGE_MODEL_FREE_FORM)
    intent.putExtra(recognizer.EXTRA_PREFER_OFFLINE, True)
    intent.putExtra(recognizer.EXTRA_LANGUAGE, LANGUAGES[language])
    intent.putExtra(recognizer.EXTRA_PROMPT, tr("Say an amount and description"))

    def result(code, status, response):
        if code != request_code:
            return
        activity.unbind(on_activity_result=result)
        if status != -1 or response is None:
            callback(None, "Voice entry cancelled.")
            return
        alternatives = response.getStringArrayListExtra(recognizer.EXTRA_RESULTS)
        if alternatives is None or alternatives.isEmpty():
            callback(None, "No speech detected. Try again.")
        else:
            callback(str(alternatives.get(0)), None)

    activity.bind(on_activity_result=result)
    try:
        host.startActivityForResult(intent, request_code)
    except Exception:
        activity.unbind(on_activity_result=result)
        callback(None, "Speech recognition is unavailable on this device.")
