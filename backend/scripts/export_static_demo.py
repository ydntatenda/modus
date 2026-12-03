"""Export the sample bakery as static files for the hosted demo.

Writes what the sample screens read from the backend into
`frontend/public/demo/`, so `VITE_STATIC_DEMO=1 npm run build` produces a
site that runs with no backend and no API key. Every payload comes from the
real sample endpoints through FastAPI's test client, so the static demo shows
exactly what sample mode serves locally.

Run from `backend/`:

    python scripts/export_static_demo.py
"""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

os.environ["OPENAI_API_KEY"] = ""  # the static demo never has a key

BACKEND = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND))

from fastapi.testclient import TestClient  # noqa: E402

from app.demo import SAMPLE_ORG_NAME  # noqa: E402
from app.main import app  # noqa: E402

OUT = BACKEND.parent / "frontend" / "public" / "demo"


def fetch(client: TestClient, path: str):
    response = client.get(path)
    response.raise_for_status()
    return response


def write_json(name: str, payload) -> None:
    (OUT / name).write_text(json.dumps(payload, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    exports = OUT / "exports"
    exports.mkdir(exist_ok=True)

    with TestClient(app) as client:
        org = fetch(client, "/demo/org").json()
        write_json("org.json", org)
        write_json("sample.json", fetch(client, "/demo/sample").json())

        me = fetch(client, "/auth/me").json()
        me["org_name"] = SAMPLE_ORG_NAME
        me["org_slug"] = "sample-bakery"
        write_json("me.json", me)
        write_json("health.json", {"status": "ok", "llm_configured": False, "static_demo": True})

        files = {"adoption.md": "/demo/org/adoption/export.md"}
        for role in org["roles"]:
            member = role["member_id"]
            files[f"role-{member}.md"] = f"/demo/org/roles/{member}/export.md"
            files[f"role-{member}.pdf"] = f"/demo/org/roles/{member}/export.pdf"
        for kit in org["workshop_kits"]:
            workflow = kit["workflow_id"]
            files[f"kit-{workflow}.md"] = f"/demo/org/workshop/{workflow}/export.md"
            files[f"kit-{workflow}.pdf"] = f"/demo/org/workshop/{workflow}/export.pdf"
        for name, path in files.items():
            (exports / name).write_bytes(fetch(client, path).content)

    print(f"Wrote {len(list(OUT.rglob('*.*')))} files to {OUT}")


if __name__ == "__main__":
    main()
