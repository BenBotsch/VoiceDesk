"""What the customer wants, read from the conversation by the language model."""

import re
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any

from voicedesk.llm import LanguageModel

REQUESTS = ("information", "return", "cancel", "warranty", "delivery", "handover")
CONDITIONS = ("unused", "used", "unknown")
CAUSES = ("defect", "own_fault", "unknown")

_DIGITS = {
    word: str(value)
    for value, words in enumerate(
        ("null", "eins ein", "zwei zwo", "drei", "vier", "fünf", "sechs", "sieben", "acht", "neun")
    )
    for word in words.split()
}
_DIGIT = rf"(?:\d|{'|'.join(sorted(_DIGITS, key=len, reverse=True))})"
_RUN = re.compile(rf"\b{_DIGIT}(?:[\s,.\-]+{_DIGIT}){{2,}}\b", re.IGNORECASE)
_THOUSANDS = re.compile(r"\b(\d{2})\.(\d{3})\b")
_UNUSED = re.compile(
    r"""\b(?:unbenutzt|ungebraucht|ungenutzt|unverwendet|ungeöffnet|originalverpackt|neuwertig)\w*
    | \b(?:wie|noch|ganz)\s+neu\b
    | \b(?:nicht|nie|niemals)\b[^.,!?]*
      \b(?:benutzt|gebraucht|genutzt|verwendet|ausgepackt|geöffnet)\b
    """,
    re.IGNORECASE | re.VERBOSE,
)
_YES = re.compile(r"\W*(?:ja|jawohl|genau|richtig|korrekt|stimmt)\b", re.IGNORECASE)

SYSTEM = """Du liest das Gespräch eines Kunden mit der Hotline eines Werkzeughändlers und füllst \
ein Formular aus. Maßgeblich ist das letzte Anliegen des Kunden. Bestellnummer, Postleitzahl, \
Artikel und Zustand können aus früheren Nachrichten stammen. Erfinde nichts.

request:
- return: Der Kunde will einen Artikel aus einer eigenen Bestellung zurückgeben.
- cancel: Der Kunde will eine eigene Bestellung stornieren.
- warranty: Ein gekaufter Artikel des Kunden ist kaputt oder hat einen Mangel.
- delivery: Der Kunde fragt, wo seine Bestellung ist oder wann sie kommt.
- handover: Der Kunde wurde verletzt, droht mit Anwalt oder Klage, will seine Kundendaten löschen \
lassen oder verlangt einen Menschen.
- information: Jede andere Frage, auch allgemeine Fragen zu Regeln, Preisen und Produkten ohne \
eigenen Fall.

order_number: fünfstellige Bestellnummer oder null. postcode: fünfstellige Postleitzahl oder null.
item: der genannte Artikel in den Worten des Kunden oder null.
condition: unused, wenn der Artikel laut Kunde unbenutzt ist. used, wenn er benutzt wurde. Sonst \
unknown.
cause: own_fault, wenn der Schaden durch Sturz, Wasser oder falschen Gebrauch entstand. defect, \
wenn der Artikel laut Kunde von selbst ausfiel, nicht mehr angeht oder nachlässt. unknown bei \
beschädigt, kaputt, gebrochen oder gerissen ohne Angabe, wie es dazu kam."""


@dataclass(frozen=True, slots=True)
class Understanding:
    """The filled form."""

    request: str
    order_number: str | None = None
    postcode: str | None = None
    item: str | None = None
    condition: str = "unknown"
    cause: str = "unknown"


def _nullable() -> dict[str, Any]:
    return {"type": ["string", "null"]}


SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "request": {"type": "string", "enum": list(REQUESTS)},
        "order_number": _nullable(),
        "postcode": _nullable(),
        "item": _nullable(),
        "condition": {"type": "string", "enum": list(CONDITIONS)},
        "cause": {"type": "string", "enum": list(CAUSES)},
    },
    "required": ["request", "order_number", "postcode", "item", "condition", "cause"],
}


def join_digits(text: str) -> str:
    """Write numbers that were spoken digit by digit as one number."""

    def join(match: re.Match[str]) -> str:
        found = re.findall(_DIGIT, match[0], re.IGNORECASE)
        return "".join(_DIGITS.get(d.lower(), d) for d in found)

    return _THOUSANDS.sub(r"\1\2", _RUN.sub(join, text))


def _said(value: object, text: str) -> str | None:
    """``value`` as five digits, but only if the customer really said them."""
    digits = re.sub(r"\D", "", str(value or ""))
    return digits if len(digits) == 5 and digits in re.sub(r"\D", "", text) else None


def _said_unused(messages: Sequence[tuple[str, str]]) -> bool:
    """Whether the customer said that the item is unused, in own words or with a yes."""
    asked = False
    for speaker, words in messages:
        if speaker == "Kunde" and (_UNUSED.search(words) or (asked and _YES.match(words))):
            return True
        # The question of the rules for a return with an unknown condition.
        asked = speaker == "Assistent" and "unbenutzt?" in words
    return False


def understand(model: LanguageModel, messages: Sequence[tuple[str, str]]) -> Understanding:
    """Read the form from ``messages``, pairs of ``Kunde`` or ``Assistent`` and a text."""
    text = "\n".join(f"{speaker}: {words}" for speaker, words in messages)
    customer = " ".join(words for speaker, words in messages if speaker == "Kunde")
    form = model.complete(SYSTEM, text, SCHEMA)
    # A misheard word must not approve a return, so the model alone cannot claim "unused".
    condition = form["condition"]
    if condition == "unused" and not _said_unused(messages):
        condition = "unknown"
    return Understanding(
        request=form["request"],
        order_number=_said(form["order_number"], customer),
        postcode=_said(form["postcode"], customer),
        item=form["item"] or None,
        condition=condition,
        cause=form["cause"],
    )
