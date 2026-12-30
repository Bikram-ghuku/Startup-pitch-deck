"""
Fixed slide layouts. Every text from the model is escaped, so the deck contains no model-written HTML.
"""
from html import escape
from pathlib import Path
from urllib.parse import urlparse

from agents.pitch_deck.content import ICONS, NUMBER, Deck, Economics, cash, is_given, known_numbers, numbers, payback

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


def _blank(text: str) -> str:
    return f'<p class="blank">{escape(text)}</p>'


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
    parts.append('<text class="tick" x="305" y="406" text-anchor="middle">Months after installing</text>' if e.upfront_cost else "")
    ends = sorted(((y(s[-1]), label, css) for label, css, s in series))
    label_y = -99.0
    for end, label, css in ends:
        label_y = max(end + 5, label_y + 24)
        parts.append(f'<text class="label {css}" x="532" y="{label_y:.1f}">{label}</text>')
    for _, css, s in series:
        points = " ".join(f"{x(m):.1f},{y(v):.1f}" for m, v in enumerate(s))
        parts.append(f'<polyline class="{css}" points="{points}"/>')
    if base and base <= months:
        parts.append(f'<circle cx="{x(base):.1f}" cy="{y(cash(e, months)[base]):.1f}" r="6"/>')
    return "".join(parts) + "</svg>"


def render_slides(deck: Deck) -> list[str]:
    story, plan, sources, photo, facts = deck.story, deck.plan, deck.sources, deck.photo, deck.facts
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

    def points(items, tag="div") -> str:
        return "".join(f"<{tag}>{_icon(p.icon.value) if hasattr(p, 'icon') else ''}<div><h3>{t(p.title)}</h3><p>{t(p.detail)}</p></div></{tag}>" for p in items)

    def given(items: list[str], blanks: list[str]) -> str:
        return "".join(f'<p class="fact">{escape(item)}</p>' for item in items) or "".join(map(_blank, blanks))

    slides = []

    def add(kind: str, body: str, note: str) -> None:
        number = len(slides) + 1
        unsure = " [Check the numbers in this note]" if numbers(note) - known else ""
        slides.append(
            f'<div class="slide {kind}" data-notes="{escape(note + unsure)}"><div class="body">{body}</div>'
            f'<footer>{escape(story.name)}<span>{number}</span></footer></div>'
        )

    notes = (story.notes + [""] * 5)[:5] + (plan.notes + [""] * 5)[:5]

    image = f'<img src="{escape(photo)}" alt="">' if photo else _icon(story.icon.value)
    add(f"dark cover {'with-photo' if photo else ''}", f'<div><h1>{t(story.name)}</h1><p class="lead">{t(story.tagline)}</p></div>{image}', notes[0])

    add("problem", f'<h2>{t(story.problem_headline)}</h2><div class="rows">{points(story.problems[:3])}</div>', notes[1])

    add("solution", f'<h2>{t(story.solution_headline)}</h2><ol class="steps">{points(story.steps[:4], "li")}</ol>'
                    f'<div class="pair">{points(story.differences[:2])}</div>', notes[2])

    segments = "".join(f"<div><h3>{t(s.who)}</h3><p>{t(s.why)}</p></div>" for s in story.segments[:3])
    found = "".join(f'<div><p class="fact">{escape(text)}</p></div>' for text in facts.market) + "".join(
        f'<div><p class="fact">{escape(f.text)}</p><a href="{escape(sources[f.source - 1]["url"])}" target="_blank" rel="noopener">'
        f'{escape(sources[f.source - 1]["title"][:80])}, {escape(urlparse(sources[f.source - 1]["url"]).netloc.removeprefix("www."))}</a></div>'
        for f in story.evidence[:3] if f.text and sources[f.source - 1]["url"].startswith(("http://", "https://"))
    )
    found = found or _blank("Add one market figure with its source")
    add("market", f'<h2>{t(story.market_headline)}</h2><div class="columns"><section><h4>Who pays first</h4><div class="rows">{segments}</div></section>'
                  f'<section><h4>What we found</h4><div class="rows">{found}</div></section></div>', notes[3])

    rows = "".join(f"<tr><th>{t(a.name)}</th><td>{t(a.good)}</td><td>{t(a.gap)}</td></tr>" for a in story.alternatives[:3])
    add("alternatives", f'<h2>{t(story.alternatives_headline)}</h2><table><tr><td></td><th>Does well</th><th>Falls short</th></tr>{rows}'
                        f'<tr class="ours"><th>{t(story.name)}</th><td>{t(story.our_good)}</td><td>{t(story.our_gap)}</td></tr></table>', notes[4])

    months = payback(e)
    headline = (f"One {e.unit} could pay for itself in about {months} month{'s' if months > 1 else ''}" if months
                else f"At these figures, one {e.unit} does not pay for itself")
    source = lambda field: "" if is_given(deck, field) else "Guess"
    guessing = not all(is_given(deck, field) for field in ("sales_per_month", "cost_per_sale", "fixed_cost_per_month", "upfront_cost"))
    table = "".join(
        f'<tr><th>{escape(label)}</th><td>{escape(shown)}</td><td class="from">{where}</td></tr>'
        for label, shown, where in [
            (f"Price per {e.sale}", money(e.currency, e.price), source("price")),
            ("Sales per month", f"{e.sales_per_month:,.0f}", source("sales_per_month")),
            (f"Cost per {e.sale}", money(e.currency, e.cost_per_sale), source("cost_per_sale")),
            ("Upkeep per month", money(e.currency, e.fixed_cost_per_month), source("fixed_cost_per_month")),
            ("Upfront cost", money(e.currency, e.upfront_cost), source("upfront_cost")),
        ])
    add("economics", f'<h2>{escape(headline)}</h2><div class="columns"><section><table>{table}</table>'
                     f'{"""<p class="small">Guesses are to be replaced by quotes and pilot results</p>""" if guessing else ""}</section>{_chart(e)}</div>', notes[5])

    phases = "".join(f'<li><h4>{escape(p.when)}</h4><h3>{t(p.goal)}</h3><p>{t(p.work)}</p><p class="test"><b>Move on when</b> {t(p.test)}</p></li>' for p in plan.phases[:3])
    add("rollout", f'<h2>{t(plan.rollout_headline)}</h2><ol class="phases">{phases}</ol>', notes[6])

    questions = "".join(f"<div><h3>{t(q.question)}</h3><p>{t(q.answer)}</p></div>" for q in plan.questions[:3])
    add("dark questions", f'<h2>{t(plan.questions_headline)}</h2><div class="rows">{questions}</div>', notes[7])

    add("proof", '<h2>What we have shown, and who we are</h2><div class="columns">'
        f'<section><h4>Results so far</h4>{given(facts.traction, ["Add a pilot, survey or sale you can prove", "Add a customer or venue that has said yes"])}</section>'
        f'<section><h4>Team</h4>{given(facts.team, ["Add each founder: name, role and most relevant work", "Add the skill you still need to hire"])}</section></div>', notes[8])

    amount = f'<p class="amount">{escape(facts.amount)}</p>' if facts.amount else _blank("Add how much you are raising, and for how long")
    add("dark ask", f'<h2>{t(plan.ask_headline)}</h2>{amount}<div class="trio">{points(plan.spending[:3])}</div>', notes[9])
    return slides


def render_deck(deck: Deck) -> str:
    """The whole deck as one HTML page."""
    page = TEMPLATE.read_text(encoding="utf-8")
    page = page.replace("{{title}}", escape(deck.story.name)).replace("{{theme}}", deck.story.theme)
    return page.replace("{{slides}}", "\n".join(render_slides(deck)))
