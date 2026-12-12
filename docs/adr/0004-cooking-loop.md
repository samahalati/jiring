# ADR 0004: Closing the cooking loop (bought → pantry → cooked)

**Status:** accepted

## Context
Ashpazi could say what you can cook and book the groceries, but the pantry never changed afterwards:
after "bought" the same items were still "missing", and after cooking nothing was used up.

## Decision
- **Cooked is a fact, not a plan.** `mark_cooked` runs in one transaction: it locks the meal-plan row
  (`select_for_update`), refuses a second call with `409 already_cooked`, then takes each recipe line
  (scaled to the planned servings) from the circle's shared pantry rows plus the cook's own, soonest
  expiry first, never from other people's private rows and never from expired stock. Rows that reach zero
  are deleted (`qty > 0` is a DB check). A short pantry does not block cooking; the shortfall is returned
  so the UI can say "not in the pantry: ...".
- **Re-planning the same meal keeps it cooked**, so the one-tap dinner cannot trigger a second deduction;
  a different recipe or headcount is a new meal and resets it.
- **Bought goes into the buyer's pantry** (shared by default, added to what they already hold; an
  existing private row keeps its flag). Within the same transaction as the ledger expense.
- **The purchase snapshots its lines.** Once stocked, the live list would be empty ("nothing to buy") and
  the card would vanish; the `Purchase.lines` snapshot keeps it showing what was bought. A repeat "bought"
  is answered with `already_bought` before any list is computed.

## Consequences
- Pantry quantities are now authoritative, so mistakes are visible and editable like any pantry row.
- No un-cook: deleting the plan entry does not give the ingredients back (edit the pantry instead).
- Pack rounding is not modelled: the pantry gets the quantity needed, not the whole pack bought.
