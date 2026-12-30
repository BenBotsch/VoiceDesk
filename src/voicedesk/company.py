"""The documents and orders of the company; everything in ``company/`` is invented."""

import json
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import date
from pathlib import Path

COMPANY = Path("company")


@dataclass(frozen=True, slots=True)
class Passage:
    """One section of a document, cited as ``<document>/<number>``."""

    id: str
    title: str
    text: str


@dataclass(frozen=True, slots=True)
class Item:
    """An article of an order; ``kind`` is ``device``, ``battery`` or ``wear``."""

    name: str
    kind: str
    price: float
    custom: bool = False


@dataclass(frozen=True, slots=True)
class Order:
    """An order; ``status`` is ``processing``, ``in_production``, ``shipped`` or ``delivered``."""

    number: str
    postcode: str
    status: str
    ordered: date
    shipped: date | None
    delivered: date | None
    items: tuple[Item, ...]


def load_passages(directory: Path = COMPANY) -> list[Passage]:
    """The sections of all Markdown documents in ``directory``."""
    passages = []
    for path in sorted(directory.glob("*.md")):
        head, *sections = path.read_text(encoding="utf-8").split("\n## ")
        document = head.removeprefix("# ").strip()
        for number, section in enumerate(sections, start=1):
            title, _, text = section.partition("\n")
            passages.append(
                Passage(f"{path.stem}/{number}", f"{document}: {title.strip()}", text.strip())
            )
    return passages


def _date(value: str | None) -> date | None:
    return date.fromisoformat(value) if value else None


def load_orders(directory: Path = COMPANY) -> dict[str, Order]:
    """All orders by number."""
    rows = json.loads((directory / "orders.json").read_text(encoding="utf-8"))
    return {
        r["number"]: Order(
            number=r["number"],
            postcode=r["postcode"],
            status=r["status"],
            ordered=date.fromisoformat(r["ordered"]),
            shipped=_date(r.get("shipped")),
            delivered=_date(r["delivered"]),
            items=tuple(Item(**item) for item in r["items"]),
        )
        for r in rows
    }


def find_order(
    orders: Mapping[str, Order], number: str | None, postcode: str | None
) -> Order | None:
    """The order, but only if the postcode matches, as ``service/3`` demands."""
    order = orders.get(number or "")
    return order if order and order.postcode == postcode else None
