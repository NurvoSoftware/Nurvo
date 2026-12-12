"""Nurvo Backend - FastAPI application entry point."""

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

import db
from middleware.security_headers import SecurityHeadersMiddleware
from routers import admin, assignments, auth, classes, scenario, chat, record, score, sessions, stt, history

log = logging.getLogger(__name__)

# The family-emotion trace is INFO. Under uvicorn the app's loggers have no handler,
# so anything below WARNING is dropped unless it is given one here.
chat.emotion_trace.setLevel(logging.INFO)
chat.emotion_trace.propagate = False
_trace_handler = logging.StreamHandler()
_trace_handler.setFormatter(logging.Formatter("%(asctime)s %(name)s %(message)s"))
chat.emotion_trace.addHandler(_trace_handler)


@asynccontextmanager
async def lifespan(app: FastAPI):
    try:
        await db.init_pool()
    except Exception as exc:
        log.warning("DB unavailable, running without persistence: %s", exc)
    yield
    await db.close_pool()


app = FastAPI(
    title="Nurvo API",
    description="護理溝通情境遊戲 MVP 後端 API",
    version="0.1.0",
    lifespan=lifespan,
)

# Security headers on every response. Added before CORS so CORSMiddleware stays
# the outermost layer (added last) and still short-circuits OPTIONS preflight.
app.add_middleware(SecurityHeadersMiddleware)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173", "http://localhost:8080"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(admin.router, prefix="/api")
app.include_router(assignments.router, prefix="/api")
app.include_router(auth.router, prefix="/api")
app.include_router(classes.router, prefix="/api")
app.include_router(scenario.router, prefix="/api")
app.include_router(chat.router, prefix="/api")
app.include_router(record.router, prefix="/api")
app.include_router(score.router, prefix="/api")
app.include_router(sessions.router, prefix="/api")
app.include_router(stt.router, prefix="/api")
app.include_router(history.router, prefix="/api")


@app.get("/api/health")
async def health_check() -> dict[str, str]:
    return {"status": "ok"}
