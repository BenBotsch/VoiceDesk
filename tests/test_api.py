import pytest
from fastapi.testclient import TestClient
from test_agent import Model, agent

from voicedesk.api import MAX_AUDIO, create_app
from voicedesk.evaluate import TODAY
from voicedesk.llm import ModelError

FORM = {"request": "cancel", "order_number": "20455", "postcode": "80331"}


def speak(text, path):
    path.write_bytes(b"RIFF")
    return path


@pytest.fixture
def client():
    app = create_app(
        agent(Model(FORM)), TODAY, lambda audio: "20455 stornieren, Postleitzahl 80331", speak
    )
    return TestClient(app)


def test_page_is_served(client):
    assert "VoiceDesk" in client.get("/").text


def test_spoken_request_is_decided_and_cited(client):
    body = client.post("/api/turn", files={"audio": ("a.webm", b"x")}).json()
    assert body["decision"] == "approve"
    assert body["sources"][0]["id"] == "stornierung/1"
    assert body["audio"] == "UklGRg=="


def test_session_keeps_the_details(client):
    first = client.post("/api/turn", data={"words": "Stornieren bitte"}).json()
    assert first["decision"] == "clarify"
    data = {"words": "20455 und 80331", "session": first["session"]}
    second = client.post("/api/turn", data=data).json()
    assert second["session"] == first["session"]
    assert second["decision"] == "approve"


def test_bad_input_is_refused(client):
    assert client.post("/api/turn", data={"words": " "}).status_code == 422
    assert client.post("/api/turn", data={"words": "x" * 1001}).status_code == 422
    big = {"audio": ("a.webm", b"x" * (MAX_AUDIO + 1))}
    assert client.post("/api/turn", files=big).status_code == 413
    assert client.get("/", headers={"host": "example.org"}).status_code == 400


def test_a_failed_model_is_reported_and_the_session_goes_on():
    class Flaky(Model):
        down = False

        def complete(self, system, user, schema):
            if self.down:
                raise ModelError("Ollama is not reachable")
            return super().complete(system, user, schema)

    model = Flaky(FORM)
    client = TestClient(create_app(agent(model), TODAY, lambda audio: ""))
    session = client.post("/api/turn", data={"words": "Stornieren bitte"}).json()["session"]
    data = {"words": "20455 und 80331", "session": session}
    model.down = True
    failed = client.post("/api/turn", data=data)
    assert failed.status_code == 503
    assert failed.json() == {"detail": "language model not available"}
    model.down = False
    again = client.post("/api/turn", data=data).json()
    assert again["session"] == session
    assert again["decision"] == "approve"
    assert model.prompts[-1].count("20455 und 80331") == 1


def test_missing_voice_leaves_the_text(caplog):
    def broken(text, path):
        raise RuntimeError("no piper")

    app = create_app(agent(Model(FORM)), TODAY, lambda audio: "", broken)
    body = TestClient(app).post("/api/turn", data={"words": "20455, 80331"}).json()
    assert body["audio"] is None
    assert body["reply"]
    assert "no piper" in caplog.text


def test_only_the_own_page_may_send_a_turn(client):
    def send(origin):
        headers = {"origin": origin}
        return client.post("/api/turn", data={"words": "Stornieren"}, headers=headers)

    assert send("http://testserver").status_code == 200
    for origin in ("http://example.org", "http://localhost:3000", "null"):
        assert send(origin).status_code == 403
    # The real page is served with a port, which belongs to its origin.
    client.base_url = "http://127.0.0.1:8010"
    assert send("http://127.0.0.1:8010").status_code == 200
