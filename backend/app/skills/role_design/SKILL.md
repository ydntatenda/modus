# role_design

Writes an updated role for one person: what they keep, what AI now drafts for them to review, what AI handles while they spot-check, new parts of the role, skills to learn, a short training plan and a "what changes for you" note. The framing is growth: the prompt forbids suggesting fewer hours, a smaller role or replacement.

## public surface

```python
from app.skills.role_design import design_role

role: RoleRedesign = await design_role(inputs: RoleInputs, client=None)
```

## who decides what

- **Code decides the task lists.** `core/roles.build_role_inputs` takes every step the person is assigned to and buckets it by the step's adoption category. Steps not yet assessed stay with the person. Hours given back are the step estimates split evenly between the people who share a step.
- **The model writes prose only.** Its structured output (`RoleDraft`) has no task lists. `assemble_role` combines the computed lists with the prose, so a task cannot move from "you keep" to "AI handles" because of a model's wording. Notes the model writes for unknown step ids are ignored.
- **The training plan is pitched to comfort with AI.** Three or four weeks starting from the basics for someone new or curious, two or three for someone already confident. Weeks are renumbered from 1 and capped at six.

## storage and reruns

`POST /roles/{member_id}` stores the result in `org_artifacts` with a hash of the inputs. If nothing the role was built from has changed (profile, assignments, assessments), the stored version is returned and no model is called.

## exports

`core/exports.role_one_pager_md` renders the one-pager in code; PDF goes through WeasyPrint. Both carry the estimate note.

## model

`OPENAI_ROLES_MODEL` (default `gpt-5.4`), one `responses.parse` call with `RoleDraft`, temperature 0.2.
