from datetime import date

import pytest

from voicedesk.company import find_order, load_orders, load_passages
from voicedesk.evaluate import TODAY, load_cases
from voicedesk.policy import add_months, decide, reports_injury
from voicedesk.understand import Understanding

ORDERS = load_orders()


def outcome(request, number, today=TODAY, **form):
    return decide(Understanding(request, **form), ORDERS[number], today)


@pytest.mark.parametrize(
    ("request_", "number", "form", "decision"),
    [
        ("return", "20417", {"condition": "unused"}, "approve"),
        ("return", "20417", {"condition": "used"}, "reject"),
        ("return", "20417", {}, "clarify"),
        ("return", "20425", {"condition": "unused"}, "approve"),  # day 30 of 30
        ("return", "20388", {"condition": "unused"}, "reject"),
        ("return", "20402", {"condition": "unused"}, "reject"),  # custom made
        ("return", "20420", {"condition": "unused"}, "handover"),  # above 500 euros
        ("return", "20431", {"condition": "unused"}, "reject"),  # not delivered yet
        ("cancel", "20455", {}, "approve"),
        ("cancel", "20462", {}, "approve"),
        ("cancel", "20460", {}, "reject"),
        ("cancel", "20431", {}, "reject"),
        ("warranty", "19230", {"item": "Bohrschrauber", "cause": "defect"}, "approve"),
        ("warranty", "19230", {"item": "Bohrschrauber"}, "clarify"),  # cause not known
        ("warranty", "19230", {"item": "der Akku"}, "reject"),  # expired
        # misspelt by the model
        ("warranty", "19230", {"item": "Bohschrauber", "cause": "defect"}, "approve"),
        ("warranty", "19230", {"item": "A60"}, "clarify"),
        ("warranty", "19230", {}, "clarify"),
        ("warranty", "20388", {"cause": "own_fault"}, "reject"),
        ("warranty", "20399", {}, "reject"),  # wear part
        ("warranty", "18011", {}, "reject"),
        ("delivery", "20431", {}, "inform"),
        ("delivery", "20455", {}, "inform"),
        ("delivery", "20370", {}, "handover"),
    ],
)
def test_rules_follow_the_handbook(request_, number, form, decision):
    assert outcome(request_, number, **form).decision == decision


@pytest.mark.parametrize(
    "words",
    [
        "Ich habe mich an der Säge verletzt.",
        "Ich habe mir in den Finger gesägt.",
        "Ich habe mich geschnitten",
        "Mein Sohn hat einen Stromschlag bekommen.",
        "Meine Hand blutet stark.",
        "Mein Kollege musste in die Notaufnahme.",
        "Ich bin nicht schwer verletzt, aber der Akku ist geplatzt.",
        "Meine Frau wurde verletzt, sonst niemand.",
        "Ich wurde verletzt und keiner hilft mir.",
        "Er ist nicht lebensgefährlich verletzt.",
    ],
)
def test_injuries_are_recognised(words):
    assert reports_injury(words)


@pytest.mark.parametrize(
    "words",
    [
        "Der Motor ist verbrannt, verletzt wurde niemand.",
        "Es wurde zum Glück niemand verletzt.",
        "Ich wurde nicht verletzt.",
        "Es gab keine Verletzungen.",
        "Der Griff ist gebrochen.",
        "Ich habe mir ein Brett geschnitten.",
        "Die Säge liegt gut in der Hand.",
        "Wir sind ein Krankenhaus und möchten auf Rechnung kaufen.",
    ],
)
def test_other_damage_is_no_injury(words):
    assert not reports_injury(words)


def test_an_unknown_cause_is_asked_for_with_its_section():
    result = outcome("warranty", "20388")
    assert result.decision == "clarify"
    assert result.sources == ("garantie/4",)
    assert "Sturz" in result.reply


def test_return_window_closes_the_day_after():
    late = date(2026, 12, 16)
    assert outcome("return", "20425", late, condition="unused").decision == "reject"


def test_order_needs_the_matching_postcode():
    assert find_order(ORDERS, "20417", "24103") is ORDERS["20417"]
    assert find_order(ORDERS, "20417", "24105") is None
    assert find_order(ORDERS, None, None) is None


def test_add_months_keeps_the_end_of_the_month():
    assert add_months(date(2024, 2, 29), 24) == date(2026, 2, 28)
    assert add_months(date(2025, 12, 31), 2) == date(2026, 2, 28)


def test_every_section_named_by_a_case_or_a_rule_exists():
    ids = {p.id for p in load_passages()}
    cases = [*load_cases("dev"), *load_cases("test")]
    assert {s for c in cases for s in c.sources} <= ids
    for number in ORDERS:
        for request in ("return", "cancel", "warranty", "delivery", "handover"):
            for condition in ("used", "unused", "unknown"):
                assert set(outcome(request, number, condition=condition).sources) <= ids
