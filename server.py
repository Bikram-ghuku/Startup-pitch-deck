"""
Web frontend: describe an idea, follow the agents, open the finished deck.

Run with: uvicorn server:app
"""
import asyncio
import logging
import os
import threading
import uuid
from pathlib import Path

from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from groq import RateLimitError
from pydantic import BaseModel, Field

from graphs.market_research_graph import market_research_graph

load_dotenv()
log = logging.getLogger("uvicorn.error")

ROUNDS = 2
MAX_WAITING = 5
RUN_TIMEOUT = 40 * 60  # seconds; low Groq limits make the slide stage slow

app = FastAPI(title="Startup Pitch Deck")
jobs: dict[str, dict] = {}  # in memory: progress is lost when the server restarts
run_lock = threading.Lock()  # one run at a time, because all runs share one Groq quota


class Idea(BaseModel):
    idea: str = Field(min_length=30, max_length=2000)


def _run(job: dict) -> None:
    def on_progress(node: str, data: dict) -> None:
        if node == "slide":
            job.update(data)
        elif node == "optimistic_analysis":
            job["case_for"] = data["optimistic_analysis"]
        elif node == "pessimistic_analysis":
            job["case_against"] = data["pessimistic_analysis"]
        elif node == "synthesis":
            job["synthesis"] = data["market_synthesis"]
        elif node == "innovation":
            job["rounds"].append({"proposal": data["current_proposal"]})
        elif node == "debate":
            job["rounds"][-1]["critique"] = data["current_critique"]

    async def pipeline() -> dict:
        return await asyncio.wait_for(
            market_research_graph(job["idea"], os.environ["GROQ_API_KEY"], ROUNDS, on_progress),
            RUN_TIMEOUT,
        )

    with run_lock:
        job["status"] = "running"
        try:
            job["file"] = asyncio.run(pipeline())["pitch_deck_html"]
            job["status"] = "done"
        except Exception as error:
            log.exception("Run failed")
            if isinstance(error, RateLimitError):
                job["error"] = "The Groq usage limit has been reached. Try again later; the daily limit can take hours to free up."
            elif isinstance(error, TimeoutError):
                job["error"] = "This run took too long and was stopped. Try again when fewer people are using it."
            else:
                job["error"] = "The run stopped because of an error. Your idea is still in the box, so you can try again."
            job["status"] = "failed"


def _get(job_id: str) -> dict:
    if job_id not in jobs:
        raise HTTPException(404, "This run no longer exists")
    return jobs[job_id]


@app.post("/api/runs", status_code=201)
def start_run(body: Idea):
    idea = body.idea.strip()
    if len(idea) < 30:
        raise HTTPException(422, "Describe the idea in at least 30 characters")
    if not os.getenv("GROQ_API_KEY"):
        raise HTTPException(503, "The server has no GROQ_API_KEY. Add it to .env and restart.")
    if sum(j["status"] == "queued" for j in jobs.values()) >= MAX_WAITING:
        raise HTTPException(429, "Too many people are waiting. Try again in a few minutes.")
    job_id = uuid.uuid4().hex
    jobs[job_id] = {"idea": idea, "status": "queued", "rounds": []}
    threading.Thread(target=_run, args=(jobs[job_id],), daemon=True).start()
    return {"id": job_id}


@app.get("/api/runs/{job_id}")
def get_run(job_id: str):
    job = _get(job_id)
    return {**{k: v for k, v in job.items() if k != "file"}, "total_rounds": ROUNDS}


@app.get("/decks/{job_id}")
def get_deck(job_id: str, download: bool = False):
    job = _get(job_id)
    if job["status"] != "done":
        raise HTTPException(404, "This deck is not finished")
    return FileResponse(
        job["file"],
        media_type="text/html",
        filename="pitch-deck.html" if download else None,
        # The deck is model-written HTML: let its scripts run, but not as this site
        headers={"Content-Security-Policy": "sandbox allow-scripts allow-popups"},
    )


@app.get("/")
def index():
    return FileResponse(Path(__file__).parent / "static" / "index.html")
