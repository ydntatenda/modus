# Weekly supplier reorder and invoice check

**Unit:** Kitchen and purchasing

## Overview

This procedure covers the bakery's weekly ingredient and packaging order, from the Monday stock count to the point where the supplier invoice is approved for payment. It keeps the shelves at par levels, holds spending to the weekly budget and makes sure the bakery only pays for what actually arrived, at the agreed price.

The head baker starts it every Monday after close. The order goes in by the Tuesday 10:00 cutoff, the delivery arrives on Wednesday morning and the invoice follows by email a day or two later.

## Roles

- **Approver(s):** Owner
- **Operator:** Head baker
- **Other parties:** Bookkeeper (Friday payment run), supplier accounts team (credits and price queries)

## Procedure

### Step 1: Count stock against the par sheet

Take the par sheet from the dry store after close on Monday. Count flour, butter, sugar, eggs, yeast and packaging, and write each count next to its line.

**Required inputs:**
- Par sheet

**Produces:**
- Stock count on the par sheet

**Tools:** Par sheet

### Step 2: Work out order quantities

For each line, subtract the count from the par level and round up to the supplier's pack size (flour in 16 kg sacks, butter in cases of 40). Write the order quantity in the last column.

**Required inputs:**
- Stock count on the par sheet
- Par levels
- Supplier pack sizes

**Produces:**
- Order quantities

### Step 3: Check the order total against the weekly budget

Add up the order and compare the total with the £600 weekly budget.

**Required inputs:**
- Order quantities

**Produces:**
- Order total

If the order total is over the £600 weekly budget, go to Step 4. If the order total is within the weekly budget, go to Step 5.

### Step 4: Get approval for an over-budget order

Message the owner with the order total and the reason it is over budget. Wait for a yes before placing anything.

**Required inputs:**
- Order total
- Reason for the overspend

**Produces:**
- Approval message

**Approver:** Owner

If the owner asks to remove items from the order, go to Step 2. Otherwise, continue.

### Step 5: Place the order on the supplier portal

Log in to the supplier portal, open quick order, enter the product codes and quantities from the par sheet and submit before the Tuesday 10:00 cutoff for Wednesday delivery. Print the order confirmation and clip it to the par sheet.

**Required inputs:**
- Order quantities
- Product codes

**Produces:**
- Order confirmation

**Tools:** Supplier portal

### Step 6: Check the delivery against the delivery note

Before the driver leaves on Wednesday, count every line, check use-by dates on butter and eggs and probe chilled items with the thermometer. Sign the delivery note and write any shortages or damage on it.

**Required inputs:**
- Delivery note
- Order confirmation

**Produces:**
- Signed delivery note

**Tools:** Probe thermometer

If items are short or damaged, go to Exception: Raise a credit request for short or damaged items. Otherwise, continue.

### Step 7: Match the invoice to the order and delivery note

When the invoice arrives by email, check its quantities against the signed delivery note and its prices against the agreed price list.

**Required inputs:**
- Supplier invoice
- Order confirmation
- Signed delivery note
- Agreed price list

If a price differs from the agreed price list, go to Exception: Query a price difference with the supplier. If quantities and prices all match, go to Step 8.

### Step 8: Enter the invoice and mark it approved for payment

Enter the invoice into the accounting software, attach the PDF and mark it as approved for payment. This ends the operator's part of the workflow.

**Required inputs:**
- Matched invoice

**Produces:**
- Invoice approved for payment

**Tools:** Accounting software

## Exceptions

### Raise a credit request for short or damaged items

When the delivery is short or anything arrives damaged, email the supplier's accounts team with the delivery note number, what was missing or broken and a photo of any damage, and ask for a credit note. File a copy of the email so whoever matches the invoice knows a credit is due.

**Required inputs:**
- Signed delivery note
- Photos of damage

**Produces:**
- Credit request email

**Tools:** Email

### Check substituted products before accepting them

When the supplier sends a substitute, such as another brand of flour, check with the owner before accepting it. If the owner declines, send it back.

**Approver:** Owner

### Query a price difference with the supplier

When a price on the invoice differs from the price list, email the supplier's accounts team about it and put the invoice on hold until it is resolved.

**Required inputs:**
- Supplier invoice
- Agreed price list

**Produces:**
- Invoice on hold
- Price query email

**Tools:** Email, Accounting software

## Policies

- **Refuse chilled goods above 5°C.** Chilled goods that probe above five degrees are refused at delivery and go back on the van, as a food safety rule.
- **Pay only from a matched invoice.** Never pay a supplier from a statement.

## Handoffs

- **Bookkeeper pays approved invoices.** The bookkeeper pays invoices marked approved in the Friday payment run. Kitchen staff do not make supplier payments.

## Path Summary

- Within budget, complete delivery, invoice matches: Step 1 -> Step 2 -> Step 3 -> Step 5 -> Step 6 -> Step 7 -> Step 8
- Over budget, approved as is: Step 1 -> Step 2 -> Step 3 -> Step 4 -> Step 5 -> Step 6 -> Step 7 -> Step 8
- Over budget, owner trims the order: Step 1 -> Step 2 -> Step 3 -> Step 4 -> Step 2 -> Step 3, then as above
- Short or damaged delivery: Step 1 -> ... -> Step 6 -> Exception: Raise a credit request, then Step 7 -> Step 8
- Price differs from the price list: Step 1 -> ... -> Step 7 -> Exception: Query a price difference (invoice on hold)
