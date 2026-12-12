# Jiring (جیرینگ) — product plan

> Status: **draft for your review.** Ashpazi's pantry section reflects your answers. For Dongi, Safar and
> Emrooz the scenarios below are *my proposal*; every item marked **❓** is a decision I need from you
> before building more.

## The one-line story

**Jiring is the app a group of friends/family keeps open together: who owes whom, where we're going,
what we're cooking — one "circle", one shared wallet.** Every module reads and writes the same
circle ledger, so money never has to be re-entered.

## Who it's for

| Segment | Situation | Why existing tools fail |
|---|---|---|
| Housemates / roommates (تهران، دانشجویی) | Rent, bills, groceries every week | Splitwise-style apps are Latin-first, no Toman/Jalali, no Iranian payment |
| Friends planning a trip (any season; Nowruz is just the busiest) | 4–8 people, villa + car + food, who paid what | Spreadsheets + Telegram polls; no budget linked to real spending |
| Families who cook at home | "What do we have? what's cheap today?" | Recipe sites ignore your fridge and today's prices |

## Modules

### 1. Dongi (دنگی) — split bills ✅ built
- **Core scenario:** "I paid the villa; split it between 4 people, then tell us who pays whom."
- **Must-have (done):** equal/shares/exact/percent splits, append-only expenses (edit = void + replace),
  minimal-transfer settlement plan, Zarinpal payment, roles (owner/admin/member/viewer), CSV export.
- **Recurring expenses ✅ (your answer: the user chooses the recurrence):** every N days / weeks / months, Jalali or Gregorian day-of-month, pause/resume, auto-booked once per due date.
- **Monthly category budgets ✅:** admins set a limit per category; the Summary tab shows this *Jalali* month's progress, Today warns from 80 %, and everyone is notified once at 80 % and once at 100 % (`docs/adr/0005-category-budgets.md`).
- **Later:** receipt photo attachment.

### 2. Safar (سفر) — group trip planner, any time of year ✅ built
- **Core scenario:** "Plan a trip with 4 friends (north in summer, desert in winter, Nowruz week…): dates, day-by-day plan, what to pack,
  vote on the day, book the villa, split it — and see if we're over budget."
- **Must-have (done):** Jalali dates, optional Nowruz quick-pick windows, itinerary, packing list, polls, bookings → ledger,
  budget vs actual, who paid what, calendar (.ics) export, edit/delete, notifications.
- **Maps ✅ (your answer: Neshan):** optional Neshan place search pins an item to coordinates; navigation opens the phone's default maps app. Needs `NESHAN_API_KEY`.
- **Later:** shared photo album, "leave at" reminders.

### 3. Ashpazi (آشپزی) — cook with what you have, by today's prices ✅ built, pantry in progress
- **Core scenario (your words):** *"I share my ingredients and the app says what I can make."*
  1. Tap the ingredients you have at home (search the catalogue, set amount, optional expiry).
  2. See **what you can cook right now**, and what is **missing 1–2 items** with the exact missing
     amount and its price today.
  3. Recipes that **use what expires soon** rank first.
  4. One tap puts the recipe in the week plan; the **shopping list only contains what's missing** (it
     subtracts what the circle already has), and "bought" books one shared expense.
- **Pantry ownership (your answer: both):** every member has a personal pantry; items can be shared
  with the circle. "My kitchen" = my items. "Everyone" = all *shared* items combined. Private items
  never leave the owner's own matches.
- **Quantities matter:** 200 g rice does not satisfy a 400 g line; servings rescale quantities.
- **Must-have (done):** price history & trend, cheapest-first recipes, per-person budget filter, meal plan,
  shopping list → ledger, pantry + matching + expiry ranking, personal/shared views.
- **Cooking loop ✅:** "پختیم" on a planned meal deducts the (servings-scaled) quantities from the pantry, soonest-to-expire first, from the circle's shared items plus the cook's own; a pantry that falls short does not block it (the gap is reported). "Bought" adds the list to the buyer's pantry and snapshots the list on the purchase, so it keeps showing what was bought. Both are transactional and double-tap safe (see `docs/adr/0004-cooking-loop.md`).
- **Later:**
  - Real price feed (operator-provided JSON; no official price API exists in Iran).
  - Dietary filters (vegetarian, no-gluten), recipe photos.
- **Not planned:** photo-of-fridge recognition (needs a paid vision service; privacy/cost trade-off).

### 4. Emrooz (امروز) — the circle's "today" ✅ built
- **Core scenario:** "Open the app in the morning: what's the date, do I owe anyone, what's for dinner, anything expiring, is a trip coming?"
- **Your answer was "I don't know", so I decided:** only data the app already owns (money, meals, pantry,
  trips, recurring bills) plus the Jalali date and **fixed solar** occasions, all computed offline; weather +
  air quality from Open-Meteo as an optional, cached, failure-tolerant extra.
- **Not built, on purpose:** odd-even traffic zones and live traffic (no reliable public source),
  lunar holidays (need an official table), gold/currency rates (no trustworthy free feed).
- **Later:** prayer times, odd-even status if a source appears, a one-tap "plan tonight's dinner".

### 5. Hamrah (همراه) — installable, works offline, nudges you ✅ built
- **Who:** the same people on the road and in the metro, where the signal drops exactly when the bill arrives.
- **Core scenario:** *"We're at a villa in the north with no signal. I add the dinner. It says
  'waiting to sync'. An hour later, on the road, it syncs by itself: once, not twice. And when Sara
  records a payment to me, my phone buzzes."*
- **Must-have (v1):**
  1. **Installable** PWA: valid manifest with 192/512 + maskable icons, service worker, offline page.
  2. **Offline reads:** pages and data you already opened (query cache persisted per device, 7 days, wiped on logout) open offline under a banner that says you are seeing the last saved version.
  3. **Offline add-expense queue:** each queued expense gets its `Idempotency-Key` *when it is created*, is shown in
     the list as "waiting to sync", syncs when the connection returns, and never duplicates. A 4xx on sync
     (e.g. you were removed from the circle) keeps the item visible with the reason and a discard button.
  4. **Web Push (opt-in per device)** mirroring the in-app notifications that already exist
     (expense added, settlement waiting/confirmed, recurring bill paused); tapping opens the right screen.
  5. **Logout wipes** the offline cache and the queue (shared phones).
- **Why only expense add/edit/delete are queued:** they are append-only (edit = void + replace), so staleness is
  detectable exactly. Settlements and payments move money and need the server.
- **Offline edit / delete (built):** same queue, same idempotency; an expense's id is its version (append-only), so a stale edit/delete returns `409 expense_stale` + what it became, and the item waits as a conflict (apply on the new version / drop). Also fixed: two concurrent edits could both replace the same expense.
- **Later:** Background Sync API (not on iOS), field-level merge, per-circle mute, quiet hours.
- **Not planned:** offline settle-up/payments (money movement needs the server).
- **Verified vs not:** queue/sync/reload/logout are exercised in a real browser (Playwright `setOffline`). A real push subscription needs FCM/Mozilla/Apple, which headless CI cannot reach: the backend relay is tested with a fake sender and the browser side only for its UI contract, so **real device delivery has never been observed**.
- **Known risk (honest):** Chrome on Android delivers Web Push through Google's FCM, which is unreliable from
  inside Iran; the in-app bell stays the source of truth and push is best-effort.

**Success metrics (each is asserted by a test, not claimed):**
| Metric | Target | How it is checked |
|---|---|---|
| Duplicate expenses after offline→online | **0** in 3 queued items + a retried sync | Playwright: `setOffline`, add ×3, reconnect, count rows; backend: same key twice |
| Cold open while offline | app shell + last data render, no blank screen | Playwright: load online, go offline, reload |
| Installable | manifest + every icon served, maskable icon present, SW controls the page, `sw.js` is `no-cache` | Playwright |
| Push fan-out | event → one push per device, relay claims each notification once, dead endpoints (404/410) pruned, non-push-service endpoints refused (SSRF) | pytest (31 tests) with a fake sender |
| Logout hygiene | no cached data / queue after logout | Playwright |

**3-minute demo script:** (1) install to home screen, open the Today tab (20 s) → (2) airplane mode, add
"شام" 250٬۰۰۰ and "بنزین": both show *waiting to sync*, the balance is untouched (40 s) → (3) reload offline:
still opens under the offline banner (20 s) → (4) airplane mode off: badges clear by themselves, each
expense appears exactly once, the other phone's bell and push light up (40 s) → (5) log out: cache is gone (15 s).

## Landing & onboarding ✅ built (one promise not kept: sample data)
You were right that the app so far was screens, not a product. What shipped:

1. **Landing page** (public, `/welcome`): headline "یه حلقه، یه کیف پول مشترک", 3 scenario cards
   (split a bill · plan a trip · cook with what you have), how-it-started steps,
   Persian-first, RTL, one CTA "با شماره‌ی موبایل شروع کن".
2. **Onboarding** (first login, 3 steps, skippable): name → create/join a circle (invite link) →
   "what do you want to do first?" picks a module and lands on its **designed empty state**.
3. **Empty states with a hint** on every list (no blank screens).

## What to show an employer in 3 minutes (demo script)
1. Log in with the demo phone → circle with 4 roles (RBAC): viewer sees no add buttons (10 s).
2. Add an expense split 3 ways; balances and "who pays whom" update instantly (30 s).
3. Safar: Nowruz trip → book the villa → "split" → budget bar and who-paid update (45 s).
4. Ashpazi: tick pantry items → "ready to cook / missing 1 item (cost today)" → plan → shopping list
   → "bought" → one ledger expense (60 s).
5. Show the engineering: `make check` (ruff, mypy strict, import-linter layers, pytest on SQLite +
   Postgres), 26+ Playwright e2e (RTL, digit and role guards), benchmark table (11 ms page at 200 k rows).

## Numbers that back the story (all reproducible; see `docs/scalability.md`)
- First page of expenses with 200 k rows: **11 ms** (keyset pagination); deep page 11 ms vs OFFSET 57 ms.
- Balances: 164 ms cold, **0.3 ms** cached (revision-keyed cache).
- CSV export of 200 k rows streams in ~10 s with ~18 MB extra memory.
- Hostile-input and security-review regressions are tests (`test_hostile_input.py`, `test_security_fixes.py`).

## Decisions I need from you (❓ summary)
1. Recurring expenses (rent) next, or straight to Emrooz?
2. Neshan/Balad maps, or keep OpenStreetMap links?
3. Emrooz data sources: which, and public APIs OK?
4. Landing + onboarding next (recommended: yes, before Emrooz)?

> Not built: one-tap *sample data* in onboarding. Sample expenses would pollute a real ledger; the
> designed empty states (and the demo seed) cover the first-run need instead.
