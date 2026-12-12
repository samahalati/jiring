# ADR 0005: Monthly category budgets and once-only alerts

**Status:** accepted

## Context
People think about money per month and per kind of spending ("food is 8 M this month"), and in Iran
the month is the Jalali one. The ledger is append-only and balances are derived, so a budget must
not become a second source of truth: it has to be a *view* over expenses plus a limit.

## Decision
- **A budget is just `(circle, category, limit)`**; the spent amount is always computed from live
  (non-voided) expenses of the current Jalali month (`jalali_month` in `ledger/budgets.py`, pure and
  tested around Esfand of a leap year). Voiding or editing an expense therefore corrects the
  progress bar automatically.
- **Alerts fire once per `(budget, month, level)`**, levels 80 % and 100 %. The unique key on
  `BudgetAlert` is the arbiter, so any number of later expenses stay silent and re-delivered events
  are harmless. A single expense that jumps past both levels records both but sends one event, for
  the highest level.
- **Checked in the same transaction as the expense**, with the budget row locked
  (`select_for_update`): concurrent expenses are evaluated one after another, so a threshold that
  only their *sum* crosses is not missed (under READ COMMITTED each would otherwise miss it).
- **The event goes through the existing outbox** (`BudgetThresholdReached`); the notifications app
  turns it into an in-app notification for every member. The ledger does not know who listens.
- **Permission:** any member reads, only owner and admins set or remove limits (`MANAGE_BUDGETS`).
- Today shows only the budgets at 80 % or more, so the home screen stays about what needs attention.

## Consequences
- Alerts are not retracted when spending later drops below a threshold (voided expense): "it
  happened this month" stays true, and a retraction would just be noise.
- Creating a budget in a month that is already over the limit alerts on the *next* expense in that
  category, not immediately.
- One budget per category; no rollover, no per-member budgets (not needed yet).
