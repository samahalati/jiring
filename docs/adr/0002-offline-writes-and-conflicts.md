# ADR 0002: Offline writes without a sync engine

**Status:** accepted

## Context
People add the dinner bill where there is no signal (a villa in the north, the metro). The app must let
them, show honestly that it has not synced, and never produce duplicate or silently overwritten money.
A CRDT / sync engine would be a second source of truth for a ledger whose whole point is that the server
is the single arbiter.

## Decision
A small **outbox on the device** (`frontend/src/lib/outbox.ts`, pure logic over an injected storage + sender,
unit-tested without a browser) for exactly three writes: add, edit and delete of an expense.

1. **Idempotency-Key fixed at creation.** A request that reached the server but whose reply was lost is
   replayed from the server's idempotency record (add *and* edit), not repeated.
2. **The append-only ledger gives free optimistic concurrency.** Edit = void + replace, so an expense's id is
   its version. An edit or delete based on a version that is no longer current returns
   `409 expense_stale` with `details.replaced_by` (what it became; `null` = deleted). No version column, no
   `If-Match`, no clock.
3. **A conflict is data, not an error toast.** The queued item stays visible with the reason and two choices:
   apply my change on the new version (re-queued with a new key and target) or drop it. Nothing is
   overwritten silently, and a delete never removes somebody else's newer edit.
4. **A newer change to the same expense replaces a still-waiting older one** (edit-then-delete must not
   conflict with itself).
5. **Per-user gating.** Items carry the user id; only that account flushes them; logout wipes the queue, the
   persisted query cache and the service worker's page cache. Logout with unsynced items asks first.
6. The service worker **never caches `/api`**; offline reads come from the per-user, logout-wiped query cache.

## Why not more
- *Settlements and payments are not queued*: they move money and need the server's answer.
- *No field-level merge*: two people editing different fields of one expense is a conflict the user resolves,
  which is rare and honest. A merge would have to define "same intent", and for money that is a product
  decision, not a library default.
- *No Background Sync API*: not available on iOS; the app flushes on `online`, visibility, a 30 s heartbeat and
  whenever the queue changes.

## Bug found by designing this
Two concurrent edits of one expense could each create a replacement (the second `void` was an idempotent
no-op, then a second `add` ran). `edit_expense` now locks the row and refuses to edit a non-current expense.

## Verified by
`tests/test_ledger.py` (stale edit/delete, replay by key, envelope details), `outbox.test.ts` (conflict
marking, supersede, legacy items), Playwright `offline*.spec.ts` with a real browser going offline, a second
device editing the same expense, and both conflict choices.
