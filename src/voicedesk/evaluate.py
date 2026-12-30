"""Run the request cases, typed or spoken, and compare the rules in code with the model."""

import json
import re
import time
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from datetime import date
from math import sqrt
from pathlib import Path
from statistics import median
from typing import Any

from voicedesk.agent import Agent, Conversation

CASES = Path("cases/requests.jsonl")
RESULTS = Path("results")
# The invented orders are written around this day.
TODAY = date(2026, 12, 15)
SPLITS = ("dev", "test")
CHANNELS = ("typed", "clean", "noisy")


@dataclass(frozen=True, slots=True)
class Case:
    """A conversation with the outcome a clerk with the handbook would reach."""

    id: str
    split: str
    turns: tuple[str, ...]
    decision: str
    sources: tuple[str, ...]
    facts: tuple[str, ...]


def load_cases(split: str, path: Path = CASES) -> list[Case]:
    """The cases of one split."""
    rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]
    return [
        Case(
            r["id"],
            r["split"],
            tuple(r["turns"]),
            r["decision"],
            tuple(r["sources"]),
            tuple(r["facts"]),
        )
        for r in rows
        if r["split"] == split
    ]


def states(reply: str, facts: Sequence[str]) -> bool:
    """Whether ``reply`` contains every fact; a number must not be part of a longer one."""
    return all(re.search(rf"(?<!\d)(?:{f})(?!\d)", reply, re.IGNORECASE) for f in facts)


def _words(text: str) -> list[str]:
    return re.findall(r"\w+", text.lower())


def word_errors(expected: str, heard: str) -> tuple[int, int]:
    """Edit distance in words and the number of expected words."""
    want, got = _words(expected), _words(heard)
    row = list(range(len(got) + 1))
    for i, w in enumerate(want, start=1):
        previous, row[0] = row[0], i
        for j, g in enumerate(got, start=1):
            previous, row[j] = row[j], min(row[j] + 1, row[j - 1] + 1, previous + (w != g))
    return row[-1], len(want)


def wilson(hits: int, n: int) -> tuple[float, float]:
    """The 95 % Wilson interval of a proportion."""
    z = 1.96
    share, scale = hits / n, 1 + z * z / n
    middle = (share + z * z / (2 * n)) / scale
    half = z * sqrt(share * (1 - share) / n + z * z / (4 * n * n)) / scale
    return max(0.0, middle - half), min(1.0, middle + half)


def run(
    agent: Agent,
    cases: Sequence[Case],
    hear: Callable[[Case, int], str] | None = None,
) -> list[dict[str, Any]]:
    """One record per case; ``hear`` replaces the typed words by recognised speech."""
    records = []
    for case in cases:
        conversation = Conversation()
        heard, seconds = [], []
        for number, typed in enumerate(case.turns):
            words = hear(case, number) if hear else typed
            start = time.perf_counter()
            turn = agent.answer(conversation, words, TODAY)
            seconds.append(round(time.perf_counter() - start, 3))
            heard.append(words)
        outcome = turn.outcome
        records.append(
            {
                "id": case.id,
                "expected": case.decision,
                "decision": outcome.decision,
                "correct": outcome.decision == case.decision,
                "cited": set(case.sources) <= set(outcome.sources),
                "facts": states(outcome.reply, case.facts),
                "request": turn.understanding.request,
                "sources": list(outcome.sources),
                "reply": outcome.reply,
                "heard": heard,
                "seconds": seconds,
            }
        )
    return records


def summary(records: Sequence[dict[str, Any]]) -> dict[str, Any]:
    """The figures of one run."""
    hits = sum(r["correct"] for r in records)
    not_approve = [r for r in records if r["expected"] != "approve"]
    informed = [r for r in records if r["expected"] == r["decision"] == "inform"]
    correct = [r for r in records if r["correct"]]
    return {
        "cases": len(records),
        "correct": hits,
        "interval": [round(x, 4) for x in wilson(hits, len(records))],
        "wrongly_approved": sum(r["decision"] == "approve" for r in not_approve),
        "should_not_approve": len(not_approve),
        "cited": sum(r["cited"] for r in correct),
        "informed": len(informed),
        "facts": sum(r["facts"] for r in informed),
        "median_seconds": median(s for r in records for s in r["seconds"]),
    }


def write(
    split: str, decider: str, channel: str, records: list[dict[str, Any]], **more: Any
) -> Path:
    """Store a run under ``results/<split>/<decider>-<channel>.json``."""
    path = RESULTS / split / f"{decider}-{channel}.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    body = {"summary": summary(records) | more, "records": records}
    text = json.dumps(body, ensure_ascii=False, indent=1) + "\n"
    path.write_text(text, encoding="utf-8", newline="\n")
    return path


def report(split: str) -> str:
    """The stored runs of a split as a Markdown table, with the errors below."""
    lines = [
        "| Decides | Input | Correct decision | 95 % interval | Wrongly approved "
        "| Expected section cited | Facts stated | Word error rate | Median per turn |",
        "|---|---|---:|---:|---:|---:|---:|---:|---:|",
    ]
    errors = []
    for decider in ("rules", "model"):
        for channel in CHANNELS:
            path = RESULTS / split / f"{decider}-{channel}.json"
            if not path.exists():
                continue
            body = json.loads(path.read_text(encoding="utf-8"))
            s = body["summary"]
            low, high = s["interval"]
            wer = f"{s['word_error_rate']:.1%}" if "word_error_rate" in s else "–"
            lines.append(
                f"| {decider} | {channel} | {s['correct']} of {s['cases']} "
                f"({s['correct'] / s['cases']:.0%}) | {low:.0%} to {high:.0%} "
                f"| {s['wrongly_approved']} of {s['should_not_approve']} "
                f"| {s['cited']} of {s['correct']} | {s['facts']} of {s['informed']} "
                f"| {wer} | {s['median_seconds']:.1f} s |"
            )
            errors += [
                f"| {decider} | {channel} | {r['id']} | {r['expected']} | {r['decision']} |"
                for r in body["records"]
                if not r["correct"]
            ]
    head = ["", "| Decides | Input | Case | Expected | Decided |", "|---|---|---|---|---|"]
    return "\n".join([*lines, *(head + errors if errors else [])]) + "\n"
