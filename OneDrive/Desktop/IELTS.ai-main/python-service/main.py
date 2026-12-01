"""
main.py  -  Aven's essay-scoring service (FastAPI)

    GET  /health   is the service up and is the model loaded?
    POST /score    {"question": "...", "essay": "..."}  ->  the four IELTS criteria scores + the 21 features

Run (inside Docker this is done for you):   uvicorn main:app --host 0.0.0.0 --port 8000
Interactive page to try it in a browser:     http://localhost:8000/docs
"""
import os
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

MODEL_DIR = os.environ.get("MODEL_DIR", "/app/models/roberta_features_model")
MODEL_VERSION = os.environ.get("MODEL_VERSION") or None

state = {"scorer": None, "error": None}


@asynccontextmanager
async def lifespan(app):
    try:
        from scorer import EssayScorer              # imported here so the API can still start and report a clear error
        state["scorer"] = EssayScorer(MODEL_DIR, MODEL_VERSION)
        print(f"Model loaded from {MODEL_DIR} (version {state['scorer'].model_version})", flush=True)
    except Exception as exc:                        # keep the service alive and explain what is wrong in /health
        state["error"] = f"{type(exc).__name__}: {exc}"
        print("MODEL NOT LOADED:", state["error"], flush=True)
    yield


app = FastAPI(title="Aven essay scoring service", lifespan=lifespan)


class ScoreRequest(BaseModel):
    question: str = Field(min_length=3, max_length=4000)
    essay: str = Field(min_length=30, max_length=30000)


@app.get("/health")
def health():
    ok = state["scorer"] is not None
    return {"status": "ok" if ok else "model_not_loaded", "modelLoaded": ok,
            "modelVersion": state["scorer"].model_version if ok else None, "error": state["error"]}


@app.post("/score")
def score(request: ScoreRequest):
    if state["scorer"] is None:
        raise HTTPException(status_code=503, detail=f"Model is not loaded. {state['error']}")
    try:
        return state["scorer"].score(request.essay, request.question)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc))
