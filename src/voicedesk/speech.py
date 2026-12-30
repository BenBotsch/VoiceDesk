"""Ears and mouth: faster-whisper for the recognition, Piper for the voice."""

import os
import re
import subprocess
import sys
import wave
from collections.abc import Sequence
from pathlib import Path
from typing import Any, BinaryIO

import numpy as np
from faster_whisper import WhisperModel

MODELS = Path("models")
VOICE = "de_DE-thorsten-medium"
WHISPER = "small"


class Transcriber:
    """German speech to text on the CPU, or on the GPU with ``device="cuda"``."""

    def __init__(self, vocabulary: Sequence[str] = (), size: str = WHISPER, device: str = "cpu"):
        compute = "int8" if device == "cpu" else "int8_float16"
        self._model: Any = WhisperModel(
            size, device=device, compute_type=compute, download_root=str(MODELS)
        )
        # Product names are rare words, so the recogniser gets them as hints.
        self._hint = ", ".join(vocabulary) or None

    def __call__(self, audio: str | BinaryIO) -> str:
        """The text of an audio file in any format that FFmpeg reads."""
        segments, _ = self._model.transcribe(
            audio, language="de", beam_size=5, hotwords=self._hint, vad_filter=True
        )
        return " ".join(s.text.strip() for s in segments)


def speakable(text: str) -> str:
    """Order numbers and postcodes digit by digit instead of as a large number."""
    return re.sub(r"\b\d{5}\b", lambda m: " ".join(m[0]), text)


def speak(text: str, path: Path, voice: str = VOICE) -> Path:
    """Write ``text`` as a WAV file; Piper runs as a program of its own.

    Raises:
        RuntimeError: If Piper is missing or fails.
    """
    path.parent.mkdir(parents=True, exist_ok=True)
    done = subprocess.run(
        [sys.executable, "-m", "piper", "-m", voice, "--data-dir", str(MODELS), "-f", str(path)],
        input=speakable(text),
        capture_output=True,
        text=True,
        encoding="utf-8",
        # Without this, Piper on Windows reads its input as cp1252 and speaks "ü" as "Ã¼".
        env=os.environ | {"PYTHONUTF8": "1"},
        check=False,
    )
    if done.returncode:
        raise RuntimeError(f"piper failed, is the group tts installed? {done.stderr[-300:]}")
    return path


def add_noise(source: Path, target: Path, snr_db: float, seed: int) -> Path:
    """A 16-bit mono WAV with white noise at ``snr_db`` below the speech."""
    with wave.open(str(source), "rb") as file:
        rate = file.getframerate()
        speech = np.frombuffer(file.readframes(file.getnframes()), dtype=np.int16).astype(float)
    power = float(np.mean(speech**2)) / 10 ** (snr_db / 10)
    noise = np.random.default_rng(seed).normal(0, np.sqrt(power), len(speech))
    target.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(target), "wb") as file:
        file.setnchannels(1)
        file.setsampwidth(2)
        file.setframerate(rate)
        file.writeframes(np.clip(speech + noise, -32768, 32767).astype(np.int16).tobytes())
    return target
