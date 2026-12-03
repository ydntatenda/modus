"""Writes the hand-written sample organisation into backend/app/demo/org/.

All prose here (graphs, assessments, profiles, role text, the workshop
kit) is written by hand. The task lists in each role and the agenda
fit in the kit come from the same code the live path uses, so the
sample cannot drift from how the app computes them.

Run from backend/ with its virtual environment active:
    python scripts/sample_org/build.py
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from sources import (  # noqa: E402
    CAKE_EMAIL,
    CAKE_WALKTHROUGH,
    CLOSE_CHECKLIST_PHOTO,
    CLOSE_VOICE_MEMO,
    ORDER_SHEET_PHOTO,
    WASTAGE_SHEET,
)

from app.core.roles import build_role_inputs  # noqa: E402
from app.models.graph import Workflow  # noqa: E402
from app.models.org import HandsOnExercise, RoleDraft, TaskNote, TrainingWeek, WorkshopKitDraft, AgendaItem  # noqa: E402
from app.skills.role_design.skill import assemble_role  # noqa: E402
from app.skills.workshop_kit.skill import assemble_kit, pick_focus_steps  # noqa: E402

BACKEND = Path.cwd()
OUT = BACKEND / "app" / "demo" / "org"
OUT.mkdir(parents=True, exist_ok=True)
STAMP = "2026-11-27T19:00:00-05:00"

INES, TOMASZ, PRIYA, ROSA = "sample-ines", "sample-tomasz", "sample-priya", "sample-rosa"


def a(category, rationale, tool, note, minutes, runs, assumptions, effort, flags, check, confidence, evidence, source):
    return {
        "category": category,
        "rationale": rationale,
        "suggested_tool": tool,
        "tool_note": note,
        "time_saved": {"minutes_per_run": minutes, "runs_per_week": runs, "assumptions": assumptions},
        "effort": effort,
        "risk_flags": flags,
        "human_check": check,
        "confidence": confidence,
        "evidence": evidence,
        "source_label": source,
        "evidence_verified": True,
        "assessed_by": "sample",
    }


def header(label, modality, role=None):
    bits = ", ".join([modality] + ([role] if role else []))
    return f"=== Source: {label} ({bits}) ==="


def step(id, order, title, description, kind="procedure", inputs=(), outputs=(), tools=(), approver=None,
         rules=(), notes=None, terminal=False, assignees=(), adoption=None):
    return {
        "id": id, "order": order, "title": title, "description": description, "kind": kind,
        "executor": "human", "inputs": list(inputs), "outputs": list(outputs),
        "decision_rules": [dict(condition=c, then_step_id=t, else_step_id=e) for c, t, e in rules],
        "approver": approver, "tools_used": list(tools), "notes": notes, "terminal": terminal,
        "assignees": list(assignees), "adoption": adoption,
    }


# -- workflow A: the existing supplier reorder, with people and adoption -----------

WALK = "head baker walkthrough"
base = json.loads((BACKEND / "app" / "demo" / "sample_graph.json").read_text())
overlay_a = {
    "count_stock": ([TOMASZ], a(
        "keep_human", "Counting stock is hands-on work in the dry store, and the count is what everything after it trusts.",
        "none", None, 0, 1, "Runs once a week on Monday after close.", "low", [], None, 0.9,
        "I take the par sheet off the clipboard in the dry store and do a stock count", WALK)),
    "calculate_order": ([TOMASZ], a(
        "hand_to_ai", "The rule is fixed: par minus count, rounded up to the pack size. A shared sheet can do the sums the moment the counts are typed in.",
        "spreadsheet_automation", "A shared par sheet with the pack sizes in it works out each order quantity from the count.",
        20, 1, "Assumes about 25 lines worked out by hand in around 25 minutes today, leaving 5 minutes to type the counts.", "low", [],
        "Glance down the order column for anything that looks wrong before placing the order.", 0.85,
        "it's the par level minus what I counted, and then I round up to the supplier's pack size", WALK)),
    "check_budget": ([TOMASZ], a(
        "hand_to_ai", "Comparing a total with a fixed budget is a single formula once the order is in the sheet.",
        "spreadsheet_automation", "The same sheet totals the order and shows a red flag when it is over the weekly budget.",
        5, 1, "Assumes adding up the order by hand takes about 5 minutes.", "low", [],
        "If the flag is red, ask the owner before placing the order, as now.", 0.8,
        "check the order total against the weekly budget, which is six hundred pounds", WALK)),
    "get_owner_approval": ([INES], a(
        "keep_human", "The owner's yes is the control on spending, and it often involves a trade-off only she can make.",
        "none", None, 0, 0.3, "Assumes roughly one over-budget week in three.", "low", ["money_movement", "judgement_call"], None, 0.9,
        "If it's over six hundred, I can't send it myself, the owner has to approve it first", WALK)),
    "place_order": ([TOMASZ], a(
        "ai_assists", "Typing product codes is slow and easy to get wrong, but the order still goes out under the head baker's login and judgement.",
        "custom_gpt", "A custom GPT turns the order column into the portal's quick-order list of codes and quantities, ready to paste.",
        10, 1, "Assumes about 15 minutes typing codes today, down to 5 minutes pasting and checking.", "low", ["external_communication"],
        "Compare the pasted list with the order column before pressing submit.", 0.7,
        "you type in the product codes and quantities from the sheet", WALK)),
    "check_delivery": ([TOMASZ], a(
        "keep_human", "Counting lines, checking dates and probing chilled goods with the driver present is physical, and it is a food safety check.",
        "none", None, 0, 1, "Runs once a week on Wednesday morning.", "low", ["food_safety"], None, 0.95,
        "I probe the chilled stuff with the thermometer", WALK)),
    "match_invoice": ([TOMASZ], a(
        "ai_assists", "Lining up three documents line by line is where differences hide. AI can read the invoice PDF and flag every line that does not match, so the head baker only looks at the differences.",
        "document_extraction", "A custom GPT reads the invoice PDF, the order confirmation and the delivery note and lists any line where quantity or price differs.",
        15, 1, "Assumes about 20 minutes matching by hand today, down to 5 minutes reviewing the flagged lines.", "medium", ["money_movement"],
        "Check every flagged line yourself, and the totals, before anything is marked approved.", 0.8,
        "I match the invoice against the order confirmation and the signed delivery note", WALK)),
    "enter_invoice": ([TOMASZ], a(
        "ai_assists", "Many accounting packages can read the supplier and amounts from an attached invoice. A person still marks it approved for payment.",
        "accounting_integration", "Use the accounting software's invoice capture to fill in the bill from the PDF.",
        5, 1, "Assumes about 8 minutes of typing today, down to 3 minutes checking the captured fields.", "medium", ["payment_data", "money_movement"],
        "The head baker still checks the captured amounts and marks the invoice approved for payment.", 0.75,
        "I enter the invoice into the accounting software, attach the PDF", WALK)),
    "raise_credit_request": ([TOMASZ], a(
        "ai_assists", "The email always needs the same facts. A template or a short prompt drafts it from the delivery note, and the head baker adds the photo and sends it.",
        "email_drafting", "A saved prompt drafts the credit request from the delivery note number and the short or damaged lines.",
        10, 0.5, "Assumes a short or damaged delivery about every other week, and about 15 minutes to write the email from scratch.", "low", ["external_communication"],
        "Read the draft, attach the photo and check the delivery note number before sending.", 0.85,
        "I email their accounts team with the delivery note number, what was missing or broken", WALK)),
    "check_substitution": ([INES], a(
        "keep_human", "Whether a different flour works in a recipe is a baking judgement the owner makes.",
        "none", None, 0, 0.25, "Assumes a substitution about once a month.", "low", ["judgement_call"], None, 0.9,
        "I check with the owner, because some of the recipes don't work with a different flour", WALK)),
    "query_price": ([TOMASZ], a(
        "ai_assists", "Once the mismatch is flagged, the query email is routine to draft. Deciding to hold the invoice stays with a person.",
        "email_drafting", "A saved prompt drafts the price query with the invoice line, the agreed price and the difference.",
        10, 0.5, "Assumes a price difference about every other week.", "low", ["external_communication", "money_movement"],
        "Check the agreed price on the price list before sending, and mark the invoice on hold yourself.", 0.75,
        "I query it with the supplier before anything gets paid", WALK)),
}
for s in base["steps"]:
    if s["id"] in overlay_a:
        s["assignees"], s["adoption"] = overlay_a[s["id"]][0], overlay_a[s["id"]][1]
    else:
        s["assignees"], s["adoption"] = ([ROSA] if s["kind"] == "handoff" else []), None
workflow_a = Workflow.model_validate(base)

# -- workflow B: custom cake orders ---------------------------------------------------

L_WALK, L_MAIL, L_SHEET = "front of house walkthrough", "customer email thread", "photo of the order sheet"
transcript_b = "\n\n".join([
    f"{header(L_WALK, 'text', 'operator')}\n{CAKE_WALKTHROUGH}",
    f"{header(L_MAIL, 'email')}\n{CAKE_EMAIL}",
    f"{header(L_SHEET, 'image')}\n{ORDER_SHEET_PHOTO}",
])
workflow_b = Workflow.model_validate({
    "id": "00000000-0000-4000-8000-000000000002",
    "name": "Custom cake order intake",
    "description": "Front of house takes a custom cake order from first enquiry to collection: checks the date against lead times and kitchen capacity, agrees the design and allergens, prices it, takes a deposit, briefs the kitchen and keeps the customer informed.",
    "unit": "Front of house",
    "source_modality": "text",
    "source_transcript": transcript_b,
    "created_at": STAMP, "updated_at": STAMP,
    "steps": [
        step("log_enquiry", 1, "Log the enquiry in the cake order book",
             "Whether the customer phones, emails or comes to the counter, write their name, the date they want and a callback number in the cake order book straight away.",
             inputs=["Customer enquiry"], outputs=["Entry in the cake order book"], tools=["Cake order book", "Email"], assignees=[PRIYA],
             adoption=a("ai_assists", "Email enquiries can be read and summarised into the order book format, so nothing is missed; phone and counter enquiries still need a person.",
                        "email_drafting", "A custom GPT turns an emailed enquiry into the order book fields and a list of questions still to ask.",
                        3, 8, "Assumes about eight enquiries a week, half by email, saving about 6 minutes on each emailed one.", "low", ["customer_data"],
                        "Check the date and phone number against the email before writing them in the book.", 0.7,
                        "I write it in the cake order book straight away with their name, the date they want it and a number to call them back", L_WALK)),
        step("check_date", 2, "Check the date against lead times and kitchen capacity",
             "Check the date gives at least three days for a standard cake and two weeks for a tiered wedding cake, and that the production calendar has fewer than six custom cakes that day.",
             inputs=["Requested date", "Production calendar"], outputs=["Date confirmed or alternative offered"], tools=["Production calendar"],
             rules=[("The date is too soon or the day already has six custom cakes", "offer_alternative", None)], assignees=[PRIYA],
             adoption=a("ai_assists", "The lead-time rule is mechanical, but the calendar on the wall is not shared. A shared calendar or sheet with the daily count would answer it at the counter.",
                        "scheduling", "A shared production calendar that counts custom cakes per day and shows the earliest free date for each cake type.",
                        4, 8, "Assumes about five minutes walking to the kitchen calendar for each enquiry today.", "medium", [],
                        "Ask the head baker before overriding a full day.", 0.65,
                        "Most weeks the limit is six custom cakes a day", L_WALK)),
        step("agree_design", 3, "Agree the design and ask about allergies",
             "Agree size, sponge, filling, decoration and any writing. Always ask about allergies, even if the customer does not mention them, and record the answer on the order sheet.",
             inputs=["Customer's ideas"], outputs=["Design and allergy notes"], tools=["Kitchen order sheet"], assignees=[PRIYA],
             adoption=a("keep_human", "This is the conversation with the customer, and asking about allergies every time is a safety habit that should stay with a person.",
                        "none", None, 0, 8, "Assumes about eight orders a week.", "low", ["food_safety", "customer_data"], None, 0.9,
                        "I always ask about allergies, every single time, even if they don't mention it", L_WALK)),
        step("price_order", 4, "Price the cake from the price list",
             "Start from the base price for the size and add tiers, fresh flowers and sugar figures from the price list. Write the total on the order sheet. Ask the owner what to charge for anything unusual.",
             inputs=["Design notes", "Price list"], outputs=["Price on the order sheet"], tools=["Price list", "Calculator"], approver="Owner (unusual requests)", assignees=[PRIYA],
             adoption=a("hand_to_ai", "A price list with add-ons is a lookup and a sum. A small sheet or custom GPT with the price list does it the same way every time.",
                        "spreadsheet_automation", "A price calculator sheet: pick the size and tick the add-ons, and it gives the total and the 50% deposit.",
                        4, 8, "Assumes about five minutes on the calculator per order today.", "low", [],
                        "Check the total looks right, and still ask the owner about anything not on the list.", 0.8,
                        "Base price by size, then add-ons for tiers, fresh flowers, sugar figures", L_WALK)),
        step("take_deposit", 5, "Take a 50% deposit to confirm the booking",
             "Take half the price on the card machine, or send a payment link if the customer is not in the shop. The date is not held until the deposit is paid.",
             inputs=["Price"], outputs=["Deposit paid"], tools=["Card machine", "Payment link"], assignees=[PRIYA],
             adoption=a("keep_human", "Taking payment stays with a person. AI has no part in moving money here.",
                        "none", None, 0, 8, "Assumes about eight deposits a week.", "low", ["payment_data", "money_movement"], None, 0.9,
                        "We take a fifty per cent deposit to confirm, on the card machine or by a payment link", L_WALK)),
        step("brief_kitchen", 6, "Fill in the kitchen order sheet",
             "Fill in the carbon copy order sheet, pin the top copy on the production board for the day before collection, and keep the bottom copy in the book.",
             inputs=["Design and allergy notes", "Price", "Deposit"], outputs=["Order sheet on the production board"], tools=["Kitchen order sheet"], assignees=[PRIYA],
             adoption=a("ai_assists", "The sheet repeats details already written in the book. Filling it from the same record saves copying, but the paper copy on the board is what the kitchen works from.",
                        "form_or_checklist", "A simple order form that prints the kitchen sheet and saves the record, so details are written once.",
                        3, 8, "Assumes about five minutes copying details by hand per order.", "medium", ["customer_data"],
                        "Read the printed sheet, especially allergies, before pinning it up.", 0.6,
                        "I fill in the kitchen order sheet, the carbon copy one", L_WALK)),
        step("send_confirmation", 7, "Email the customer a confirmation",
             "Email the date, collection time, what was ordered, the price, the deposit paid and the balance due.",
             inputs=["Order sheet"], outputs=["Confirmation email"], tools=["Email"], assignees=[PRIYA],
             adoption=a("ai_assists", "Copying the last email and editing it is where the wrong flavour slipped through. A prompt that drafts the email from the order sheet fields removes the copying.",
                        "email_drafting", "A custom GPT drafts the confirmation from the order details using the bakery's own wording.",
                        8, 8, "Assumes about ten minutes per confirmation today, down to two minutes checking the draft.", "low", ["customer_data", "external_communication"],
                        "Check the date, flavour, allergies and amounts against the order sheet before sending.", 0.85,
                        "I usually copy the last one I sent and change the details, which is where mistakes creep in", L_WALK)),
        step("send_reminder", 8, "Send a reminder two days before collection",
             "Two days before collection, text or email the customer with the collection time and the balance due.",
             inputs=["Order book"], outputs=["Reminder sent"], tools=["Email", "Text message"], terminal=False, assignees=[PRIYA],
             adoption=a("hand_to_ai", "A reminder from a template on a fixed date is the kind of step that gets missed when the shop is busy. Scheduled reminders send it every time.",
                        "scheduling", "Scheduled reminder emails or texts, set when the order is confirmed, using a fixed template.",
                        5, 8, "Assumes about five minutes per reminder, and that reminders are sometimes missed today.", "low", ["customer_data", "external_communication"],
                        "Spot-check the next day's reminders each morning.", 0.75,
                        "Two days before collection I send a reminder, by text or email, with the balance and the collection time", L_WALK)),
        step("hand_over", 9, "Hand over the cake and take the balance",
             "At collection, check the cake against the order sheet with the customer, take the balance and have them sign the bottom copy.",
             inputs=["Cake", "Order sheet"], outputs=["Balance paid", "Signed copy"], tools=["Card machine"], terminal=True, assignees=[PRIYA],
             adoption=a("keep_human", "Handing over a cake and checking it with the customer is a face-to-face moment that stays human.",
                        "none", None, 0, 8, "Assumes about eight collections a week.", "low", ["payment_data", "money_movement"], None, 0.95,
                        "I check the cake against the order sheet with them, take the balance", L_WALK)),
        step("offer_alternative", 10, "Offer the nearest date that works",
             "When the date is too soon or the day is full, offer the nearest date that works. If the customer does not want it, decline politely.",
             kind="exception", outputs=["Alternative date or polite decline"], assignees=[PRIYA],
             adoption=a("ai_assists", "With a shared calendar the nearest free date is a lookup; the conversation stays with front of house.",
                        "scheduling", "The shared production calendar shows the next free date for the cake type.",
                        3, 2, "Assumes about two full or too-soon requests a week.", "medium", [],
                        "Offer the date yourself and explain why.", 0.6,
                        "If the day's full or it's too soon, I offer them the nearest date that works", L_WALK)),
        step("check_allergen_request", 11, "Check nut free or gluten free requests with the head baker",
             "When a customer asks for nut free or gluten free, do not promise anything at the counter. Check with the head baker first, because the kitchen cannot guarantee nut free and gluten free needs a separate bake.",
             kind="exception", outputs=["Yes or no from the head baker"], approver="Head baker", assignees=[PRIYA, TOMASZ],
             adoption=a("keep_human", "Allergen promises carry real risk to a customer and depend on how the kitchen is set up. A person decides, every time.",
                        "none", None, 0, 2, "Assumes about two allergen requests a week.", "low", ["food_safety", "legal_or_compliance"], None, 0.95,
                        "we can't guarantee nut free with how the kitchen is set up", L_WALK)),
        step("handle_change", 12, "Handle a change after confirmation",
             "Accept changes up to a week before collection. Closer than that, check with the head baker first, because the sponges may already be baked and frozen.",
             kind="exception", outputs=["Updated order sheet and confirmation"], approver="Head baker (inside a week)", assignees=[PRIYA],
             adoption=a("ai_assists", "Once the change is agreed, the updated confirmation can be drafted the same way as the first one.",
                        "email_drafting", "The confirmation prompt drafts the updated email from the changed order.",
                        6, 1, "Assumes about one change a week.", "low", ["customer_data", "external_communication"],
                        "Check with the head baker before agreeing a change inside a week.", 0.7,
                        "I can change it up to a week before without a fuss", L_WALK)),
        step("minimum_notice", 13, "Standard cakes need three days and tiered wedding cakes two weeks",
             "Do not take a standard custom cake with less than three days' notice, or a tiered wedding cake with less than two weeks.", kind="policy"),
        step("deposit_terms", 14, "Deposits are not refundable inside seven days",
             "The deposit is not refundable within seven days of the collection date, as stated on the website.", kind="policy"),
        step("courier_delivery", 15, "Deliveries over five miles go to the courier",
             "Deliveries more than five miles away are booked with the courier by the owner.", kind="handoff", assignees=[INES]),
    ],
    "gaps": [
        {"id": "gap_unusual_price", "step_id": "price_order", "field": None, "description": "No guide for pricing unusual requests when the owner is not available.", "severity": "minor", "resolved": False, "resolution": None},
        {"id": "gap_missed_reminder", "step_id": "send_reminder", "field": None, "description": "Nobody owns the reminder on busy days, so it is sometimes missed.", "severity": "important", "resolved": False, "resolution": None},
    ],
})

# -- workflow C: end of day close ---------------------------------------------------

C_PHOTO, C_MEMO, C_SHEET = "photo of the close-down checklist", "closing voice memo", "wastage log export"
transcript_c = "\n\n".join([
    f"{header(C_PHOTO, 'image')}\n{CLOSE_CHECKLIST_PHOTO}",
    f"{header(C_MEMO, 'voice', 'operator')}\n{CLOSE_VOICE_MEMO}",
    f"{header(C_SHEET, 'spreadsheet')}\n{WASTAGE_SHEET}",
])
workflow_c = Workflow.model_validate({
    "id": "00000000-0000-4000-8000-000000000003",
    "name": "End of day close and wastage log",
    "description": "At closing, front of house counts what is left, records wastage, sends surplus to the food bank, cashes up and reconciles card takings, logs fridge temperatures, locks up and sends the owner the day's numbers.",
    "unit": "Front of house",
    "source_modality": "voice",
    "source_transcript": transcript_c,
    "created_at": STAMP, "updated_at": STAMP,
    "steps": [
        step("count_left", 1, "Count what is left and fill in the wastage sheet",
             "From quarter to five, go along every shelf, count what is left line by line and write it on the paper wastage sheet.",
             outputs=["Wastage sheet for the day"], tools=["Wastage sheet"], assignees=[PRIYA],
             adoption=a("keep_human", "Counting the shelves is hands-on. Typing it up is the slow part, which the next step handles.",
                        "none", None, 0, 6, "Runs six days a week.", "low", [], None, 0.85,
                        "I go along every shelf and count what's left, line by line, and write it on the wastage sheet", C_MEMO)),
        step("bin_cream", 2, "Bin anything with fresh cream",
             "Put cream cakes, eclairs and anything else with fresh cream in the bin.",
             outputs=["Cream items binned"], assignees=[PRIYA],
             adoption=a("keep_human", "A food safety rule applied by hand at the shelf.", "none", None, 0, 6, "Runs six days a week.", "low", ["food_safety"], None, 0.95,
                        "Cream cakes, eclairs, anything with fresh cream, that goes in the bin", C_MEMO)),
        step("food_bank", 3, "Bag bread and plain bakes for the food bank",
             "Put the bread and plain bakes in the food bank crate before the half five collection.",
             outputs=["Food bank crate ready"], assignees=[PRIYA],
             adoption=a("keep_human", "Physical work with a fixed collection time.", "none", None, 0, 6, "Runs six days a week.", "low", [], None, 0.95,
                        "The bread and the plain bakes go in the crate for the food bank", C_MEMO)),
        step("cash_up", 4, "Cash up and print the Z report",
             "Count the float back to £150, count the rest of the cash, and print the Z report from the till.",
             inputs=["Till"], outputs=["Z report", "Cash count"], tools=["Till"],
             rules=[("The cash is out by more than £5 after a recount", "note_discrepancy", None)], assignees=[PRIYA],
             adoption=a("keep_human", "Handling cash stays with a person.", "none", None, 0, 6, "Runs six days a week.", "low", ["money_movement"], None, 0.95,
                        "Count the float back to a hundred and fifty pounds", C_MEMO)),
        step("match_card", 5, "Match card takings to the Z report",
             "Run the card machine end of day and check its total matches the card line on the Z report.",
             inputs=["Card machine slip", "Z report"], outputs=["Card total checked"], tools=["Card machine"],
             rules=[("The card total does not match the Z report", "note_discrepancy", None)], assignees=[PRIYA],
             adoption=a("ai_assists", "A two-number comparison, but it is checking money. A phone photo of both slips read by AI can do the comparison and fill the totals into the daily summary, with a person confirming.",
                        "document_extraction", "Snap the card slip and the Z report; a custom GPT reads both totals and says whether they match.",
                        3, 6, "Assumes about five minutes comparing and writing the totals down by hand.", "medium", ["payment_data"],
                        "Confirm the two totals on the slips yourself before signing off.", 0.6,
                        "The total on the card machine slip should match the card line on the Z report", C_MEMO)),
        step("log_temps", 6, "Record fridge and display temperatures",
             "Write the temperature of both fridges and the display on the log on the fridge door.",
             outputs=["Temperature log entry"], tools=["Temperature log"],
             rules=[("A fridge or the display is over 5°C", "fridge_too_warm", None)], assignees=[PRIYA],
             adoption=a("keep_human", "A food safety record a person reads off the thermometer and signs.", "none", None, 0, 6, "Runs six days a week.", "low", ["food_safety", "legal_or_compliance"], None, 0.9,
                        "Temperatures next, both fridges and the display, written on the temperature log", C_MEMO)),
        step("lock_up", 7, "Clean down, lock up and set the alarm",
             "Clean down, mop, lock the back door and set the alarm.", assignees=[PRIYA],
             adoption=a("keep_human", "Physical work and building security.", "none", None, 0, 6, "Runs six days a week.", "low", [], None, 0.95,
                        "Then clean down, mop, lock the back door, set the alarm", C_MEMO)),
        step("send_summary", 8, "Send the owner the day's numbers",
             "Text the owner the takings, cash and card totals, wastage and anything unusual.",
             inputs=["Z report", "Card total", "Wastage sheet"], outputs=["Daily summary to the owner"], tools=["Text message"], assignees=[PRIYA],
             adoption=a("hand_to_ai", "The summary is the same shape every day and built from numbers already on paper. A form on the phone fills it in and a model writes the message, so nobody types a long text on the bus.",
                        "form_or_checklist", "A short closing form on the phone collects the totals, wastage and notes and sends the owner a tidy summary.",
                        12, 6, "Assumes about fifteen minutes typing the text today, down to three minutes filling the form.", "low", [],
                        "Read the summary before it sends.", 0.8,
                        "I text the owner the takings, the cash and card totals, the wastage, and anything odd", C_MEMO)),
        step("note_discrepancy", 10, "Note a till or card discrepancy for the owner",
             "When the cash is still out by more than £5 after a recount, or the card total does not match, write it on the Z report and leave a note for the owner. Do not try to fix it.",
             kind="exception", outputs=["Note for the owner"], assignees=[PRIYA],
             adoption=a("keep_human", "A discrepancy needs a person's honest note, and the owner looks into it.", "none", None, 0, 0.5, "Assumes about one discrepancy every two weeks.", "low", ["money_movement"], None, 0.9,
                        "I write it on the Z report and leave a note for the owner", C_MEMO)),
        step("fridge_too_warm", 11, "Move stock and tell the owner if a fridge is too warm",
             "If a fridge or the display is over 5°C, move the stock to the other fridge and tell the owner straight away.",
             kind="exception", outputs=["Stock moved", "Owner told"], assignees=[PRIYA],
             adoption=a("keep_human", "Food safety, acted on immediately by a person.", "none", None, 0, 0.2, "Assumes this happens rarely.", "low", ["food_safety"], None, 0.95,
                        "If anything's over five degrees I tell the owner straight away", C_MEMO)),
        step("type_wastage", 9, "Type the week's wastage sheets into the spreadsheet",
             "On Monday, the bookkeeper types the week's paper wastage sheets into the wastage spreadsheet.",
             kind="procedure", inputs=["Paper wastage sheets"], outputs=["Wastage spreadsheet"], tools=["Spreadsheet"], terminal=True, assignees=[ROSA],
             adoption=a("hand_to_ai", "Typing up handwritten sheets is slow and the handwriting is hard to read. Photos of each day's sheet can be read into the spreadsheet rows, with a person checking anything flagged as unclear.",
                        "document_extraction", "Photograph each day's sheet; a custom GPT reads it into rows for the wastage spreadsheet and marks anything it cannot read.",
                        40, 1, "Assumes about an hour on Mondays typing six sheets today, down to twenty minutes checking.", "medium", [],
                        "Check any row marked unclear against the paper sheet.", 0.75,
                        "on Monday someone types it into the spreadsheet, which takes ages and the handwriting's not always great", C_MEMO)),
        step("cream_never_next_day", 12, "Fresh cream items are never sold the next day",
             "Anything with fresh cream left at close is binned, never sold the next day.", kind="policy"),
        step("weekly_bake_review", 13, "Owner and head baker review wastage weekly",
             "Every Monday the owner and the head baker look at the week's wastage and change the bake quantities.",
             kind="handoff", assignees=[INES, TOMASZ]),
    ],
    "gaps": [
        {"id": "gap_cover_close", "step_id": None, "field": None, "description": "No named cover for closing on days front of house is off.", "severity": "important", "resolved": False, "resolution": None},
    ],
})

workflows = [workflow_a, workflow_b, workflow_c]

# -- people ------------------------------------------------------------------------

people = [
    {"id": INES, "source": "sample", "redacted": True, "profile": {
        "name": "Ines Calder", "role_title": "Owner and manager",
        "summary": "Runs the bakery day to day, sets prices and budgets, and signs off spending. Came to baking from twelve years managing a café, so she knows the numbers as well as the counter.",
        "responsibilities": ["Approve orders over budget", "Set prices and the weekly budget", "Decide on supplier substitutions", "Book courier deliveries", "Review wastage with the head baker", "Hire and train staff"],
        "skills": ["Pricing and budgeting", "Supplier relationships", "Staff training", "Customer service"],
        "tools": ["Accounting software", "Email", "Spreadsheets", "Card machine"],
        "ai_comfort": "curious", "ai_comfort_note": "Has used ChatGPT to rewrite the website menu and wants the team to try it on paperwork.", "hours_per_week": 50}},
    {"id": TOMASZ, "source": "sample", "redacted": True, "profile": {
        "name": "Tomasz Reid", "role_title": "Head baker",
        "summary": "Leads the kitchen, runs production and does the weekly supplier order and invoice check. Trained as a pastry chef and keeps the recipes and par levels.",
        "responsibilities": ["Run daily production", "Count stock and place the weekly order", "Check deliveries and food safety", "Match supplier invoices", "Advise on allergen requests", "Plan bake quantities"],
        "skills": ["Bread and pastry", "Food safety (level 3)", "Stock control", "Recipe costing"],
        "tools": ["Par sheet", "Supplier portal", "Accounting software", "Probe thermometer"],
        "ai_comfort": "new", "ai_comfort_note": "Has not used AI tools and is wary of anything that touches the recipes.", "hours_per_week": 45}},
    {"id": PRIYA, "source": "sample", "redacted": True, "profile": {
        "name": "Priya Sethi", "role_title": "Front-of-house lead",
        "summary": "Runs the counter, takes every custom cake order and closes the shop most days. Previously worked in events, so she is organised with customers and dates.",
        "responsibilities": ["Take custom cake orders", "Run the counter", "Close the shop and cash up", "Keep the temperature log", "Email customer confirmations"],
        "skills": ["Customer service", "Order taking", "Cash handling", "Social media"],
        "tools": ["Till", "Card machine", "Email", "Phone"],
        "ai_comfort": "confident", "ai_comfort_note": "Uses ChatGPT to write social media posts and is keen to use it for emails.", "hours_per_week": 38}},
    {"id": ROSA, "source": "sample", "redacted": True, "profile": {
        "name": "Rosa Lindqvist", "role_title": "Bookkeeper (part time)",
        "summary": "Keeps the books one day a week: the Friday payment run, the wastage spreadsheet and the monthly accounts. Works for two other small businesses as well.",
        "responsibilities": ["Pay approved invoices on Fridays", "Type up the wastage log", "Monthly accounts", "VAT returns"],
        "skills": ["Bookkeeping", "Spreadsheets", "Accounting software", "VAT"],
        "tools": ["Accounting software", "Spreadsheets", "Online banking"],
        "ai_comfort": "confident", "ai_comfort_note": "Uses her accounting software's invoice capture with another client.", "hours_per_week": 8}},
]
for p in people:
    p["consent_note"] = "Fictional person for the Modus demo. The CV-style profile is written by hand; no real person's data is used."
    p["created_at"] = STAMP

# -- roles: computed task lists, hand-written prose -----------------------------------

from app.models.people import Profile  # noqa: E402

pairs = [(str(w.id), w) for w in workflows]
drafts = {
    INES: RoleDraft(
        updated_title="Owner and manager",
        summary="You keep every decision about money, suppliers and recipes. The paperwork that feeds those decisions now arrives tidier and sooner.",
        new_tasks=["Agree, once, what each AI-drafted email must say and who checks it before it goes out", "Look over the daily summary form each evening instead of reading long texts", "Sit in on the first workshop so the team sees the owner backs the change"],
        skills_to_learn=["Writing a clear brief for a custom GPT", "Spotting when an AI answer is guessing", "Setting simple rules for what must be checked by a person"],
        training_plan=[
            TrainingWeek(week=1, focus="Brief an AI tool", activity="Write the instructions for the confirmation email GPT with Priya, using three real past orders with names removed.", outcome="A saved custom GPT the team agrees sounds like the bakery."),
            TrainingWeek(week=2, focus="Decide the checks", activity="List what a person must check on each AI draft (dates, allergies, amounts) and pin it by the till.", outcome="A one-page check list everyone uses."),
            TrainingWeek(week=3, focus="Read the numbers", activity="Use the daily summary form for a week and note anything missing.", outcome="A summary form that gives you what you need in under a minute."),
        ],
        what_changes_for_you="You still approve over-budget orders, decide on substitutions and book couriers. What changes is what reaches you: a red flag on the order sheet instead of a phone call to add things up, and a short daily summary instead of a long text. Your new job is setting the rules for what the team checks before anything AI drafted goes out. The time figures are estimates to check against a real month.",
    ),
    TOMASZ: RoleDraft(
        updated_title="Head baker and ordering lead",
        summary="You keep the kitchen, the count, the delivery check and every food safety call. The sums, the typing and the routine emails are drafted for you to check.",
        new_tasks=["Check the order quantities the par sheet works out before placing the order", "Review the invoice differences the matching tool flags, and only those", "Keep the pack sizes and price list in the par sheet up to date"],
        skills_to_learn=["Using a shared spreadsheet on the kitchen tablet", "Pasting a list into a custom GPT and checking what comes back", "Reading an AI comparison and deciding what to query"],
        training_plan=[
            TrainingWeek(week=1, focus="The par sheet", activity="Move one Monday's count into the shared par sheet alongside the paper one and compare the order quantities.", outcome="Trust that the sheet gives the same order as your own sums."),
            TrainingWeek(week=2, focus="Your first prompt", activity="With Priya, use the saved prompt to draft a credit request from last week's delivery note.", outcome="A credit request you would happily send, written in two minutes."),
            TrainingWeek(week=3, focus="Invoice matching", activity="Run one real invoice through the matching GPT and check every line by hand as well.", outcome="You know what it catches and what you still need to look at."),
            TrainingWeek(week=4, focus="Make it yours", activity="Change the prompts to use your own wording and save them on the kitchen tablet.", outcome="Tools you use without help."),
        ],
        what_changes_for_you="You keep counting stock, checking deliveries with the driver and every call about recipes and food safety. Instead of doing the order sums and typing product codes, you check what the par sheet and the order prompt produce. Invoice matching becomes reviewing a short list of differences. The hour or so a week this gives back, as an estimate, is time for the kitchen and for planning bakes with the owner.",
        task_notes=[TaskNote(step_id="match_invoice", note="If the tool flags nothing on a large invoice, spot-check three lines anyway.")],
    ),
    PRIYA: RoleDraft(
        updated_title="Front-of-house lead",
        summary="You keep every customer conversation, payment and safety check. Confirmations, reminders and the daily summary are drafted or sent for you.",
        new_tasks=["Check each AI-drafted confirmation against the order sheet before sending", "Look at the next day's scheduled reminders each morning", "Show the Saturday staff how to use the closing form"],
        skills_to_learn=["Building a custom GPT from the bakery's own emails", "Checking a draft for the details that matter (dates, allergies, amounts)", "Teaching a colleague a new tool"],
        training_plan=[
            TrainingWeek(week=1, focus="Confirmations", activity="Build the confirmation GPT with the owner and use it for every order this week, checking each one.", outcome="No more copying old emails."),
            TrainingWeek(week=2, focus="Reminders", activity="Set up scheduled reminders for the next fortnight's collections.", outcome="Every collection gets a reminder, even on busy days."),
            TrainingWeek(week=3, focus="Closing form", activity="Use the closing form instead of the long text for a week.", outcome="The owner gets the numbers, and you are not typing on the bus."),
        ],
        what_changes_for_you="You keep taking orders, asking about allergies, taking deposits and handing over cakes, and you still do the count, the cash-up and the temperatures at close. What changes is the writing: confirmations are drafted from the order for you to check, reminders go out on schedule, and the daily text becomes a short form. That gives back roughly five hours a week, as an estimate, for customers at the counter and for the cake orders that need real care. You also become the person who shows others how the new tools work.",
    ),
    ROSA: RoleDraft(
        updated_title="Bookkeeper (part time)",
        summary="You keep the payment run and the accounts. Typing up the wastage sheets becomes checking rows read from photos.",
        new_tasks=["Check the wastage rows the tool marks unclear against the photo", "Review invoice capture results when the head baker attaches a PDF"],
        skills_to_learn=["Checking AI-read rows against a source", "Setting up invoice capture rules in the accounting software"],
        training_plan=[
            TrainingWeek(week=1, focus="Wastage from photos", activity="Read one week of wastage sheets from photos and compare with your usual typing.", outcome="Confidence the rows are right, and a list of what it misreads."),
            TrainingWeek(week=2, focus="Invoice capture", activity="Turn on invoice capture for the main supplier and check the first four bills.", outcome="Captured bills you only need to glance at."),
        ],
        what_changes_for_you="You still do the Friday payment run, the monthly accounts and the VAT. The Monday typing of wastage sheets becomes checking rows that were read from photos, which is the main time saving, about forty minutes a week as an estimate. That time goes back into the accounts, where your judgement matters most.",
    ),
}
roles = []
for p in people:
    inputs = build_role_inputs(p["id"], Profile.model_validate(p["profile"]), pairs)
    roles.append(assemble_role(inputs, drafts[p["id"]], generated_by="sample").model_dump(mode="json"))

# -- workshop kit for the cake orders workflow ---------------------------------------

kit_draft = WorkshopKitDraft(
    title="Faster, safer cake order emails",
    audience="Front of house, the owner, and anyone who covers the counter",
    objectives=[
        "Draft a cake order confirmation with a custom GPT from a real order sheet",
        "Check a draft for the details that matter: date, flavour, allergies and amounts",
        "Set up a reminder that sends two days before collection",
    ],
    agenda=[
        AgendaItem(minutes=10, title="What stays human", activity="Walk through the cake order workflow on the adoption map. Agree that allergy questions, payments and the handover stay with a person."),
        AgendaItem(minutes=15, title="Brief the GPT", activity="Build the confirmation GPT together from three past confirmations with customer details removed."),
        AgendaItem(minutes=40, title="Hands-on in pairs", activity="Each pair drafts confirmations for two real order sheets, then swaps and checks each other's drafts against the sheets."),
        AgendaItem(minutes=15, title="Reminders", activity="Set up scheduled reminders for next week's collections."),
        AgendaItem(minutes=10, title="Pick one thing", activity="Everyone names one order email they will draft this way before next week, and what they will check."),
    ],
    exercise=HandsOnExercise(
        title="Draft and check a cake order confirmation",
        scenario="A customer has ordered a 10 inch chocolate birthday cake with a sugar unicorn for Saturday collection at 11am. They have paid the deposit and mentioned a guest with a nut allergy, which the head baker has replied to.",
        materials=["Two filled-in kitchen order sheets with customer names and numbers covered", "The bakery's last three confirmation emails, with customer details removed", "A laptop or tablet signed in to ChatGPT"],
        steps=[
            "Open the confirmation GPT and paste in the order sheet details.",
            "Read the draft against the order sheet line by line.",
            "Fix anything wrong in the prompt, not just in the draft, and run it again.",
            "Swap with your partner and check their draft using the check list.",
            "Note one thing the GPT got wrong and how you caught it.",
        ],
        prompt_to_try="You write order confirmations for a small bakery in a friendly, plain style. Using only the details below, write a confirmation email with: the collection date and time, what was ordered, the full price, the deposit paid and the balance due, and what we said about allergies. If a detail is missing, write [check] instead of guessing.\n\nOrder details:\n(paste the order sheet here)",
        what_good_looks_like=[
            "Every detail matches the order sheet, with nothing added",
            "The allergy wording matches what the head baker agreed, word for word",
            "Missing details show [check] rather than a guess",
        ],
        safety_checks=[
            "Never paste card details or the customer's phone number into the tool",
            "Check the date, flavour, allergies and amounts before sending",
            "Allergy promises only ever come from the head baker",
        ],
    ),
    take_home=[
        "Draft every confirmation with the GPT and check it against the sheet",
        "Look at tomorrow's reminders each morning",
        "Bring one draft the GPT got wrong to next month's session",
    ],
)
kit = assemble_kit(workflow_b, kit_draft, pick_focus_steps(workflow_b), 90, generated_by="sample")

# -- write --------------------------------------------------------------------------

def dump(name, payload):
    (OUT / name).write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


dump("workflows.json", [
    {
        "id": str(w.id),
        "status": "approved",
        "graph": w.model_dump(mode="json"),
        "sources": srcs,
    }
    for w, srcs in [
        (workflow_a, [{"label": WALK, "modality": "text", "excerpt": "Right, so this is how I do the weekly supplier order at the bakery..."}]),
        (workflow_b, [
            {"label": L_WALK, "modality": "text", "excerpt": CAKE_WALKTHROUGH[:160] + "..."},
            {"label": L_MAIL, "modality": "email", "excerpt": "Birthday cake for Saturday 14th, with a nut allergy question"},
            {"label": L_SHEET, "modality": "image", "excerpt": "Carbon copy kitchen order form with an allergies asked box"},
        ]),
        (workflow_c, [
            {"label": C_PHOTO, "modality": "image", "excerpt": "Laminated eight-point closing list by the till"},
            {"label": C_MEMO, "modality": "voice", "excerpt": CLOSE_VOICE_MEMO[:160] + "..."},
            {"label": C_SHEET, "modality": "spreadsheet", "excerpt": "Week 44 wastage log: item, left at close, binned, food bank"},
        ]),
    ]
])
dump("people.json", people)
dump("roles.json", roles)
dump("workshop_kits.json", [kit.model_dump(mode="json")])
print("wrote", [p.name for p in OUT.iterdir()])
