from __future__ import annotations
import logging
from pathlib import Path
from typing import Annotated

from fastapi import Depends, FastAPI, File, Header, HTTPException, UploadFile, Form
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from backend.config import get_settings
from backend.schemas import CareDocumentation, EvaluationItem, EvaluationSummary
from backend.services.pipeline import CareDocPipeline
from backend.services.evaluation import EvaluationService

settings = get_settings()
app = FastAPI(title="CareDoc AI API", version="1.0.0")

if settings.enable_cors:
    origins = [origin.strip() for origin in settings.allowed_origins.split(",") if origin.strip()]
    if not origins:
        origins = ["*"]
    app.add_middleware(
        CORSMiddleware,
        allow_origins=origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

pipeline = CareDocPipeline()

event_log = logging.getLogger("uvicorn.access")


def require_api_key(
    x_api_key: str | None = Header(None),
    authorization: str | None = Header(None),
) -> None:
    if not settings.api_key:
        return
    token = None
    if x_api_key:
        token = x_api_key
    elif authorization and authorization.startswith("Bearer "):
        token = authorization.split(" ", 1)[1]

    if token != settings.api_key:
        raise HTTPException(status_code=401, detail="Invalid or missing API key")


@app.exception_handler(Exception)
async def internal_error_handler(request, exc):
    event_log.exception("Unhandled exception: %s", exc)
    return JSONResponse(status_code=500, content={"detail": "Internal server error"})


@app.on_event("startup")
async def startup_event():
    auth_status = "enabled" if settings.api_key else "disabled"
    cors_status = "enabled" if settings.enable_cors else "disabled"
    event_log.info(
        "CareDoc AI backend starting at %s | auth=%s | cors=%s | allowed_origins=%s",
        settings.backend_url,
        auth_status,
        cors_status,
        settings.allowed_origins,
    )

evaluator = EvaluationService()


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/v1/process")
async def process(
    transcript: Annotated[str | None, Form()] = None,
    audio: UploadFile | None = File(default=None),
    _: None = Depends(require_api_key),
):
    audio_bytes = None
    suffix = ".wav"

    if audio is not None:
        audio_bytes = await audio.read()
        suffix = Path(audio.filename or "audio.wav").suffix or ".wav"

    if not transcript and audio_bytes is None:
        raise HTTPException(status_code=400, detail="Provide transcript text or an audio file.")

    result = pipeline.process(transcript=transcript, audio_bytes=audio_bytes, audio_suffix=suffix)
    return result.model_dump()


@app.post("/v1/evaluate")
async def evaluate(payload: list[dict], _: None = Depends(require_api_key)):
    items: list[EvaluationItem] = []
    for row in payload:
        items.append(
            EvaluationItem(
                prediction=CareDocumentation.model_validate(row["prediction"]),
                ground_truth=CareDocumentation.model_validate(row["ground_truth"]),
                latency_ms=int(row.get("latency_ms", 0)),
            )
        )
    summary: EvaluationSummary = evaluator.evaluate(items)
    return summary.model_dump()
