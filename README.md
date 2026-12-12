<div dir="rtl">

# جیرینگ · Jiring

**دنگ و دفتر دوستانه.** هزینه‌ها، تسویه‌ی حساب و سفرها (هر وقت از سال)، همه در یک «حلقه» از آدم‌ها.
ساخته‌شده برای ایران: ورود با پیامک، نمایش تومان، تاریخ شمسی، راست‌به‌چپ، درگاه زرین‌پال.

</div>

Shared expenses, settle-up and trip planning inside one **Circle** of people.
Built for Iran: phone-OTP login, Toman/Rial display, Jalali dates, full RTL, Zarinpal + Kavenegar adapters.

**Stack:** Django 5 · DRF · Celery · Redis · PostgreSQL · Next.js 15 (App Router) · TypeScript strict · TanStack Query · Tailwind 4 · Playwright

## Demo in two minutes
```bash
cp .env.example .env
make demo            # docker compose + seeded data, demo OTP code 123456
```
Open http://localhost:3000 and log in with any of these (code `123456`):

| Phone | Role | What to try |
|---|---|---|
| `09120000001` | owner | everything: roles, invites, trips, budget |
| `09120000002` | admin | void others' expenses, invite |
| `09120000003` | member | add expenses, edit trip plan |
| `09120000004` | viewer | read-only: no add buttons anywhere |

Without Docker: `make demo-local` (needs Redis on :6379, the backend venv and `npm ci`). The fixed OTP is a demo/e2e switch; `prod` settings **refuse to boot** if it is set.

## What is in it
| Area | Highlights |
|---|---|
| **Ledger** | Append-only expenses (edit = void + replace), multi-payer, 5 split strategies (equal · shares · percent · exact · itemized receipt with proportional tax/tip), min-cash-flow settlement, balances *derived* on read, streamed CSV export |
| **Safar (trips)** | Trip planner for **any time of year** (Nowruz is an optional quick-pick: holiday windows 1–4, 10–13, 1–13 Farvardin), Jalali date picker, day-by-day itinerary with map links, packing lists seeded per trip type, group polls, bookings whose cost becomes a **tagged ledger expense** so the trip budget reads real spending (with who-paid-what per member), edit/delete for trips, items and bookings, Nowruz-holiday badges per day, poll delete, **calendar export (.ics, RFC 5545 escaping + octet folding)**, clickable notifications |
| **Ashpazi (cooking)** | Recipes costed at **today's prices**: append-only price history (trend vs last month), cheapest-first list with a per-person budget filter, servings stepper that rescales quantities and cost, a 7-day meal plan, a **pantry** ("tap what you have" → what you can cook now, what is missing 1–2 items and its price today, soonest-to-expire ingredients first; personal + circle-shared views, quantities matter), an aggregated shopping list that only contains what the circle does not already have, and "bought" books it as **one shared ledger expense** (unique key = no double purchase). Prices arrive through a pluggable feed (`ASHPAZI_PRICE_FEED`, Celery refresh every 6 h); the demo catalogue is **illustrative, not market data** |
| **RBAC** | owner · admin · member · viewer from one permission table (`circles/permissions.py`); services ask “may X?”, never “is owner?”; matrix + last-owner protection tested; UI hides what the server would refuse |
| **Auth / JWT** | OTP login, 15-min access + rotating refresh with **blacklist-after-rotation** (replay of a stolen token fails), server-side logout, per-IP OTP throttle on top of per-phone limits, separate `JWT_SIGNING_KEY`, tokens only in httpOnly cookies behind a same-origin BFF |
| **Scale** | Keyset pagination via row-value seek, revision-keyed read cache, streaming export, index-backed filters; 200k-expense benchmark on Postgres 16 in [docs/scalability.md](docs/scalability.md) |
| **Money** | `Money` value object, integer Rials only, largest-remainder `allocate` proven by property tests |
| **Reliability** | `Idempotency-Key` on writes, transactional outbox (at-least-once, `skip_locked` relay), DB constraints as the arbiter of races |
| **Payments** | `PaymentGateway` protocol, Zarinpal + fake adapters, server-side verify, replay-safe callbacks |
| **Frontend** | Typed client generated from OpenAPI, live split preview, Persian digits everywhere (input normalised both ways), RTL-first with logical properties, motion (morphing buttons, spring sheets) |

## Quality gates (CI)
`ruff` · `mypy --strict` · `import-linter` (architecture) · migrations-in-sync · `pytest` on **SQLite and Postgres** · OpenAPI-in-sync with the TS client · `tsc` · `vitest` · `next build` · **Playwright e2e** (mobile + desktop, seeded stack, RTL/overflow/Latin-digit guards, role checks). Tagging `vX.Y.Z` builds and pushes both Docker images to GHCR (`release.yml`).

```bash
make check           # everything except e2e
make e2e             # boots the seeded stack and runs Playwright
make bench           # 200k-expense benchmark (DATABASE_URL → Postgres)
```

## Architecture
Modular monolith with an enforced dependency graph ([ADR 0001](docs/adr/0001-architecture.md)):

```
payments | notifications | safar   ← react to events / compose lower layers
        ledger                     ← expenses, splits, settlement, read cache
        circles                    ← circles, members, roles, invites
        accounts                   ← phone-OTP login, JWT, SMS adapters
        core                       ← Money, events/outbox, idempotency, pagination, error envelope
```
`import-linter` fails CI if a lower layer imports a higher one, or if an app's `api → services → selectors → models` layering is broken. Notifications learn about Safar only through event-type strings on the outbox, never imports.

## Honest limits
- Zarinpal, Kavenegar and Docker Compose/GHCR release were written against their documentation/mocks and are **not exercised against live services** here.
- Benchmarks are single-node, untuned Postgres; see [docs/scalability.md](docs/scalability.md) for what was and was not done (no partitioning, no incremental balance table).
- Map links use OpenStreetMap; Neshan/Balad deep links are a drop-in later.

## Roadmap
1. ✅ Core, accounts, circles, ledger, notifications, payments, web app, RBAC, JWT hardening, scale work, Safar, Ashpazi, demo + e2e
2. ✅ Ashpazi (cooking by today's prices)
3. Emrooz (Tehran today)
4. PWA offline queue, push notifications

## Screens
| Expenses | Roles | Trip plan | Booking → ledger |
|---|---|---|---|
| ![](docs/demo/02-expenses.png) | ![](docs/demo/04-roles.png) | ![](docs/demo/07-trip-plan.png) | ![](docs/demo/11-share-to-ledger.png) |

Full tour: [docs/demo/tour.webm](docs/demo/tour.webm) (recorded by Playwright against the seeded stack).
