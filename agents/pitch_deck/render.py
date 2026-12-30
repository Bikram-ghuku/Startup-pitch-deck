"""
Fixed slide layouts. Every text from the model is escaped, so the deck contains no model-written HTML.

Elements with data-path hold one editable value; data-photo marks where a photo goes. The editor in
the web app uses them, and shows the parts with class "editing" that a finished deck hides.
"""
import base64
from html import escape
from pathlib import Path
from typing import Callable
from urllib.parse import urlparse

from agents.pitch_deck.content import ICONS, NUMBER, Deck, Economics, Photo, cash, is_given, known_numbers, numbers, payback
from tools import photos

TEMPLATE = Path(__file__).parent.parent.parent / "templates" / "pitch_deck_template.html"


def money(symbol: str, value: float) -> str:
    sign, value = "-" if value < 0 else "", abs(value)
    whole = f"{value:,.0f}" if value >= 100 or value == int(value) else f"{value:,.2f}"
    if symbol == "₹" and value >= 100000:  # Indian grouping: 1,20,000
        digits = f"{value:.0f}"
        head, groups = digits[:-3], [digits[-3:]]
        while head:
            head, group = head[:-2], head[-2:]
            groups.insert(0, group)
        whole = ",".join(groups)
    return f"{sign}{symbol}{whole}"


def _icon(name: str) -> str:
    return f'<svg class="icon" viewBox="0 0 24 24" aria-hidden="true">{ICONS[name]}</svg>'


def _chart(e: Economics) -> str:
    base = payback(e)
    months = min(60, max(12, round((base or 24) * 1.7)))
    lines = [("Half the sales", 0.5, "low"), ("50% more sales", 1.5, "high"), ("As listed", 1, "base")]
    series = [(label, css, cash(e, months, volume)) for label, volume, css in lines]
    values = [v for _, _, s in series for v in s] + [0]
    top, bottom = max(values), min(values)
    span = (top - bottom) or 1
    x = lambda m: 90 + 430 * m / months
    y = lambda v: 24 + 330 * (top - v) / span
    parts = [f'<svg class="chart" viewBox="0 0 700 410" role="img" aria-label="Running total for one {escape(e.unit)} over {months} months">']
    parts.append(f'<line class="zero" x1="90" x2="520" y1="{y(0):.1f}" y2="{y(0):.1f}"/>')
    ticks = [0] + [v for v in (top, bottom) if abs(y(v) - y(0)) > 24]
    parts += [f'<text class="tick" x="80" y="{y(v) + 5:.1f}" text-anchor="end">{escape(money(e.currency, v))}</text>' for v in ticks]
    parts += [f'<text class="tick" x="{x(m):.1f}" y="386" text-anchor="middle">{m}</text>' for m in (0, months // 2, months)]
    parts.append('<text class="tick" x="305" y="406" text-anchor="middle">Months from the start</text>')
    label_y = -99.0
    for end, label, css in sorted((y(s[-1]), label, css) for label, css, s in series):
        label_y = max(end + 5, label_y + 24)
        parts.append(f'<text class="label {css}" x="532" y="{label_y:.1f}">{label}</text>')
    for _, css, s in series:
        points = " ".join(f"{x(m):.1f},{y(v):.1f}" for m, v in enumerate(s))
        parts.append(f'<polyline class="{css}" points="{points}"/>')
    if base and base <= months:
        parts.append(f'<circle cx="{x(base):.1f}" cy="{y(cash(e, months)[base]):.1f}" r="6"/>')
    return "".join(parts) + "</svg>"


def link(photo: Photo) -> str:
    return f"../images/{photo.file}"  # relative to /decks/<id>


def _embed(photo: Photo) -> str:
    file = photos.path(photo.file)
    return "data:image/jpeg;base64," + base64.b64encode(file.read_bytes()).decode() if file else ""


def render_slides(deck: Deck, source: Callable[[Photo], str] = link) -> list[str]:
    """One HTML string per slide. source turns a photo into the address its img should use."""
    story, plan, sources, facts = deck.story, deck.plan, deck.sources, deck.facts
    e = plan.economics
    known = known_numbers(deck)

    def t(text: str) -> str:
        """Escape, and mark any number that nobody supplied."""
        out, last = [], 0
        for match in NUMBER.finditer(text):
            if not numbers(match.group()) <= known:
                out += [escape(text[last:match.start()]), f'<mark title="No source for this number">{match.group()}</mark>']
                last = match.end()
        return "".join(out) + escape(text[last:])

    def put(tag: str, path: str, css: str = "") -> str:
        """An editable text."""
        value = deck
        for key in path.split("."):
            value = value[int(key)] if isinstance(value, list) else getattr(value, key)
        return f'<{tag} data-path="{path}"{f""" class="{css}" """ if css else ""}>{escape(value) if path.endswith(".when") else t(value)}</{tag}>'

    def picture(slot: str) -> str:
        photo = deck.photos.get(slot)
        address = photo and source(photo)
        if not address:
            return f'<button type="button" class="photo-add editing" data-photo="{slot}">Add a photo</button>'
        return f'<figure class="photo" data-photo="{slot}"><img src="{escape(address)}" alt=""></figure>'

    def has(slot: str) -> str:
        return "with-photo" if slot in deck.photos else ""

    def listed(field: str, blanks: list[str], more: str) -> str:
        """The founder's own facts, or dashed boxes that ask for them."""
        items = getattr(facts, field)
        shown = "".join(f'<p class="fact" data-path="facts.{field}.{i}">{escape(item)}</p>' for i, item in enumerate(items))
        if not items:
            return "".join(f'<p class="blank" data-path="facts.{field}.{i}" data-blank>{escape(b)}</p>' for i, b in enumerate(blanks))
        return shown + (f'<p class="blank editing" data-path="facts.{field}.{len(items)}" data-blank>{escape(more)}</p>' if len(items) < 4 else "")

    slides = []

    def add(kind: str, body: str, note: str) -> None:
        text = deck
        for key in note.split("."):
            text = (text[int(key)] if int(key) < len(text) else "") if isinstance(text, list) else getattr(text, key)
        unsure = " [Check the numbers in this note]" if numbers(text) - known else ""
        slides.append(
            f'<div class="slide {kind}" data-notes="{escape(text + unsure)}"><div class="body">{body}</div>'
            f'<footer>{escape(story.name)}<span>{len(slides) + 1}</span></footer></div>'
        )

    each = range(3)

    add(f"dark cover {has('cover')}", f'<div>{put("h1", "story.name")}{put("p", "story.tagline", "lead")}</div>'
        f'{picture("cover")}{"" if has("cover") else _icon(story.icon.value)}', "story.notes.0")

    rows = "".join(f'<div>{_icon(p.icon.value)}<div>{put("h3", f"story.problems.{i}.title")}{put("p", f"story.problems.{i}.detail")}</div></div>'
                   for i, p in enumerate(story.problems[:3]))
    add(f"problem {has('problem')}", f'{picture("problem")}<div class="split">{put("h2", "story.problem_headline")}<div class="rows">{rows}</div></div>', "story.notes.1")

    steps = "".join(f'<li>{_icon(p.icon.value)}{put("h3", f"story.steps.{i}.title")}{put("p", f"story.steps.{i}.detail")}</li>' for i, p in enumerate(story.steps[:4]))
    pair = "".join(f'<div>{put("h3", f"story.differences.{i}.title")}{put("p", f"story.differences.{i}.detail")}</div>' for i, _ in enumerate(story.differences[:2]))
    add("solution", f'{put("h2", "story.solution_headline")}<ol class="steps">{steps}</ol><div class="pair">{pair}</div>', "story.notes.2")

    any_customer = any(has(f"customer{i}") for i in each)

    def customer_photo(i: int) -> str:  # once one has a photo, the others get a panel of the same size
        return f'<div class="photo">{picture(f"customer{i}")}</div>' if any_customer and not has(f"customer{i}") else picture(f"customer{i}")

    customers = "".join(f'<div>{customer_photo(i)}{put("h3", f"story.segments.{i}.who")}{put("p", f"story.segments.{i}.why")}</div>' for i, _ in enumerate(story.segments[:3]))
    found = "".join(
        f'<div>{put("p", f"story.evidence.{i}.text", "fact")}<a href="{escape(sources[f.source - 1]["url"])}" target="_blank" rel="noopener">'
        f'{escape(sources[f.source - 1]["title"][:60])}, {escape(urlparse(sources[f.source - 1]["url"]).netloc.removeprefix("www."))}</a></div>'
        for i, f in enumerate(story.evidence[:3]) if f.text and sources[f.source - 1]["url"].startswith(("http://", "https://"))
    )
    own = listed("market", [] if found else ["Add one market figure, and where it is from"], "Add another figure")
    add(f"market {'with-photo' if any_customer else ''}", f'{put("h2", "story.market_headline")}<div class="trio">{customers}</div><h4>What we found</h4><div class="found">{found}{f"<div>{own}</div>" if own else ""}</div>', "story.notes.3")

    rivals = "".join(f'<tr>{put("th", f"story.alternatives.{i}.name")}{put("td", f"story.alternatives.{i}.good")}{put("td", f"story.alternatives.{i}.gap")}</tr>'
                     for i, _ in enumerate(story.alternatives[:3]))
    add("alternatives", f'{put("h2", "story.alternatives_headline")}<table><tr><td></td><th>Does well</th><th>Falls short</th></tr>{rivals}'
                        f'<tr class="ours"><th>{t(story.name)}</th>{put("td", "story.our_good")}{put("td", "story.our_gap")}</tr></table>', "story.notes.4")

    months = payback(e)
    headline = (f"One {e.unit} could pay for itself in about {months} month{'s' if months > 1 else ''}" if months
                else f"At these figures, one {e.unit} does not pay for itself")
    basis = {"sales_per_month": e.volume_basis, "upfront_cost": e.cost_basis}
    guessing = not all(is_given(deck, field) for field in ("sales_per_month", "cost_per_sale", "fixed_cost_per_month", "upfront_cost"))
    table = "".join(
        f'<tr><th>{escape(label)}</th><td data-path="plan.economics.{field}" data-number="{getattr(e, field):g}" title="{escape(basis.get(field, ""))}">'
        f'{f"{e.sales_per_month:,.0f}" if field == "sales_per_month" else escape(money(e.currency, getattr(e, field)))}</td>'
        f'<td class="from">{"" if is_given(deck, field) else f"""<span data-confirm="{field}">Guess</span>"""}</td></tr>'
        for label, field in [(f"Price per {e.sale}", "price"), ("Sales per month", "sales_per_month"), (f"Cost per {e.sale}", "cost_per_sale"),
                             ("Upkeep per month", "fixed_cost_per_month"), ("Upfront cost", "upfront_cost")])
    small = '<p class="small">Guesses are to be replaced by quotes and pilot results</p>' if guessing else ""
    add("economics", f'<h2>{escape(headline)}</h2><div class="columns"><section><table>{table}</table>{small}</section>{_chart(e)}</div>', "plan.notes.0")

    phases = "".join(f'<li>{put("h4", f"plan.phases.{i}.when")}{put("h3", f"plan.phases.{i}.goal")}{put("p", f"plan.phases.{i}.work")}'
                     f'<div class="test"><b>Move on when</b>{put("p", f"plan.phases.{i}.test")}</div></li>' for i, _ in enumerate(plan.phases[:3]))
    add("rollout", f'{put("h2", "plan.rollout_headline")}<ol class="phases">{phases}</ol>', "plan.notes.1")

    questions = "".join(f'<div>{put("h3", f"plan.questions.{i}.question")}{put("p", f"plan.questions.{i}.answer")}</div>' for i, _ in enumerate(plan.questions[:3]))
    add("dark questions", f'{put("h2", "plan.questions_headline")}<div class="rows">{questions}</div>', "plan.notes.2")

    results = listed("traction", ["Add a pilot, survey or sale you can prove"], "Add another result")
    team = listed("team", ["Add each founder: name, role, most relevant work"], "Add another person")
    add(f"proof {has('proof')}", f'<h2>What we have shown, and who we are</h2><div class="columns"><section><h4>Results so far</h4>{results}</section>'
        f'<section><h4>Team</h4>{team}</section></div>{picture("proof")}', "plan.notes.3")

    amount = (f'<p class="amount" data-path="facts.amount">{escape(facts.amount)}</p>' if facts.amount
              else '<p class="blank" data-path="facts.amount" data-blank>Add how much you are raising, and for how long</p>')
    spending = "".join(f'<div>{put("h3", f"plan.spending.{i}.title")}{put("p", f"plan.spending.{i}.detail")}</div>' for i, _ in enumerate(plan.spending[:3]))
    add(f"dark ask {has('ask')}", f'{picture("ask")}{put("h2", "plan.ask_headline")}{amount}<div class="trio">{spending}</div>', "plan.notes.4")
    return slides


def render_deck(deck: Deck, source: Callable[[Photo], str] = _embed) -> str:
    """The whole deck as one HTML page, with its photos inside unless source says otherwise."""
    page = TEMPLATE.read_text(encoding="utf-8")
    page = page.replace("{{title}}", escape(deck.story.name)).replace("{{theme}}", deck.story.theme)
    return page.replace("{{slides}}", "\n".join(render_slides(deck, source)))
