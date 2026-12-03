"""Stable hash of the graph payload the SOP renderer actually reads.

Lives next to `render_sop` so the renderer's view of the workflow and
the cache key for that view stay in lock-step. If the renderer ever
starts paying attention to a new field or stops paying attention to one
it currently reads, this is the one place that changes.
"""
from __future__ import annotations

import hashlib
import json

from app.models.graph import Workflow

# Bump when the renderer's prompt or outline changes shape, so SOPs cached
# under the old layout are re-rendered once instead of served stale.
RENDERER_VERSION = "sop-v2-kind-sections"


def sop_graph_hash(workflow: Workflow) -> str:
    """Return the SHA-256 hex of the workflow as the renderer sees it.

    `gaps`, step `assignees` and step `adoption` are stripped before
    hashing because the SOP renderer never reads them. Adding, removing, or resolving
    gaps therefore does not invalidate a cached render; any other graph
    change does, and so does a bump of RENDERER_VERSION.
    """
    payload = workflow.model_dump(mode="json")
    payload.pop("gaps", None)
    # The renderer does not read who does a step or how it maps to AI, so
    # assigning people or assessing a workflow never forces a re-render.
    for step in payload.get("steps", []):
        step.pop("assignees", None)
        step.pop("adoption", None)
    payload["_renderer_version"] = RENDERER_VERSION
    canonical = json.dumps(payload, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()
