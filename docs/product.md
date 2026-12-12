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
- **Later:** recurring expenses (rent), receipt photo attachment, per-category monthly budget alerts.
- **❓** Do you want recurring monthly expenses (rent) before the next module?

### 2. Safar (سفر) — group trip planner, any time of year ✅ built
- **Core scenario:** "Plan a trip with 4 friends (north in summer, desert in winter, Nowruz week…): dates, day-by-day plan, what to pack,
  vote on the day, book the villa, split it — and see if we're over budget."
- **Must-have (done):** Jalali dates, optional Nowruz quick-pick windows, itinerary, packing list, polls, bookings → ledger,
  budget vs actual, who paid what, calendar (.ics) export, edit/delete, notifications.
- **Later:** map pins via Neshan/Balad, shared photo album, "leave at" reminders.
- **❓** Is Neshan/Balad map integration important for you, or is the OpenStreetMap link enough?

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
- **Later:**
  - "I cooked it" — deduct the used amounts from the pantry.
  - Auto-add bought items to the pantry after "bought".
  - Real price feed (operator-provided JSON; no official price API exists in Iran).
  - Dietary filters (vegetarian, no-gluten), recipe photos.
- **Not planned:** photo-of-fridge recognition (needs a paid vision service; privacy/cost trade-off).

### 4. Emrooz (امروز) — "Tehran today" ⏳ not started
- **Proposal:** one screen with what matters *today* in the city: Jalali date + holiday/occasion, air
  quality (AQI), traffic/odd-even (طرح ترافیک) status, weather, and the circle's own items for today
  (meals planned, trip countdown, who owes whom).
- **Core scenario:** "Open the app in the morning: should I drive, what's for dinner, anything due?"
- **❓** Which data do you trust/want? (AQI, odd-even, weather, prayer times, gold/currency rate…) and
  are public sources acceptable, given sanctions/API-access limits?

## Landing & onboarding (to build — not done yet)
You were right that the app so far is screens, not a product. Proposed:

1. **Landing page** (public, `/welcome`): headline "یه حلقه، یه کیف پول مشترک", 3 scenario cards
   (split a bill · plan Nowruz · cook with what you have), live mini-demo with the seeded circle,
   Persian-first, RTL, one CTA "با شماره‌ی موبایل شروع کن".
2. **Onboarding** (first login, 3 steps, skippable): name → create/join a circle (invite link) →
   "what do you want to do first?" picks a module and lands on its **designed empty state**
   (with a one-tap sample: "add a sample trip", "tick 5 things you have at home").
3. **Empty states with a next action** everywhere (no blank lists).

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
