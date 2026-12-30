"""
What the model writes for a deck, and the checks on it.

The model only supplies words and assumptions. Facts about the founder's own business must quote
their description, market facts must quote a search result, and arithmetic is done here.
"""
import json
import math
import re
from enum import Enum
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

# Lucide icons (https://lucide.dev, ISC licence), as the inside of a 24 x 24 svg
ICONS: dict[str, str] = json.loads((Path(__file__).parent / "icons.json").read_text())
Icon = Enum("Icon", {name: name for name in ICONS}, type=str)


class Part(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Point(Part):
    title: str = Field(description="2 to 5 words")
    detail: str = Field(description="One plain sentence, at most 18 words")


class Pictured(Point):
    icon: Icon = Field(description="The icon that shows this most literally")


class Quoted(Part):
    text: str = Field(description="The fact, at most 14 words")
    quote: str = Field(description="The exact words it comes from, copied character for character")


class Evidence(Quoted):
    text: str = Field(description="A full statement a stranger would understand: what was measured, where and when, at most 18 words. Never just a rate")
    quote: str = Field(description="The exact words it comes from, copied character for character")
    source: int = Field(description="Number of the search result it comes from")


class Segment(Part):
    who: str = Field(description="A specific customer, 2 to 5 words")
    why: str = Field(description="Why they would pay, at most 16 words")


class Alternative(Part):
    name: str = Field(description="What people do today, 2 to 5 words. A kind of product or habit, not a company")
    good: str = Field(description="What it does well, at most 9 words")
    gap: str = Field(description="Where it falls short, at most 9 words")


class Phase(Part):
    when: str = Field(description="For example: Months 1 to 3")
    goal: str = Field(description="3 to 6 words")
    work: str = Field(description="What happens, at most 20 words")
    test: str = Field(description="What must be true before moving on, at most 14 words")


class Question(Part):
    question: str = Field(description="A hard question an investor would ask, at most 14 words")
    answer: str = Field(description="An honest answer that admits what is unknown, at most 32 words")


class Economics(Part):
    unit: str = Field(description="What you pay for once and then earn from again and again, singular, without an article: machine, shop, or subscriber for a subscription. Never the thing sold")
    sale: str = Field(description="What is sold each time, singular: spray, month of service, order")
    currency: str = Field(description="Symbol only, such as ₹ or $")
    price: float = Field(description="Price of one sale. Use the founder's price if they gave one")
    volume_basis: str = Field(description="How sales per month was worked out, starting from sales per day if it is used daily. For example: 10 sprays a day x 30 days = 300. At most 16 words")
    sales_per_month: float = Field(description="Sales per unit per month. Use volumes from the search results for similar products if there are any, at the low end. Convert carefully: 15 a day is 450 a month")
    cost_per_sale: float = Field(description="What one sale costs to supply: materials, payment fees and any share paid to a venue. Always below the price")
    fixed_cost_per_month: float = Field(description="Upkeep, visits, rent and software per unit per month")
    cost_basis: str = Field(description="What the upfront cost is made of, with a rough amount for each part in the same currency. At most 24 words")
    upfront_cost: float = Field(description="Full cost to build and install one working unit with every part it needs, or to win one customer. Do not underestimate")


class Story(Part):
    theme: Literal["wine", "forest", "harbor", "clay", "graphite"] = Field(description="The palette that suits the product")
    name: str = Field(description="The product's name if the founder gave one, otherwise a plain 2 to 4 word description")
    tagline: str = Field(description="What it does and for whom, at most 14 words")
    icon: Icon = Field(description="The icon closest to the product itself")
    problem_headline: str = Field(description="Who has the problem and when, such as: Guests notice they need perfume when it is back home")
    problems: list[Pictured] = Field(description="Exactly 3")
    solution_headline: str = Field(description="What the customer can now do")
    steps: list[Pictured] = Field(description="Exactly 4: how a customer uses it, in order")
    differences: list[Point] = Field(description="Exactly 2: what makes it better than today's options")
    market_headline: str = Field(description="Who to sell to first and why them")
    segments: list[Segment] = Field(description="Exactly 3, best first customer first")
    evidence: list[Evidence] = Field(description="The 2 or 3 strongest facts in the search results about this kind of product: its demand, prices or earnings, with figures as digits exactly as in the quote. Leave out reports about other products. Empty if none fit")
    alternatives_headline: str = Field(description="Why what people use today is not enough")
    alternatives: list[Alternative] = Field(description="Exactly 3")
    our_good: str = Field(description="What this product does well, at most 9 words")
    our_gap: str = Field(description="Its honest weak spot, at most 9 words")
    notes: list[str] = Field(description="Exactly 5, for the cover, problem, solution, market and alternatives slides. The words the founder speaks, as \"we\", 2 or 3 sentences each, adding a detail the slide leaves out. Do not name the slide")


class Plan(Part):
    economics: Economics
    rollout_headline: str = Field(description="Where it starts and what has to be proven there")
    phases: list[Phase] = Field(description="Exactly 3")
    questions_headline: str = Field(description="The biggest open question about this business, stated so it sounds unproven, such as: The whole plan rests on repeat visits")
    questions: list[Question] = Field(description="Exactly 3, the hardest ones from the critique")
    traction: list[Quoted] = Field(description="Only results the founder states in their description. Usually empty")
    team: list[Quoted] = Field(description="Only people the founder names in their description. Usually empty")
    amount: list[Quoted] = Field(description="Only the sum the founder says they are raising. Usually empty")
    ask_headline: str = Field(description="What the money lets them find out or build. No sum")
    spending: list[Point] = Field(description="Exactly 3: what the money pays for, without sums or percentages")
    notes: list[str] = Field(description="Exactly 5, for the economics, rollout, questions, results and team, and ask slides. The words the founder speaks, as \"we\", 2 or 3 sentences each. Do not name the slide")


class Photo(Part):
    file: str  # in output/images


# Where a slide can hold a photo
PHOTO_SLOTS = ("cover", "problem", "customer0", "customer1", "customer2", "proof", "ask")


class Facts(Part):
    """What only the founder knows. Shown as blanks until they fill it in."""
    market: list[str] = []
    traction: list[str] = []
    team: list[str] = []
    amount: str = ""


class Deck(Part):
    """Everything needed to draw a deck, and to edit it later."""
    idea: str
    story: Story
    plan: Plan
    sources: list[dict[str, str]] = []
    photos: dict[str, Photo] = {}
    facts: Facts = Facts()
    confirmed: list[str] = []  # economics fields the founder has checked
    edited: dict[str, str] = {}  # texts the founder rewrote, by path


GUESSES = {
    "price": "Price per sale", "sales_per_month": "Sales per month", "cost_per_sale": "Cost per sale",
    "fixed_cost_per_month": "Upkeep per month", "upfront_cost": "Upfront cost",
}
# Spelled-out numbers count too. Those below ten are left alone: "one tap" is not a claim
WORDS = {"ten": "10", "eleven": "11", "twelve": "12", "fifteen": "15", "twenty": "20", "thirty": "30", "forty": "40", "fifty": "50", "sixty": "60",
         "seventy": "70", "eighty": "80", "ninety": "90", "hundred": "100", "thousand": "1000", "million": "1000000", "billion": "1000000000"}
# The digit in a name such as "Tier-1" is not a claim either
NUMBER = re.compile(r"(?<![A-Za-z]-)\d[\d,]*(?:\.\d+)?|\b(?:" + "|".join(WORDS) + r")\b", re.IGNORECASE)
# Fields that may hold any number: checked separately, or a plan rather than a claim
UNCHECKED = {"quote", "when", "theme", "icon", "economics", "evidence", "traction", "team", "amount"}


def _flat(text: str) -> str:
    return re.sub(r"\W+", " ", text.lower()).strip()


def numbers(text: str) -> set[str]:
    return {WORDS.get(n.lower(), n.replace(",", "")) for n in NUMBER.findall(text)}


def supported(item: Quoted, source: str) -> bool:
    """The quote must be in the source, and hold every number the slide would show."""
    quote = _flat(item.quote)
    return len(quote) > 3 and f" {quote} " in f" {_flat(source)} " and numbers(item.text) <= numbers(item.quote)


def drop_unsupported(content: Story | Plan, idea: str, sources: list[dict]) -> None:
    if isinstance(content, Story):
        content.evidence = [
            e for e in content.evidence
            if 1 <= e.source <= len(sources) and supported(e, sources[e.source - 1]["title"] + " " + sources[e.source - 1]["text"])
        ]
    else:
        for field in ("traction", "team", "amount"):
            setattr(content, field, [q for q in getattr(content, field) if supported(q, idea)])


def unsupported_numbers(content: BaseModel, allowed: set[str], path: str = "") -> dict[str, str]:
    """Every text that contains a number nobody supplied, by path."""
    found = {}

    def walk(value, path):
        if isinstance(value, dict):
            for key, child in value.items():
                if key not in UNCHECKED:
                    walk(child, f"{path}.{key}".strip("."))
        elif isinstance(value, list):
            for i, child in enumerate(value):
                walk(child, f"{path}.{i}")
        elif isinstance(value, str) and numbers(value) - allowed:
            found[path] = value

    walk(content.model_dump(), path)
    return found


def known_numbers(deck: Deck) -> set[str]:
    """Numbers that came from the founder or a source."""
    supplied = [deck.idea, deck.facts.amount, *deck.facts.market, *deck.facts.traction, *deck.facts.team, *deck.edited.values(),
                *(e.text for e in deck.story.evidence)]
    return {n for text in supplied for n in numbers(text)}


def is_given(deck: Deck, field: str) -> bool:
    """The founder's own figure, not a guess."""
    return field in deck.confirmed or (field == "price" and f"{deck.plan.economics.price:g}" in numbers(deck.idea))


def to_do(deck: Deck) -> list[dict]:
    """What the founder still has to supply or check, with the slide it is on."""
    items = []
    if not deck.facts.market and not any(e.text for e in deck.story.evidence):
        items.append({"id": "market", "label": "Add one market figure and where it is from", "slide": 4})
    items += [{"id": f, "label": f"Replace a guess: {GUESSES[f].lower()}", "slide": 6} for f in GUESSES if not is_given(deck, f)]
    if not deck.facts.traction:
        items.append({"id": "traction", "label": "Add your results so far", "slide": 9})
    if not deck.facts.team:
        items.append({"id": "team", "label": "Add your team", "slide": 9})
    if not deck.facts.amount:
        items.append({"id": "amount", "label": "Add how much you are raising", "slide": 10})
    return items


def edit(deck: Deck, path: str, value: str | float) -> None:
    """Change one text, fact or economics amount. Raises ValueError if the path or value is not editable."""
    if path == "facts.amount" and isinstance(value, str):
        deck.facts.amount = value.strip()[:60]
        return
    if match := re.fullmatch(r"facts\.(market|traction|team)\.(\d)", path):
        if not isinstance(value, str):
            raise ValueError("Enter text")
        items, index = list(getattr(deck.facts, match[1])), int(match[2])
        items[index:index + 1] = [value.strip()[:200]] if value.strip() else []
        setattr(deck.facts, match[1], items[:5])
        return
    try:
        target = deck
        for key in path.split("."):
            if not isinstance(target, list) and key not in type(target).model_fields:
                raise KeyError(key)
            target = target[int(key)] if isinstance(target, list) else getattr(target, key)
    except (KeyError, IndexError, ValueError, AttributeError, TypeError):
        raise ValueError("No such text") from None
    field = path.rsplit(".", 1)[-1]
    if path.startswith("plan.economics.") and field in GUESSES:
        if isinstance(value, str) or not math.isfinite(value) or not 0 <= value <= 1e12:
            raise ValueError("Enter an amount of zero or more")
        setattr(deck.plan.economics, field, float(value))
        if field not in deck.confirmed:  # a figure the founder typed is not a guess
            deck.confirmed.append(field)
        return
    if not path.startswith(("story.", "plan.")) or type(target) is not str or field in ("theme", "quote") or not isinstance(value, str):
        raise ValueError("This cannot be edited")
    set_text(deck, path, value.strip())
    deck.edited[path] = value.strip()


def set_text(content: BaseModel, path: str, text: str) -> None:
    *parents, last = path.split(".")
    target = content
    for key in parents:
        target = target[int(key)] if isinstance(target, list) else getattr(target, key)
    if isinstance(target, list):
        target[int(last)] = text
    else:
        setattr(target, last, text)


def plausible(e: Economics) -> bool:
    """Whether the model's guesses are worth showing: nothing free, nothing sold below cost."""
    return min(e.sales_per_month, e.cost_per_sale, e.fixed_cost_per_month, e.upfront_cost) > 0 and e.cost_per_sale < e.price


def cash(e: Economics, months: int, volume: float = 1) -> list[float]:
    """Running total for one unit, month by month."""
    monthly = e.sales_per_month * volume * (e.price - e.cost_per_sale) - e.fixed_cost_per_month
    return [monthly * m - e.upfront_cost for m in range(months + 1)]


def payback(e: Economics, volume: float = 1) -> int | None:
    """Months until one unit has earned back its upfront cost, or None if it takes over 5 years."""
    monthly = cash(e, 1, volume)[1] + e.upfront_cost
    if monthly <= 0:
        return None
    months = max(1, math.ceil(e.upfront_cost / monthly))
    return months if months <= 60 else None
