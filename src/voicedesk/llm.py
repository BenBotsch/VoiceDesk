"""The local language and embedding models, served by Ollama."""

import json
from collections.abc import Sequence
from typing import Any, Protocol

import httpx

CHAT_MODEL = "qwen3:8b"
EMBEDDING_MODEL = "bge-m3"
URL = "http://127.0.0.1:11434"


class ModelError(RuntimeError):
    """The local model is not reachable or its answer cannot be used."""


class LanguageModel(Protocol):
    """What the assistant needs from a language model."""

    def complete(self, system: str, user: str, schema: dict[str, Any]) -> dict[str, Any]:
        """An answer that follows the JSON ``schema``."""
        ...


class Embedder(Protocol):
    """What the search needs from an embedding model."""

    def embed(self, texts: Sequence[str]) -> list[list[float]]:
        """One vector per text."""
        ...


class Ollama:
    """Both models over the HTTP API of a local Ollama."""

    def __init__(
        self,
        chat_model: str = CHAT_MODEL,
        url: str = URL,
        transport: httpx.BaseTransport | None = None,
    ) -> None:
        self.chat_model = chat_model
        self._http = httpx.Client(base_url=url, timeout=180, transport=transport)

    def _post(self, path: str, body: dict[str, Any]) -> dict[str, Any]:
        try:
            response = self._http.post(path, json=body)
            response.raise_for_status()
            data: dict[str, Any] = response.json()
        except (httpx.HTTPError, ValueError) as error:
            raise ModelError(f"Ollama failed for {body['model']}: {error}") from error
        return data

    def complete(self, system: str, user: str, schema: dict[str, Any]) -> dict[str, Any]:
        """An answer at temperature 0 that Ollama constrains to ``schema``.

        Raises:
            ModelError: If Ollama fails or the answer was cut off.
        """
        data = self._post(
            "/api/chat",
            {
                "model": self.chat_model,
                "messages": [
                    {"role": "system", "content": system},
                    {"role": "user", "content": user},
                ],
                "format": schema,
                "stream": False,
                "think": False,
                "options": {"temperature": 0, "seed": 0, "num_ctx": 8192, "num_predict": 600},
            },
        )
        try:
            answer: dict[str, Any] = json.loads(data["message"]["content"])
        except ValueError as error:
            raise ModelError(f"{self.chat_model} returned incomplete JSON") from error
        return answer

    def embed(self, texts: Sequence[str]) -> list[list[float]]:
        """The ``bge-m3`` vectors of ``texts``."""
        data = self._post("/api/embed", {"model": EMBEDDING_MODEL, "input": list(texts)})
        vectors: list[list[float]] = data["embeddings"]
        return vectors
