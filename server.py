"""
Web app: describe an idea, follow the agents, finish the deck.

Run with: uvicorn server:app
"""
import asyncio
import json
import logging
import os
import re
import threading
import time
import uuid
from pathlib import Path
from typing import Annotated, Literal

from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, HTMLResponse
from fastapi.concurrency import run_in_threadpool
from fastapi.staticfiles import StaticFiles
from groq import RateLimitError
from pydantic import BaseModel, Field, StringConstraints

from agents.pitch_deck.content import GUESSES, PHOTO_SLOTS, Deck, Facts, Photo, edit, is_given, to_do
from agents.pitch_deck.render import link, render_deck, render_slides
from graphs.market_research_graph import market_research_graph
from tools import photos

load_dotenv()
log = logging.getLogger("uvicorn.error")

ROUNDS = 2
MAX_WAITING = 5
RUN_TIMEOUT = 20 * 60  # seconds
UNDO_STEPS = 20
HERE = Path(__file__).parent
RUNS = HERE / "output" / "runs"  # one JSON file per run
SAMPLE = HERE / "templates" / "sample_deck.json"

app = FastAPI(title="Startup Pitch Deck")
runs: dict[str, dict] = {}
run_lock = threading.Lock()  # one run at a time, because all runs share one Groq quota
data_lock = threading.RLock()  # guards runs and their files

Line = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]


class Idea(BaseModel):
    idea: Annotated[str, StringConstraints(strip_whitespace=True, min_length=30, max_length=2000)]


class FactsUpdate(BaseModel):
    """Only the fields that are sent are changed."""
    market: list[Line] | None = Field(None, max_length=3)
    traction: list[Line] | None = Field(None, max_length=4)
    team: list[Line] | None = Field(None, max_length=5)
    amount: Annotated[str, StringConstraints(strip_whitespace=True, max_length=60)] | None = None


class DeckUpdate(BaseModel):
    edits: dict[str, float | Annotated[str, StringConstraints(max_length=600)]] = Field({}, max_length=40)
    confirm: dict[str, bool] = {}
    theme: Literal["wine", "forest", "harbor", "clay", "graphite"] | None = None


def _save(run_id: str) -> None:
    RUNS.mkdir(parents=True, exist_ok=True)
    temporary = RUNS / f"{run_id}.tmp"
    temporary.write_text(json.dumps(runs[run_id]), encoding="utf-8")
    temporary.replace(RUNS / f"{run_id}.json")


def _get(run_id: str) -> dict:
    with data_lock:
        if run_id not in runs:
            path = RUNS / f"{run_id}.json"
            if not re.fullmatch(r"[0-9a-f]{32}", run_id) or not path.exists():
                raise HTTPException(404, "This deck does not exist")
            run = json.loads(path.read_text(encoding="utf-8"))
            if run["status"] in ("queued", "running"):
                run.update(status="failed", error="The server restarted during this run. Try again.")
            runs[run_id] = run
        return runs[run_id]


def _get_deck(run_id: str) -> tuple[dict, Deck]:
    run = _get(run_id)
    if run["status"] != "done":
        raise HTTPException(409, "This deck is not finished")
    return run, Deck.model_validate(run["deck"])


def _store(run_id: str, run: dict, deck: Deck) -> dict:
    """Keep a changed deck, and the version before it for undo."""
    run["undo"] = [*run.get("undo", []), run["deck"]][-UNDO_STEPS:]
    run.update(deck=deck.model_dump(mode="json"), title=deck.story.name, theme=deck.story.theme)
    _save(run_id)
    return _view(run)


def _view(run: dict) -> dict:
    view = {k: v for k, v in run.items() if k not in ("deck", "undo")} | {"total_rounds": ROUNDS}
    if run["status"] == "done":
        deck = Deck.model_validate(run["deck"])
        view |= {
            "facts": run["deck"]["facts"], "to_do": to_do(deck),
            "slides": render_slides(deck), "photos": list(deck.photos), "can_undo": bool(run.get("undo")),
            "deck": {"story": run["deck"]["story"], "plan": run["deck"]["plan"]},
            "guesses": [{"id": f, "label": GUESSES[f], "value": getattr(deck.plan.economics, f), "given": is_given(deck, f),
                         "basis": {"sales_per_month": deck.plan.economics.volume_basis, "upfront_cost": deck.plan.economics.cost_basis}.get(f, "")} for f in GUESSES],
        }
    return view


def _run(run_id: str) -> None:
    run = runs[run_id]

    def on_progress(node: str, data: dict) -> None:
        with data_lock:
            if node == "note":
                run.update(data)
                return
            run["looking_up"] = None
            if node == "optimistic_analysis":
                run["case_for"] = data["optimistic_analysis"]
            elif node == "pessimistic_analysis":
                run["case_against"] = data["pessimistic_analysis"]
            elif node == "synthesis":
                run["synthesis"] = data["market_synthesis"]
            elif node == "innovation":
                run["rounds"].append({"proposal": data["current_proposal"]})
            elif node == "debate":
                run["rounds"][-1]["critique"] = data["current_critique"]

    async def pipeline() -> dict:
        return await asyncio.wait_for(
            market_research_graph(run["idea"], os.environ["GROQ_API_KEY"], ROUNDS, on_progress),
            RUN_TIMEOUT,
        )

    with run_lock:
        if run_id not in runs:  # deleted while waiting
            return
        run["status"] = "running"
        try:
            deck = asyncio.run(pipeline())["pitch_deck"]
            with data_lock:
                # What the founder typed while waiting wins over what was found in the description
                deck["facts"] |= {k: v for k, v in run["facts"].items() if v}
                run.update(deck=deck, title=deck["story"]["name"], theme=deck["story"]["theme"], status="done")
        except Exception as error:
            log.exception("Run failed")
            if isinstance(error, RateLimitError):
                run["error"] = "The Groq usage limit has been reached. Try again later; the daily limit can take hours to free up."
            elif isinstance(error, TimeoutError):
                run["error"] = "This run took too long and was stopped. Try again when fewer people are using it."
            else:
                run["error"] = "The run stopped because of an error. Your idea is saved, so you can try again."
            run["status"] = "failed"
        with data_lock:
            if run_id in runs:
                _save(run_id)


@app.post("/api/runs", status_code=201)
def start_run(body: Idea):
    if not os.getenv("GROQ_API_KEY"):
        raise HTTPException(503, "The server has no GROQ_API_KEY. Add it to .env and restart.")
    with data_lock:
        if sum(r["status"] == "queued" for r in runs.values()) >= MAX_WAITING:
            raise HTTPException(429, "Too many people are waiting. Try again in a few minutes.")
        run_id = uuid.uuid4().hex
        runs[run_id] = {"idea": body.idea, "status": "queued", "created": time.time(), "rounds": [], "facts": Facts().model_dump()}
        _save(run_id)
    threading.Thread(target=_run, args=(run_id,), daemon=True).start()
    return {"id": run_id}


@app.get("/api/runs")
def list_runs(ids: str = ""):
    """Short versions of the runs a browser remembers. Unknown ones are left out."""
    found = []
    for run_id in ids.split(",")[:50]:
        try:
            run = _get(run_id)
        except HTTPException:
            continue
        found.append({
            "id": run_id, "status": run["status"], "created": run["created"], "title": run.get("title") or run["idea"][:80], "theme": run.get("theme"),
            "left": len(to_do(Deck.model_validate(run["deck"]))) if run["status"] == "done" else None,
        })
    return found


@app.get("/api/runs/{run_id}")
def get_run(run_id: str):
    with data_lock:
        return _view(_get(run_id))


@app.delete("/api/runs/{run_id}", status_code=204)
def delete_run(run_id: str):
    with data_lock:
        if _get(run_id)["status"] == "running":
            raise HTTPException(409, "Wait for this run to finish before deleting it")
        del runs[run_id]
        (RUNS / f"{run_id}.json").unlink(missing_ok=True)


@app.patch("/api/runs/{run_id}/facts")
def update_facts(run_id: str, body: FactsUpdate):
    with data_lock:
        run = _get(run_id)
        facts = run["deck"]["facts"] if run["status"] == "done" else run["facts"]
        facts |= body.model_dump(exclude_none=True)
        _save(run_id)
        return _view(run)


@app.patch("/api/runs/{run_id}/deck")
def update_deck(run_id: str, body: DeckUpdate):
    with data_lock:
        run, deck = _get_deck(run_id)
        try:
            for path, value in body.edits.items():
                edit(deck, path, value)
        except ValueError as error:
            raise HTTPException(422, str(error)) from None
        for field, checked in body.confirm.items():
            if field in GUESSES:
                deck.confirmed = [f for f in deck.confirmed if f != field] + [field] * checked
        if body.theme:
            deck.story.theme = body.theme
        return _store(run_id, run, deck)


@app.post("/api/runs/{run_id}/undo")
def undo(run_id: str):
    with data_lock:
        run, _ = _get_deck(run_id)
        if run.get("undo"):
            deck = run["undo"].pop()
            run.update(deck=deck, title=deck["story"]["name"], theme=deck["story"]["theme"])
            _save(run_id)
        return _view(run)


@app.put("/api/runs/{run_id}/photos/{slot}")
async def set_photo(run_id: str, slot: str, request: Request):
    """Use the image sent as the request body."""
    if slot not in PHOTO_SLOTS:
        raise HTTPException(404, "This slide has no photo there")
    _get_deck(run_id)
    try:
        data = bytearray()
        async for chunk in request.stream():
            data += chunk
            if len(data) > photos.MAX_BYTES:
                raise ValueError("The photo is larger than 12 MB")
        photo = Photo(file=await run_in_threadpool(photos.store, bytes(data)))
    except ValueError as error:
        raise HTTPException(422, str(error)) from None

    def keep() -> dict:
        with data_lock:
            run, deck = _get_deck(run_id)
            deck.photos[slot] = photo
            return _store(run_id, run, deck)
    return await run_in_threadpool(keep)


@app.delete("/api/runs/{run_id}/photos/{slot}")
def remove_photo(run_id: str, slot: str):
    with data_lock:
        run, deck = _get_deck(run_id)
        if not deck.photos.pop(slot, None):
            return _view(run)
        return _store(run_id, run, deck)


@app.get("/images/{name}")
def get_image(name: str):
    if not (file := photos.path(name)):
        raise HTTPException(404, "No such photo")
    return FileResponse(file, media_type="image/jpeg", headers={"Cache-Control": "public, max-age=31536000, immutable"})


def _page(deck: Deck, download: bool = False) -> HTMLResponse:
    # Decks hold text from a model and the web: let their script run, but not as this site
    headers = {"Content-Security-Policy": "sandbox allow-scripts allow-popups allow-modals", "Cache-Control": "no-store"}
    if download:
        name = re.sub(r"[^a-z0-9]+", "-", deck.story.name.lower()).strip("-") or "pitch-deck"
        headers["Content-Disposition"] = f'attachment; filename="{name}.html"'
    return HTMLResponse(render_deck(deck) if download else render_deck(deck, link), headers=headers)


@app.get("/decks/{run_id}")
def get_deck(run_id: str, download: bool = False):
    with data_lock:
        return _page(_get_deck(run_id)[1], download)


@app.get("/sample")
def get_sample():
    return _page(Deck.model_validate_json(SAMPLE.read_text(encoding="utf-8")))


@app.get("/")
def index():
    return FileResponse(HERE / "static" / "index.html")


app.mount("/static", StaticFiles(directory=HERE / "static"))
