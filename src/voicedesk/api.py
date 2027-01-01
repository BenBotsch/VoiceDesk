"""The page with the microphone and the endpoints behind it. For one computer, not the internet."""

import base64
import logging
import tempfile
import uuid
from collections import OrderedDict
from collections.abc import Callable
from datetime import date
from io import BytesIO
from pathlib import Path
from threading import Lock
from typing import Annotated, Any, BinaryIO
from urllib.parse import urlsplit

from fastapi import FastAPI, Form, Header, HTTPException, UploadFile
from fastapi.responses import FileResponse
from starlette.middleware.trustedhost import TrustedHostMiddleware

from voicedesk.agent import Agent, Conversation
from voicedesk.company import load_passages
from voicedesk.llm import ModelError

LOG = logging.getLogger(__name__)
PAGE = Path(__file__).with_name("page.html")
MAX_AUDIO = 5 * 1024 * 1024
MAX_WORDS = 1000
MAX_SESSIONS = 100
MAX_MESSAGES = 40


def create_app(
    agent: Agent,
    today: date,
    transcribe: Callable[[BinaryIO], str],
    speak: Callable[[str, Path], Path] | None = None,
) -> FastAPI:
    """The web application around ``agent``; without ``speak`` the answers are only text."""
    app = FastAPI(title="VoiceDesk")
    # Other websites must not reach the assistant through a rebound host name.
    app.add_middleware(
        TrustedHostMiddleware, allowed_hosts=["127.0.0.1", "localhost", "testserver"]
    )
    sessions: OrderedDict[str, Conversation] = OrderedDict()
    passages = {p.id: p for p in load_passages()}
    # One caller at a time; the models are shared and the sessions are plain objects.
    lock = Lock()

    def voice(reply: str) -> str | None:
        if speak is None:
            return None
        with tempfile.TemporaryDirectory() as directory:
            try:
                path = speak(reply, Path(directory) / "reply.wav")
            except RuntimeError as error:
                LOG.warning("no speech output: %s", error)
                return None
            return base64.b64encode(path.read_bytes()).decode()

    @app.get("/")
    def page() -> FileResponse:
        return FileResponse(PAGE)

    @app.post("/api/turn")
    def turn(
        host: Annotated[str, Header()],
        origin: Annotated[str | None, Header()] = None,
        session: Annotated[str | None, Form()] = None,
        words: Annotated[str | None, Form(max_length=MAX_WORDS)] = None,
        audio: UploadFile | None = None,
    ) -> dict[str, Any]:
        # A browser names the sending page; other websites may post a form without asking first.
        if origin is not None and urlsplit(origin).netloc != host:
            raise HTTPException(403, "request from another page")
        with lock:
            if audio is not None:
                data = audio.file.read(MAX_AUDIO + 1)
                if len(data) > MAX_AUDIO:
                    raise HTTPException(413, "recording too long")
                try:
                    words = transcribe(BytesIO(data))
                except (ValueError, OSError) as error:
                    raise HTTPException(422, "recording not readable") from error
            if not words or not words.strip():
                raise HTTPException(422, "nothing said")

            if session is None or session not in sessions:
                session = uuid.uuid4().hex
            conversation = sessions.get(session) or Conversation()
            if len(conversation.messages) >= MAX_MESSAGES:
                raise HTTPException(409, "conversation too long")

            try:
                result = agent.answer(conversation, words, today)
            except ModelError as error:
                LOG.error("turn failed: %s", error)
                raise HTTPException(503, "language model not available") from error
            # Only a finished turn is kept, so a failure leaves no empty session behind.
            sessions[session] = conversation
            sessions.move_to_end(session)
            while len(sessions) > MAX_SESSIONS:
                sessions.popitem(last=False)
            outcome = result.outcome
            return {
                "session": session,
                "heard": result.heard,
                "decision": outcome.decision,
                "reply": outcome.reply,
                "sources": [
                    {"id": i, "title": passages[i].title, "text": passages[i].text}
                    for i in outcome.sources
                ],
                "audio": voice(outcome.reply),
            }

    return app
