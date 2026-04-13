from __future__ import annotations

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from pydantic import BaseModel, Field

from .config import STATIC_DIR, TEMPLATES_DIR
from .rag import ask_query


app = FastAPI(title="SpecPilot RAG", version="0.1.0")
app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")
templates = Jinja2Templates(directory=str(TEMPLATES_DIR))


class AskPayload(BaseModel):
    query: str = Field(min_length=8, max_length=500)


@app.get("/health")
def health() -> dict[str, bool]:
    return {"ok": True}


@app.get("/", response_class=HTMLResponse)
def home(request: Request) -> HTMLResponse:
    example_queries = [
        "Which sequence enables low-power mode without breaking wake-up interrupts?",
        "Why would LTSSM stay in Recovery.RcvrLock after equalization?",
        "Summarize the DMA reset requirements with citations.",
    ]
    return templates.TemplateResponse(
        request,
        "index.html",
        {
            "request": request,
            "example_queries": example_queries,
        },
    )


@app.post("/api/ask")
def ask(payload: AskPayload) -> dict:
    query = payload.query.strip()
    if not query:
        raise HTTPException(status_code=400, detail="Query cannot be empty.")

    try:
        return ask_query(query)
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc
