"""Profile extraction: a CV or a self-description becomes a typed Profile.

The caller redacts contact details first (core/redaction.py) when the
person asked for it. This skill only reads what it is given and is told
not to repeat contact details even if some slipped through.
"""
from __future__ import annotations

from typing import Any, Literal

from app.config import get_settings
from app.models.people import Profile

PROFILE_PROMPT = """
You are reading {source_description} for one member of a small business team.
Build a short work profile that helps plan how this person's role could change
as the team starts using AI tools. The goal is to give people time back and
build skills they keep, never to replace anyone, so describe strengths fairly.

Fill these fields:
- name: the name they go by. {name_rule}
- role_title: their current job title at this business if stated, otherwise
  their most recent title.
- summary: two plain sentences on what they do and what they bring.
- responsibilities: up to 8 short phrases for work they do now.
- skills: up to 10 short phrases, practical skills first.
- tools: software, systems and equipment they name (for example a till system,
  spreadsheets, accounting software, a scheduling app).
- ai_comfort: one of new, curious, confident, advanced.
  new = no mention of AI tools or says they have not used them.
  curious = has tried a chatbot or similar, or says they want to learn.
  confident = uses AI tools for real work tasks.
  advanced = has set up or taught AI tools for others.
  If the text says nothing about AI, use new.
- ai_comfort_note: a short quote or paraphrase of what they said about AI,
  or null.
- hours_per_week: only if stated, otherwise null.

Rules:
- Use only what the text says. Do not invent employers, dates or skills.
- Never include email addresses, phone numbers, street addresses or links,
  even if they appear in the text.
- British spelling, short phrases, no marketing language.

Text:
{text}
"""

SourceKind = Literal["cv", "self_description"]


def build_profile_prompt(text: str, *, source: SourceKind, name_hint: str | None) -> str:
    description = "a CV" if source == "cv" else "a short self-description"
    name_rule = (
        f'Use "{name_hint}" unless the text clearly gives a different preferred name.'
        if name_hint
        else "Use the name in the text."
    )
    return PROFILE_PROMPT.format(source_description=description, name_rule=name_rule, text=text)


async def extract_profile(
    text: str,
    *,
    source: SourceKind = "cv",
    name_hint: str | None = None,
    client: Any | None = None,
) -> Profile:
    if not text.strip():
        raise ValueError("there is no text to build a profile from")
    if client is None:
        from app.services.openai_client import get_openai_client  # noqa: PLC0415

        client = get_openai_client()
    settings = get_settings()
    response = await client.responses.parse(
        model=settings.openai_profile_model,
        input=build_profile_prompt(text, source=source, name_hint=name_hint),
        text_format=Profile,
        temperature=0,
    )
    profile: Profile | None = response.output_parsed
    if profile is None:
        raise RuntimeError("the profile model returned no structured output")
    if name_hint and not profile.name.strip():
        profile = profile.model_copy(update={"name": name_hint})
    return profile
