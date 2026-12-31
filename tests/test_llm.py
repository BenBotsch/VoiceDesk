import httpx
import pytest

from voicedesk import cli
from voicedesk.llm import ModelError, Ollama


def ollama(respond):
    return Ollama(transport=httpx.MockTransport(respond))


def refuse(request):
    raise httpx.ConnectError("connection refused")


def test_the_answer_is_read_as_json():
    model = ollama(lambda _: httpx.Response(200, json={"message": {"content": '{"a": 1}'}}))
    assert model.complete("", "", {}) == {"a": 1}


@pytest.mark.parametrize(
    "respond",
    [
        refuse,
        lambda _: httpx.Response(404, json={"error": "model not found"}),
        lambda _: httpx.Response(200, text="not json"),
        lambda _: httpx.Response(200, json={"message": {"content": '{"a": '}}),
    ],
    ids=["unreachable", "model missing", "no json", "cut off"],
)
def test_failures_become_a_model_error(respond):
    with pytest.raises(ModelError):
        ollama(respond).complete("", "", {})


def test_a_failed_embedding_becomes_a_model_error():
    with pytest.raises(ModelError, match="bge-m3"):
        ollama(refuse).embed(["x"])


def test_the_command_line_ends_with_a_hint(monkeypatch):
    monkeypatch.setattr(cli, "Ollama", lambda: ollama(refuse))
    monkeypatch.setattr("sys.argv", ["voicedesk", "ask", "Hallo"])
    with pytest.raises(SystemExit, match="Is Ollama running"):
        cli.main()
