from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api import (
    auth,
    capture,
    clarify,
    collaborators,
    demo,
    library,
    notifications,
    org,
    people,
    review,
    sop,
    workflows,
)
from app.config import get_settings
from app.skills.workflow_clarification import active_clarification_model


settings = get_settings()

app = FastAPI(title="Modus", version="0.3.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=[settings.frontend_origin],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth.router)
app.include_router(demo.router)
app.include_router(library.router)
app.include_router(notifications.router)
app.include_router(collaborators.router)
app.include_router(capture.router)
app.include_router(workflows.router)
app.include_router(clarify.router)
app.include_router(review.router)
app.include_router(sop.router)
app.include_router(people.router)
app.include_router(org.router)


@app.get("/health")
async def health() -> dict:
    return {
        "status": "ok",
        "llm_configured": demo.llm_configured(),
        "clarification": active_clarification_model(),
    }
