"""Thin async Ollama chat client + helpers for extracting code/JSON from replies."""
from __future__ import annotations

import json
import re

import httpx

from .config import settings


class OllamaClient:
    def __init__(self, base_url: str | None = None):
        self.base_url = (base_url or settings.ollama_base_url).rstrip("/")

    async def chat(
        self,
        system: str,
        user: str,
        *,
        model: str | None = None,
        temperature: float | None = None,
        num_ctx: int | None = None,
    ) -> str:
        """Single-shot chat completion. Returns the assistant message content."""
        payload = {
            "model": model or settings.rosetta_model,
            "stream": False,
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
            "options": {
                "temperature": settings.llm_temperature if temperature is None else temperature,
                "num_ctx": num_ctx or settings.llm_num_ctx,
            },
        }
        async with httpx.AsyncClient(timeout=600) as client:
            resp = await client.post(f"{self.base_url}/api/chat", json=payload)
            resp.raise_for_status()
            data = resp.json()
        return data.get("message", {}).get("content", "")

    async def ping(self) -> bool:
        try:
            async with httpx.AsyncClient(timeout=5) as client:
                r = await client.get(f"{self.base_url}/api/tags")
                return r.status_code == 200
        except Exception:
            return False


# ---- extraction helpers -------------------------------------------------------

_FENCE = re.compile(r"```(?:[a-zA-Z0-9_+-]*)\n(.*?)```", re.DOTALL)


def extract_code(text: str) -> str:
    """Pull the largest fenced code block; fall back to the raw text."""
    blocks = _FENCE.findall(text)
    if not blocks:
        return text.strip()
    return max(blocks, key=len).strip()


def sanitize_tests(tests: str) -> str:
    """Guarantee the generated oracle is runnable: it must import pytest and target.

    The single most common oracle defect is using `pytest.raises(...)` without
    importing pytest. We fix that deterministically rather than relying on the model,
    and ensure `import target` is present so the suite resolves the module under test.
    """
    code = tests.strip()
    needs_pytest = "pytest." in code and not re.search(r"^\s*import\s+pytest", code, re.M)
    needs_target = "target" in code and not re.search(
        r"^\s*(import\s+target|from\s+target\s+import)", code, re.M
    )
    prepend = []
    if needs_pytest:
        prepend.append("import pytest")
    if needs_target:
        prepend.append("import target")
    if prepend:
        code = "\n".join(prepend) + "\n" + code
    return code


def extract_json(text: str) -> dict:
    """Best-effort JSON object extraction from a model reply."""
    blocks = _FENCE.findall(text)
    candidates = blocks + [text]
    for c in candidates:
        c = c.strip()
        start, end = c.find("{"), c.rfind("}")
        if start == -1 or end == -1:
            continue
        try:
            return json.loads(c[start : end + 1])
        except json.JSONDecodeError:
            continue
    return {}


llm = OllamaClient()
