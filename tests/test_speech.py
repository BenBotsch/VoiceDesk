import wave

import numpy as np

from voicedesk.speech import add_noise, speak, speakable


def test_long_numbers_are_spoken_digit_by_digit():
    assert speakable("Bestellung 20417, 30 Tage") == "Bestellung 2 0 4 1 7, 30 Tage"


def test_noise_has_the_requested_level(tmp_path):
    source = tmp_path / "a.wav"
    tone = (8000 * np.sin(np.arange(16000) / 10)).astype(np.int16)
    with wave.open(str(source), "wb") as file:
        file.setnchannels(1)
        file.setsampwidth(2)
        file.setframerate(16000)
        file.writeframes(tone.tobytes())
    with wave.open(str(add_noise(source, tmp_path / "b.wav", 10, seed=0)), "rb") as file:
        noisy = np.frombuffer(file.readframes(16000), dtype=np.int16)
    noise = noisy.astype(float) - tone
    snr = 10 * np.log10(np.mean(tone.astype(float) ** 2) / np.mean(noise**2))
    assert abs(snr - 10) < 0.3


def test_umlauts_reach_the_voice_unchanged(tmp_path, monkeypatch):
    (tmp_path / "piper.py").write_text(
        "import sys\n"
        "target = sys.argv[sys.argv.index('-f') + 1]\n"
        "open(target, 'w', encoding='utf-8').write(sys.stdin.read())\n",
        encoding="utf-8",
    )
    monkeypatch.setenv("PYTHONPATH", str(tmp_path))

    spoken = speak("Rückgabe für 5 €", tmp_path / "out" / "a.wav")

    assert spoken.read_text(encoding="utf-8") == "Rückgabe für 5 €"
