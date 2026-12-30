"""
Offline checks on the deck: no invented facts, correct sums, nothing unescaped.

Run with: python tests/test_deck.py
"""
import io
import sys
import tempfile
from pathlib import Path
from unittest.mock import patch

from PIL import Image

sys.path.insert(0, str(Path(__file__).parent.parent))

from agents.pitch_deck.content import (Alternative, Deck, Economics, Evidence, Phase, Photo, Pictured, Plan, Point, Question, Quoted, Segment, Story,
                                       Facts, cash, drop_unsupported, edit, numbers, payback, set_text, to_do, unsupported_numbers)
from agents.pitch_deck.render import money, render_deck, render_slides
from tools import photos

IDEA = "A perfume dispenser outside hotels. A single spray costs about 10 rupees. Asha Rao, a chemist, leads it."
SOURCES = [{"title": "Fragrance report", "url": "https://www.example.com/report", "text": "Sales of fragrance in India grew 12% in 2025."}]


def point(text="Plain words"):
    return Point(title="Title", detail=text)


def pictured():
    return Pictured(title="Title", detail="Plain words", icon="hotel")


def story(**changes):
    return Story(**{**dict(
        theme="wine", name="Perfume dispenser", tagline="Fresh scent", icon="spray-can", problem_headline="Guests forget perfume",
        problems=[pictured() for _ in range(3)], solution_headline="Pay for one spray", steps=[pictured() for _ in range(4)], differences=[point()] * 2,
        market_headline="Hotels come first", segments=[Segment(who="Guests", why="They forgot")] * 3, evidence=[],
        alternatives_headline="Bottles stay at home", alternatives=[Alternative(name="Bottle", good="Known", gap="Bulky")] * 3,
        our_good="Instant", our_gap="Needs refills", notes=["Say this"] * 5), **changes})


def plan(**changes):
    return Plan(**{**dict(
        economics=Economics(unit="machine", sale="spray", currency="₹", price=10, volume_basis="30 a day x 30 days", cost_basis="Pump and case", sales_per_month=900, cost_per_sale=4, fixed_cost_per_month=1400, upfront_cost=20000),
        rollout_headline="Start with one hotel", phases=[Phase(when="Months 1 to 3", goal="Build", work="Build it", test="It works")] * 3,
        questions_headline="Hard questions", questions=[Question(question="Will they pay?", answer="We do not know")] * 3,
        traction=[], team=[], amount=[], ask_headline="Find out if guests pay", spending=[point()] * 3, notes=["Say this"] * 5), **changes})


def deck(s=None, p=None, **changes):
    return Deck(**{**dict(idea=IDEA, story=s or story(), plan=p or plan(), sources=SOURCES), **changes})


def test_invented_facts_are_dropped():
    p = plan(traction=[Quoted(text="Pre-orders from 3 hotels", quote="3 hotel chains signed")],
             team=[Quoted(text="Asha Rao, chemist", quote="Asha Rao, a chemist"), Quoted(text="Alex Sharma", quote="Alex Sharma, ex-Samsung")],
             amount=[Quoted(text="₹4 million", quote="A single spray costs")])
    drop_unsupported(p, IDEA, [])
    assert not p.traction and not p.amount and [q.text for q in p.team] == ["Asha Rao, chemist"]


def test_evidence_must_match_its_source():
    good = Evidence(text="Fragrance sales grew 12%", quote="fragrance in India grew 12%", source=1)
    s = story(evidence=[good, Evidence(text="Sales grew 40%", quote="fragrance in India grew 12%", source=1),
                        Evidence(text="Grew 12%", quote="fragrance in India grew 12%", source=2), Evidence(text="Big", quote="not there", source=1)])
    drop_unsupported(s, IDEA, SOURCES)
    assert s.evidence == [good]


def test_unsupplied_numbers_are_found_fixed_or_marked():
    s = story(tagline="Used by 500 hotels", our_good="One spray for 10 rupees")
    assert unsupported_numbers(s, numbers(IDEA)) == {"tagline": "Used by 500 hotels"}
    assert "<mark" in render_slides(deck(s))[0]
    set_text(s, "tagline", "Used by hotels")
    set_text(s, "problems.1.detail", "Changed")
    assert s.problems[1].detail == "Changed" and not unsupported_numbers(s, numbers(IDEA))


def test_spelled_out_numbers_count():
    assert numbers("Above thirty percent, one tap, Tier-1, ten rupees") == {"30", "10"}
    assert not unsupported_numbers(story(tagline="Ten rupees a spray"), numbers(IDEA))


def test_payback():
    e = plan().economics  # 900 x (10 - 4) - 1400 = 4000 a month
    assert payback(e) == 5 and cash(e, 5)[-1] == 0
    assert payback(e, 0.1) is None
    assert money("₹", 1234567) == "₹12,34,567" and money("$", -1500) == "-$1,500" and money("$", 0.5) == "$0.50"


def test_text_is_escaped_and_gaps_are_shown():
    bad = '<img src=x onerror="alert(1)">'
    slides = render_slides(deck(story(name=bad, tagline=bad, notes=[bad] * 5), plan(ask_headline=bad)))
    assert len(slides) == 10 and "<img" not in "".join(slides)
    assert slides[8].count('class="blank"') == 2 and 'class="blank"' in slides[9]


def test_founder_can_finish_the_deck():
    d = deck()
    assert [i["id"] for i in to_do(d)] == ["market", "sales_per_month", "cost_per_sale", "fixed_cost_per_month", "upfront_cost", "traction", "team", "amount"]
    d.facts = Facts(market=["12 million visitors, Tourism Board"], traction=["40 paid sprays"], team=["Asha Rao, chemist"], amount="₹20 lakh")
    d.confirmed = ["sales_per_month", "cost_per_sale", "fixed_cost_per_month", "upfront_cost"]
    edit(d, "story.tagline", "Loved by 40 guests")
    edit(d, "plan.economics.upfront_cost", 40000)
    page = "".join(render_slides(d))
    assert not to_do(d) and 'class="blank"' not in page and "<mark" not in page and "Guess" not in page and "about 10 months" in page


def test_only_texts_and_amounts_can_be_edited():
    for path, value in [("idea", "x"), ("story.theme", "x"), ("story.steps.9.title", "x"), ("story.steps", "x"), ("story.__class__", "x"), ("story.steps.0.icon", "x"),
                        ("plan.economics.price", "x"), ("plan.economics.price", -1), ("plan.economics.price", float("nan")), ("story.tagline", 5),
                        ("facts.amount", 5), ("facts.team", "x"), ("facts.nope.0", "x"), ("photos.cover.file", "x")]:
        try:
            edit(deck(), path, value)
        except ValueError:
            continue
        raise AssertionError(path)


def test_facts_are_edited_on_the_slide():
    d = deck()
    for path, value in [("facts.team.0", "Asha"), ("facts.team.1", "Ravi"), ("facts.team.0", ""), ("facts.amount", " ₹20 lakh ")]:
        edit(d, path, value)
    edit(d, "plan.economics.sales_per_month", 500)
    assert d.facts.team == ["Ravi"] and d.facts.amount == "₹20 lakh" and "sales_per_month" in d.confirmed


def test_only_real_images_are_kept():
    with tempfile.TemporaryDirectory() as folder, patch.object(photos, "FOLDER", Path(folder)):
        out = io.BytesIO()
        Image.new("RGBA", (3000, 1000), "red").save(out, "PNG")
        name = photos.store(out.getvalue())
        with Image.open(photos.path(name)) as image:
            assert image.format == "JPEG" and image.size == (1600, 533)
        d = deck(photos={"cover": Photo(file=name)})
        assert f"../images/{name}" in render_slides(d)[0] and "data:image/jpeg;base64," in render_deck(d)
        for bad in (b"", b"<svg onload=alert(1)>", out.getvalue()[:50]):
            try:
                photos.store(bad)
            except ValueError:
                continue
            raise AssertionError(bad)
    assert photos.path("../../.env") is None


if __name__ == "__main__":
    for name, test in list(globals().items()):
        if name.startswith("test_"):
            test()
            print("ok", name)
