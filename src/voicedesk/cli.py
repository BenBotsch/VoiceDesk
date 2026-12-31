"""The commands: ``ask``, ``serve``, ``evaluate`` and ``report``."""

import argparse
import sys
import time
from collections.abc import Callable
from datetime import date
from pathlib import Path

from voicedesk.agent import DECIDERS, Agent, Conversation
from voicedesk.company import load_orders, load_passages
from voicedesk.evaluate import (
    CHANNELS,
    RESULTS,
    SPLITS,
    TODAY,
    Case,
    load_cases,
    report,
    run,
    word_errors,
    write,
)
from voicedesk.llm import ModelError, Ollama
from voicedesk.search import Search

SPEECH = Path("speech")
NOISE_DB = 5
TERMS = ("Bestellnummer", "Postleitzahl", "stornieren", "Garantie", "unbenutzt", "Drehmoment")


def build_agent(decider: str = "rules") -> Agent:
    """The assistant with the local models and the documents in ``company/``."""
    model = Ollama()
    return Agent(model, Search(load_passages(), model), load_orders(), decider)


def vocabulary() -> list[str]:
    """Words of the trade and every article in the orders, as hints for the speech recognition."""
    articles = {item.name for order in load_orders().values() for item in order.items}
    return [*TERMS, *sorted(articles)]


def _hear(channel: str, transcripts: dict[tuple[str, int], str]) -> Callable[[Case, int], str]:
    from voicedesk.speech import Transcriber, add_noise, speak  # noqa: PLC0415 (slow import)

    transcribe = Transcriber(vocabulary())

    def hear(case: Case, number: int) -> str:
        path = SPEECH / "clean" / f"{case.id}-{number}.wav"
        if not path.exists():
            speak(case.turns[number], path)
        if channel == "noisy":
            seed = sum(map(ord, case.id)) + number
            path = add_noise(path, SPEECH / "noisy" / path.name, NOISE_DB, seed)
        text = transcribe(str(path))
        transcripts[case.id, number] = text
        return text

    return hear


def _evaluate(split: str, decider: str, channel: str) -> None:
    from voicedesk.speech import speakable  # noqa: PLC0415 (slow import)

    cases = load_cases(split)
    agent = build_agent(decider)
    transcripts: dict[tuple[str, int], str] = {}
    hear = None if channel == "typed" else _hear(channel, transcripts)
    # The first request loads the models and would distort the times.
    agent.answer(Conversation(), "Guten Tag", TODAY)
    start = time.perf_counter()
    records = run(agent, cases, hear)
    more = {}
    if transcripts:
        said = {(c.id, n): speakable(t) for c in cases for n, t in enumerate(c.turns)}
        pairs = [word_errors(said[key], speakable(text)) for key, text in transcripts.items()]
        more["word_error_rate"] = round(sum(e for e, _ in pairs) / sum(n for _, n in pairs), 4)
    path = write(split, decider, channel, records, **more)
    (RESULTS / f"{split}.md").write_text(report(split), encoding="utf-8", newline="\n")
    print(f"{path}: {sum(r['correct'] for r in records)} of {len(records)} correct")
    print(f"{time.perf_counter() - start:.0f} s")


def _report(check: bool) -> None:
    for split in SPLITS:
        path = RESULTS / f"{split}.md"
        if not (RESULTS / split).exists():
            continue
        text = report(split)
        if not check:
            path.write_text(text, encoding="utf-8", newline="\n")
        elif not path.exists() or path.read_text(encoding="utf-8") != text:
            raise SystemExit(f"{path} does not match the stored runs, run `voicedesk report`")
        print(text)


def _ask(words: str, decider: str, today: date) -> None:
    turn = build_agent(decider).answer(Conversation(), words, today)
    print(turn.outcome.reply)
    print(f"[{turn.outcome.decision}; {', '.join(turn.outcome.sources) or 'no section'}]")


def main() -> None:
    """Run one command and end with a short message if the local model fails."""
    try:
        _main()
    except ModelError as error:
        raise SystemExit(f"{error}\nIs Ollama running, with both models pulled?") from error


def _main() -> None:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(prog="voicedesk", description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)

    ask = commands.add_parser("ask", help="answer one typed request")
    ask.add_argument("words")
    serve = commands.add_parser("serve", help="start the page with the microphone")
    serve.add_argument("--port", type=int, default=8010)
    for command in (ask, serve):
        command.add_argument("--decider", choices=DECIDERS, default="rules")
        command.add_argument("--today", type=date.fromisoformat, default=TODAY)

    evaluate = commands.add_parser("evaluate", help="run the cases and store the results")
    evaluate.add_argument("--split", choices=SPLITS, default="dev")
    evaluate.add_argument("--decider", choices=DECIDERS, default="rules")
    evaluate.add_argument("--input", choices=CHANNELS, default="typed", dest="channel")

    show = commands.add_parser("report", help="write the tables of the stored results")
    show.add_argument("--check", action="store_true", help="only check that they are current")

    args = parser.parse_args()
    if args.command == "ask":
        _ask(args.words, args.decider, args.today)
    elif args.command == "evaluate":
        _evaluate(args.split, args.decider, args.channel)
    elif args.command == "report":
        _report(args.check)
    else:
        import uvicorn  # noqa: PLC0415 (only this command needs it)

        from voicedesk.api import create_app  # noqa: PLC0415
        from voicedesk.speech import Transcriber, speak  # noqa: PLC0415

        app = create_app(build_agent(args.decider), args.today, Transcriber(vocabulary()), speak)
        uvicorn.run(app, host="127.0.0.1", port=args.port)
