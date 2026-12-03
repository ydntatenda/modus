# profile_extraction

Turns a CV or a short self-description into a typed `Profile` (`app/models/people.py`): name, current title, a two-sentence summary, responsibilities, skills, tools, comfort with AI and, if stated, weekly hours. Role design reads it to suggest updated tasks and a training plan that fit the person.

## public surface

```python
from app.skills.profile_extraction import extract_profile

profile = await extract_profile(text, source="cv" | "self_description", name_hint=None, client=None)
```

`client` is for tests. The API passes nothing and the skill uses the shared OpenAI client.

## model

`OPENAI_PROFILE_MODEL` (default `gpt-5.4`), one `responses.parse` call with `Profile` as the structured output, temperature 0.

## privacy, and who does what

- **Redaction happens before this skill, in code.** `api/people.py` runs `core/redaction.redact_contact_details` on the text when "remove contact details" is ticked, which is the default. The skill never sees what was removed.
- **The prompt also forbids contact details** in the output, as a second line of defence for anything the pattern pass missed.
- **Profiles have no contact fields.** There is nowhere to store an email or phone number even if the model produced one.
- **The raw file is not kept.** The API parses the upload in a temporary directory and deletes it once the text is read.
- Consent is recorded on the row (`consent_given_at`) and the upload is refused without it.

## why ai_comfort is a four-step scale

Training plans differ most by starting point: someone who has never opened a chatbot needs a different first week from someone already using one for emails. Four labelled steps with a written rubric in the prompt are easier to check than a number. When the text says nothing about AI, the rubric says `new`, so nobody is assumed to be further along than they said.

## known limits

- A CV describes past jobs, so `role_title` can be a previous title when the current role is not stated. It is editable in the People page.
- Skills are taken from the text as written, so a modest CV produces a short skills list. The form path lets a person add to it.
