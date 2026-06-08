"""End-to-end smoke test of the verification loop against the built-in sample.

Runs the full analyze->spec->port->run->repair graph and prints each streamed event.
Usage:  python -m scripts.smoke
"""
import asyncio
import os
import sys

# Force the no-Docker path for this smoke test.
os.environ.setdefault("SANDBOX_BACKEND", "subprocess")

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.graph import run_migration  # noqa: E402
from app.main import SAMPLE_JS  # noqa: E402
from app.models import MigrationRequest, Mode  # noqa: E402


async def main():
    req = MigrationRequest(
        mode=Mode.MIGRATE,
        source_language="javascript",
        target_language="python",
        filename="money",
        source_code=SAMPLE_JS,
    )
    final = None
    async for ev in run_migration(req):
        tag = f"[{ev.type:9}] {ev.phase:8}"
        if ev.type == "status":
            print(f"{tag} {ev.message}")
        elif ev.type == "run":
            d = ev.data
            print(f"{tag} iter={ev.iteration} passed={d['passed']} "
                  f"failed={d['failed']} errors={d['errors']} success={d['success']}")
        elif ev.type == "diagnosis":
            print(f"{tag} {ev.data.get('diagnosis','')[:160]}")
        elif ev.type == "done":
            final = ev.data
            print(f"{tag} success={ev.data.get('success')} "
                  f"iterations={ev.data.get('iterations')}")
        elif ev.type == "error":
            print(f"{tag} {ev.message}")
    print("\n=== RESULT ===")
    print(final)


if __name__ == "__main__":
    asyncio.run(main())
