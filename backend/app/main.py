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
        "filename": "money",
        "source_code": SAMPLE_JS,
    }


SAMPLE_JS = """// money.js — tiny money utilities
function parseAmount(str) {
  if (typeof str !== 'string') throw new Error('expected string');
  const cleaned = str.replace(/[$,\\s]/g, '');
  if (!/^-?\\d+(\\.\\d{1,2})?$/.test(cleaned)) throw new Error('invalid amount');
  return Math.round(parseFloat(cleaned) * 100);
}

function formatCents(cents) {
  const sign = cents < 0 ? '-' : '';
  const abs = Math.abs(cents);
  const dollars = Math.floor(abs / 100);
  const rem = String(abs % 100).padStart(2, '0');
  return `${sign}$${dollars}.${rem}`;
}

function splitEvenly(cents, n) {
  if (n <= 0) throw new Error('n must be positive');
  const base = Math.floor(cents / n);
  const out = new Array(n).fill(base);
  let remainder = cents - base * n;
  for (let i = 0; i < remainder; i++) out[i] += 1;
  return out;
}

module.exports = { parseAmount, formatCents, splitEvenly };
"""
