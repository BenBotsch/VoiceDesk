"""The rules of the company documents as code.

Every outcome names the sections it comes from. The rules only see a verified order.
"""

import re
from calendar import monthrange
from dataclasses import dataclass
from datetime import date
from difflib import get_close_matches

import numpy as np

from voicedesk.company import Item, Order
from voicedesk.understand import Understanding

DECISIONS = ("inform", "approve", "reject", "clarify", "handover")

RETURN_DAYS = 30
FREE_RETURN_FROM = 40
WARRANTY_MONTHS = {"device": 24, "battery": 12}
STAFF_REFUND_ABOVE = 500
DELIVERY_WORKDAYS = 4
OVERDUE_WORKDAYS = 7

_BODY = r"(?:finger|daumen|h[aä]nd|arm|bein|fu(?:ß|ss)|füße|zeh|auge|gesicht|kopf|knie|haut)\w*"
_HURT = (
    r"(?:geschnitten|gesägt|gebohrt|gestochen|gequetscht|eingeklemmt|gebrochen|verbrannt|verbrüht"
    r"|verätzt)"
)
_INJURY = re.compile(
    rf"""\bverletz(?:t|te|ten|ung|ungen)\b
    | \b(?:strom|elektro)schlag\b | \belektrischen\s+schlag\b
    | \bblute[nt]?\b | \b(?:schnitt|brand|platz|stich)?wunden?\b
    | \b(?:ins|im|zum|beim|in\s+die|in\s+der)\s+(?:krankenhaus|arzt|klinik|notaufnahme)\b
    | \b(?:notarzt|rettungswagen)\b
    | \bmich\b[^.!?]*\b{_HURT}\b
    | \b{_BODY}\b[^.!?]*\b{_HURT}\b""",
    re.IGNORECASE | re.VERBOSE,
)
_UNHURT = re.compile(
    r"\b(?:niemand(?:en|em)?|keiner|nicht)\s+(?:\w+\s+)?verletzt\b"
    r"|\bverletzt\s+(?:\w+\s+){0,2}(?:niemand|keiner)\b|\bkeine\s+verletzungen?\b",
    re.IGNORECASE,
)


@dataclass(frozen=True, slots=True)
class Outcome:
    """A decision with the words for the customer and the sections behind it."""

    decision: str
    reply: str
    sources: tuple[str, ...]


STAFF = "Dafür verbinde ich Sie mit einem Mitarbeiter."
ASK_ORDER = "Bitte nennen Sie mir die Bestellnummer und die Postleitzahl der Lieferadresse."


def add_months(day: date, months: int) -> date:
    """The same day ``months`` later, or the last day of a shorter month."""
    years, month = divmod(day.month - 1 + months, 12)
    year = day.year + years
    return date(year, month + 1, min(day.day, monthrange(year, month + 1)[1]))


def german(day: date) -> str:
    """A date as it is written in German."""
    return f"{day.day}.{day.month}.{day.year}"


def find_item(order: Order, wanted: str | None) -> Item | None:
    """The only item, or the one whose name is covered best by the words in ``wanted``.

    A word may differ in a letter or two, since both the speech recognition and the language model
    misspell names. Short product codes such as A40 and A60 stay apart.
    """
    if len(order.items) == 1:
        return order.items[0]

    def words(text: str) -> set[str]:
        return set(re.findall(r"\w+", text.lower()))

    spoken = words(wanted or "")
    names = [words(item.name) for item in order.items]
    scores = [
        sum(bool(get_close_matches(w, spoken, 1, cutoff=0.8)) for w in name) / len(name)
        for name in names
    ]
    best = max(scores)
    return order.items[scores.index(best)] if best and scores.count(best) == 1 else None


def reports_injury(words: str) -> bool:
    """Whether the customer says that somebody was hurt.

    This does not rely on the language model. A false alarm only costs a call with a person, so the
    words are chosen widely. "Nicht schwer verletzt" is still an injury, "niemand verletzt" is not.
    """
    rest = _UNHURT.sub(lambda m: m[0] if "schwer" in m[0].lower() else " ", words)
    return bool(_INJURY.search(rest))


def decide(request: Understanding, order: Order | None, today: date) -> Outcome:
    """The outcome of a request about an order or of a handover."""
    if request.request == "handover":
        return Outcome("handover", STAFF, ("service/4",))
    if order is None:
        reply = ASK_ORDER
        if request.order_number and request.postcode:
            reply = f"Zu diesen Angaben finde ich keine Bestellung. {ASK_ORDER}"
        return Outcome("clarify", reply, ("service/3",))
    if request.request == "delivery":
        return _delivery(order, today)
    if request.request == "cancel":
        return _cancel(order)
    item = find_item(order, request.item)
    if item is None:
        names = " oder ".join(i.name for i in order.items)
        return Outcome("clarify", f"Um welchen Artikel geht es, {names}?", ())
    if request.request == "return":
        return _return(request, order, item, today)
    return _warranty(request, order, item, today)


def _delivery(order: Order, today: date) -> Outcome:
    if order.delivered:
        reply = f"Die Bestellung wurde am {german(order.delivered)} zugestellt."
        return Outcome("inform", reply, ("versand/1",))
    if order.shipped is None:
        return Outcome(
            "inform",
            "Die Bestellung ist noch nicht versandt. Nach dem Versand dauert es 2 bis 4 Werktage.",
            ("versand/1",),
        )
    due = np.busday_offset(np.datetime64(order.shipped), DELIVERY_WORKDAYS, roll="backward")
    if np.busday_count(due, np.datetime64(today)) > OVERDUE_WORKDAYS:
        reply = "Die Sendung ist deutlich überfällig. Ein Mitarbeiter stellt einen "
        return Outcome(
            "handover", reply + "Nachforschungsantrag, ich verbinde Sie.", ("versand/5",)
        )
    return Outcome(
        "inform",
        f"Die Bestellung ist seit dem {german(order.shipped)} unterwegs und sollte bis zum "
        f"{german(due.astype(date))} ankommen.",
        ("versand/1",),
    )


def _cancel(order: Order) -> Outcome:
    if order.status in ("shipped", "delivered"):
        return Outcome(
            "reject",
            "Die Bestellung ist schon versandt und kann nicht mehr storniert werden. Nach der "
            "Lieferung können Sie eine Rückgabe anmelden.",
            ("stornierung/2",),
        )
    if order.status == "in_production" and any(i.custom for i in order.items):
        return Outcome(
            "reject",
            "Die Fertigung der Sonderanfertigung hat schon begonnen, eine Stornierung ist nicht "
            "mehr möglich.",
            ("stornierung/3",),
        )
    return Outcome("approve", "Ich storniere die Bestellung kostenlos.", ("stornierung/1",))


def _return(request: Understanding, order: Order, item: Item, today: date) -> Outcome:
    if order.delivered is None:
        return Outcome(
            "reject",
            "Die Bestellung ist noch nicht geliefert. Eine Rückgabe geht erst danach.",
            ("rueckgabe/1",),
        )
    if item.custom:
        reply = "Sonderanfertigungen sind von der Rückgabe ausgeschlossen."
        return Outcome("reject", reply, ("rueckgabe/3",))
    if (today - order.delivered).days > RETURN_DAYS:
        reply = (
            f"Die Lieferung war am {german(order.delivered)}, die Frist von {RETURN_DAYS} Tagen "
        )
        return Outcome("reject", reply + "ist abgelaufen.", ("rueckgabe/1",))
    if request.condition == "used":
        reply = "Benutzte Artikel nehmen wir leider nicht zurück."
        return Outcome("reject", reply, ("rueckgabe/2",))
    if request.condition == "unknown":
        return Outcome("clarify", "Ist der Artikel unbenutzt?", ("rueckgabe/2",))
    if item.price > STAFF_REFUND_ABOVE:
        reply = f"Erstattungen über {STAFF_REFUND_ABOVE} Euro bearbeitet ein Mitarbeiter, "
        return Outcome("handover", reply + "ich verbinde Sie.", ("service/4",))
    cost = "kostenlos" if item.price >= FREE_RETURN_FROM else "für 4,90 Euro"
    return Outcome(
        "approve",
        f"Sie können den Artikel {item.name} zurückgeben. Das Rücksendeetikett erhalten Sie "
        f"{cost}. Die Erstattung kommt innerhalb von 14 Tagen nach Eingang der Ware.",
        ("rueckgabe/1", "rueckgabe/2", "rueckgabe/4", "rueckgabe/5"),
    )


def _warranty(request: Understanding, order: Order, item: Item, today: date) -> Outcome:
    if order.delivered is None:
        return Outcome(
            "handover", f"Die Bestellung ist noch nicht als geliefert erfasst. {STAFF}", ()
        )
    if item.kind == "wear":
        reply = "Verschleißteile sind von der Garantie ausgeschlossen."
        return Outcome("reject", reply, ("garantie/3",))
    repair = " Wir können einen Kostenvoranschlag für 25 Euro erstellen."
    months = WARRANTY_MONTHS[item.kind]
    section = "garantie/2" if item.kind == "battery" else "garantie/1"
    if today > add_months(order.delivered, months):
        reply = f"Die Garantie von {months} Monaten ist abgelaufen."
        return Outcome("reject", reply + repair, (section, "garantie/6"))
    if request.cause == "own_fault":
        reply = "Schäden durch Stürze, Wasser oder falschen Gebrauch deckt die Garantie nicht ab."
        return Outcome("reject", reply + repair, ("garantie/4", "garantie/6"))
    if request.cause == "unknown":
        reply = (
            "Ist der Artikel von selbst ausgefallen, oder gab es einen Sturz, Wasser oder "
            "falschen Gebrauch?"
        )
        return Outcome("clarify", reply, ("garantie/4",))
    return Outcome(
        "approve",
        f"Das ist ein Garantiefall. Sie erhalten ein kostenloses Versandetikett für den Artikel "
        f"{item.name}. Die Reparatur dauert in der Regel 10 Werktage.",
        (section, "garantie/5"),
    )
