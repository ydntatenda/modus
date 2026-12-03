# workshop_kit

Builds a short hands-on workshop for one workflow: title, audience, objectives, an agenda that fits the session, one exercise in pairs with a ready-to-paste prompt, what good output looks like, the checks a person must make, and three things to keep doing. It is shaped for a monthly session where a local AI expert works with a team on a task the owner chose.

## public surface

```python
from app.skills.workshop_kit import build_workshop_kit

kit: WorkshopKit = await build_workshop_kit(workflow, minutes=90, client=None)
```

## who decides what

- **Code picks the focus.** The best scoring non-human opportunities on the workflow's adoption map (up to three), or the first procedure steps if nothing is assessed yet.
- **Code fixes the length.** The model is asked for an agenda that adds up to the session; `fit_agenda` rescales it in five-minute steps if it does not.
- **The model writes the session.** Structured output is `WorkshopKitDraft`.

## exports

`core/exports.workshop_kit_md` renders Markdown in code, PDF through WeasyPrint. `POST /workflows/{id}/workshop-kit` stores the latest kit per workflow.

## model

`OPENAI_WORKSHOP_MODEL` (default `gpt-5.4`), one `responses.parse` call, temperature 0.2.
