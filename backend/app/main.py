"""FastAPI surface for Rosetta: health, sandbox status, and the streaming run endpoint."""
from __future__ import annotations

import json

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sse_starlette.sse import EventSourceResponse

from .config import settings
from .graph import run_migration
from .llm import llm
from .models import MigrationRequest
from .sandbox import sandbox_kind

app = FastAPI(title="Rosetta", version="0.1.0",
              description="Verification-first AI code migration & refactor")

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/api/health")
async def health():
    return {
        "ok": True,
        "model": settings.rosetta_model,
        "ollama": await llm.ping(),
        "sandbox": sandbox_kind(),
        "sandbox_backend_requested": settings.sandbox_backend,
        "max_iterations": settings.max_repair_iterations,
    }


@app.post("/api/migrate")
async def migrate(req: MigrationRequest):
    """Stream the full analyze→spec→generate→run→repair loop as SSE events."""

    async def event_gen():
        async for ev in run_migration(req):
            yield ev.sse()

    return EventSourceResponse(event_gen())


@app.get("/api/sample")
async def sample():
    """A self-contained module that demos the loop end-to-end (JS -> Python migrate)."""
    return {
        "mode": "migrate",
        "source_language": "javascript",
        "target_language": "python",
        "filename": "textutil",
        "source_code": SAMPLE_JS,
    }


SAMPLE_JS = """// textutil.js — small, dependency-free text helpers
function slugify(text) {
  if (typeof text !== 'string') throw new Error('expected string');
  return text
    .trim()
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, '-')
    .replace(/^-+|-+$/g, '');
}

function titleCase(text) {
  return text
    .split(' ')
    .map((w) => (w.length === 0 ? w : w[0].toUpperCase() + w.slice(1).toLowerCase()))
    .join(' ');
}

function wordCount(text) {
  const trimmed = text.trim();
  if (trimmed === '') return 0;
  return trimmed.split(/\\s+/).length;
}

function truncate(text, max) {
  if (max < 0) throw new Error('max must be non-negative');
  if (text.length <= max) return text;
  if (max <= 3) return '.'.repeat(max);
  return text.slice(0, max - 3) + '...';
}

module.exports = { slugify, titleCase, wordCount, truncate };
"""
