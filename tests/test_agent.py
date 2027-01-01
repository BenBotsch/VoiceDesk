import pytest

from voicedesk.agent import Agent, Conversation, find_evidence, numbers, unsupported
from voicedesk.company import load_orders, load_passages
from voicedesk.evaluate import TODAY
from voicedesk.llm import ModelError
from voicedesk.search import Search
from voicedesk.understand import SCHEMA, join_digits

FORM = {
    "request": "information",
    "order_number": None,
    "postcode": None,
    "item": None,
    "condition": "unknown",
    "cause": "unknown",
}


class Embedder:
    """Counts a few words, which is enough to rank sections."""

    def embed(self, texts):
        words = ("rückgabe", "versand", "garantie", "zahlung", "storn")
        return [[0.1, *(float(t.lower().count(w)) for w in words)] for t in texts]


class Model:
    """Returns the prepared form, the prepared answer and the number of the evidence."""

    def __init__(self, form, answer=None, sentence=1):
        self.form, self.answer, self.prompts = FORM | form, answer, []
        self.sentence = sentence

    def complete(self, system, user, schema):
        self.prompts.append(user)
        if "sentence" in schema["properties"]:
            return {"sentence": self.sentence}
        return self.form if schema is SCHEMA else self.answer


def agent(model, decider="rules"):
    return Agent(model, Search(load_passages(), Embedder()), load_orders(), decider)


def test_rules_decide_without_asking_the_model_for_a_decision():
    form = {"request": "cancel", "order_number": "20455", "postcode": "80331"}
    model = Model(form)
    turn = agent(model).answer(Conversation(), "Storniere 2 0 4 5 5, PLZ 80331", TODAY)
    assert turn.heard == "Storniere 20455, PLZ 80331"
    assert turn.outcome.decision == "approve"
    assert len(model.prompts) == 1


def test_an_order_number_the_customer_never_said_is_dropped():
    model = Model({"request": "cancel", "order_number": "20455", "postcode": "80331"})
    turn = agent(model).answer(Conversation(), "Storniere meine Bestellung", TODAY)
    assert turn.order is None
    assert turn.outcome.decision == "clarify"


def test_an_injury_goes_to_a_person_without_the_model():
    model = Model({"request": "warranty"})
    turn = agent(model).answer(Conversation(), "Ich habe mich an der Säge verletzt.", TODAY)
    assert (turn.outcome.decision, turn.outcome.sources) == ("handover", ("service/4",))
    assert model.prompts == []


@pytest.mark.parametrize("failing_call", [1, 2])
def test_a_failed_turn_leaves_the_conversation_unchanged(failing_call):
    class Broken(Model):
        def complete(self, system, user, schema):
            answer = super().complete(system, user, schema)
            if len(self.prompts) == failing_call:
                raise ModelError("gone")
            return answer

    talk = Conversation([("Kunde", "Guten Tag"), ("Assistent", "Guten Tag")])
    before = list(talk.messages)
    with pytest.raises(ModelError):
        agent(Broken({})).answer(talk, "Was kostet der Versand?", TODAY)
    assert talk.messages == before


def test_details_from_earlier_messages_count():
    talk = Conversation()
    model = Model({"request": "return"})
    agent(model).answer(talk, "Rückgabe von Bestellung 20417, 24103", TODAY)
    form = {
        "request": "return",
        "order_number": "20417",
        "postcode": "24103",
        "condition": "unused",
    }
    turn = agent(Model(form)).answer(talk, "Ja, unbenutzt.", TODAY)
    assert turn.outcome.decision == "approve"
    assert len(talk.messages) == 4


@pytest.mark.parametrize(
    "answer",
    [
        {"decision": "inform", "sources": ["erfunden/1"], "reply": "Ja."},
        {"decision": "inform", "sources": [], "reply": "Ja."},
        {"decision": "inform", "sources": ["rueckgabe/1"], "reply": "Sie haben 95 Tage."},
        {"decision": "approve", "sources": [], "reply": "Ist genehmigt."},
    ],
)
def test_answers_without_evidence_go_to_staff(answer):
    turn = agent(Model({}, answer)).answer(Conversation(), "Frage zur Rückgabe", TODAY)
    assert turn.outcome.decision == "handover"
    assert turn.outcome.reply.startswith("Das kann ich nicht sicher")


def test_answers_with_evidence_pass():
    answer = {"decision": "inform", "sources": ["rueckgabe/1"], "reply": "Sie haben 30 Tage."}
    turn = agent(Model({}, answer)).answer(Conversation(), "Frage zur Rückgabe", TODAY)
    assert turn.outcome.decision == "inform"
    assert turn.outcome.sources == ("rueckgabe/1",)


def test_an_answer_that_no_sentence_backs_goes_to_staff():
    answer = {"decision": "inform", "sources": ["rueckgabe/1"], "reply": "Das gibt es nicht."}
    model = Model({}, answer, sentence=0)
    turn = agent(model).answer(Conversation(), "Vermieten Sie Werkzeuge?", TODAY)
    assert (turn.outcome.decision, turn.outcome.sources) == ("handover", ())
    assert "Das gibt es nicht." not in model.prompts[-1]


def test_evidence_is_a_sentence_of_the_cited_sections():
    cited = [p for p in load_passages() if p.id == "rueckgabe/1"]
    model = Model({}, sentence=2)
    talk = [("Kunde", "Hallo"), ("Assistent", "Guten Tag"), ("Kunde", "Ab wann zählt die Frist?")]
    assert find_evidence(model, talk, cited) == "Maßgeblich ist der Tag der Zustellung."
    assert "2. Rückgabe: Frist: Maßgeblich" in model.prompts[0]
    assert model.prompts[0].endswith(
        "Kunde: Hallo\n\nAssistent: Guten Tag\n\nFrage: Ab wann zählt die Frist?"
    )


def test_model_as_decider_sees_the_order_but_not_the_postcode():
    form = {"request": "cancel", "order_number": "20455", "postcode": "80331"}
    answer = {"decision": "approve", "sources": ["stornierung/1"], "reply": "Storniert."}
    model = Model(form, answer)
    turn = agent(model, "model").answer(Conversation(), "20455 stornieren, 80331", TODAY)
    assert turn.outcome.decision == "approve"
    assert "Bestellung 20455, Nummer und Postleitzahl sind geprüft" in model.prompts[1]
    assert '"status": "processing"' in model.prompts[1]
    assert "2026-12-15" in model.prompts[1]
    assert len(model.prompts) == 2


def test_unknown_decider_is_refused():
    with pytest.raises(ValueError, match="unknown decider"):
        agent(Model({}), "coin")


def test_decisions_may_name_numbers_the_model_worked_out():
    given = load_passages()[:1]
    answer = {"decision": "reject", "sources": [given[0].id], "reply": "Seit 54 Tagen."}
    assert unsupported(answer, given, "") is None


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("9,90 Euro bis 12:00 Uhr", {9.9, 12.0}),
        ("am 7.12.2026", {7.0, 12.0, 2026.0}),
        ("keine", set()),
    ],
)
def test_numbers(text, expected):
    assert numbers(text) == expected


@pytest.mark.parametrize(
    ("spoken", "written"),
    [
        ("zwei null vier eins sieben", "20417"),
        ("2-0-4-1-7", "20417"),
        ("Nummer 20.417", "Nummer 20417"),
        ("zwei Regale", "zwei Regale"),
        ("ein zwei Tage", "ein zwei Tage"),
    ],
)
def test_join_digits(spoken, written):
    assert join_digits(spoken) == written


RETURN = {"request": "return", "order_number": "20417", "postcode": "24103", "condition": "unused"}


@pytest.mark.parametrize(
    ("words", "decision"),
    [
        ("Er ist unbenutzt.", "approve"),
        ("Den unbenutzten Bohrschrauber.", "approve"),
        ("Ich habe ihn noch nie benutzt.", "approve"),
        ("Er ist nicht ausgepackt.", "approve"),
        ("Er ist noch originalverpackt.", "approve"),
        ("Er ist unmützt.", "clarify"),
        ("Ja, bitte zurück.", "clarify"),
        ("Er geht nicht, ich habe ihn benutzt.", "clarify"),
    ],
)
def test_unused_counts_only_if_the_customer_said_it(words, decision):
    text = f"Rückgabe, Bestellung 20417, 24103. {words}"
    turn = agent(Model(RETURN)).answer(Conversation(), text, TODAY)
    assert turn.outcome.decision == decision


@pytest.mark.parametrize(
    ("reply", "decision"),
    [("Ja, genau.", "approve"), ("Stimmt.", "approve"), ("Unmützt.", "clarify")],
)
def test_a_yes_answers_the_question_for_the_condition(reply, decision):
    talk = Conversation()
    assistant = agent(Model(RETURN))
    first = assistant.answer(talk, "Rückgabe, Bestellung 20417, 24103", TODAY)
    assert first.outcome.reply == "Ist der Artikel unbenutzt?"
    assert assistant.answer(talk, reply, TODAY).outcome.decision == decision
    # The answer still counts one message later.
    assert assistant.answer(talk, "Danke.", TODAY).outcome.decision == decision
