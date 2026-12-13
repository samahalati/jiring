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
| **Ledger** | Append-only expenses (edit = void + replace), multi-payer, 5 split strategies (equal · shares · percent · exact · itemized receipt with proportional tax/tip), min-cash-flow settlement, balances *derived* on read, streamed CSV export, **monthly category budgets** per *Jalali* month with once-only 80 % / 100 % alerts (unique key + row lock, so concurrent expenses never miss or double-fire) |
| **Safar (trips)** | Trip planner for **any time of year** (Nowruz is an optional quick-pick: holiday windows 1–4, 10–13, 1–13 Farvardin), Jalali date picker, day-by-day itinerary with map links, packing lists seeded per trip type, group polls, bookings whose cost becomes a **tagged ledger expense** so the trip budget reads real spending (with who-paid-what per member), edit/delete for trips, items and bookings, Nowruz-holiday badges per day, poll delete, **calendar export (.ics, RFC 5545 escaping + octet folding)**, clickable notifications |
| **Ashpazi (cooking)** | Recipes costed at **today's prices**: append-only price history (trend vs last month), cheapest-first list with a per-person budget filter, servings stepper that rescales quantities and cost, a 7-day meal plan, a **pantry** ("tap what you have" → what you can cook now, what is missing 1–2 items and its price today, soonest-to-expire ingredients first; personal + circle-shared views, quantities matter), an aggregated shopping list that only contains what the circle does not already have, and "bought" books it as **one shared ledger expense** (unique key = no double purchase) and stocks the buyer's pantry; "we cooked it" then deducts the meal's ingredients from the pantry, soonest-to-expire first, exactly once. Prices arrive through a pluggable feed (`ASHPAZI_PRICE_FEED`, Celery refresh every 6 h); the demo catalogue is **illustrative, not market data**. **Recipes from the web:** type a food name (finds links on the sites you list) or paste a link; a Celery job reads the page's schema.org `Recipe` data, converts lines like «۲ قاشق غذاخوری روغن» to catalogue quantities and hands back a **draft to review** (unclear lines are listed, never guessed). Off until `ASHPAZI_CRAWL_HOSTS` lists the https hosts it may read (+ `ASHPAZI_RECIPE_SEARCH_URL` with `{q}` for search by name); https only, listed hosts only, redirects re-checked, private addresses refused, size/time caps, `robots.txt` honoured, 20 requests per member per hour |
| **Recurring expenses** | Rent, internet, a weekly grocery run: define the bill once and **pick the rhythm yourself** (every N days / weeks / months; for months, whether day-of-month counts in the Jalali or the Gregorian calendar; the 31st / Esfand 30 clamp to the month's last day). An hourly Celery task books each due date as a normal expense **exactly once** (row lock + unique `(recurring, due_on)` key), caps catch-up after downtime, never back-fills after a pause, and auto-pauses + notifies the owner if a booking becomes impossible |
| **Emrooz (Today)** | The circle opens on **today**: Jalali date, fixed-solar occasions and *approximate* lunar ones (tabular hijri calendar, labelled as such, never setting the day-off flag), **prayer times** computed locally (University of Tehran method; a few minutes off an official table), a **one-tap "cook this tonight"** suggestion from the shared pantry, what you owe / are owed, settlements waiting for you, recurring bills due, tonight's planned dinner and soon-to-expire pantry items, today's itinerary or the next trip's countdown. Weather and air quality come from a provider behind a Strategy (Open-Meteo, cached, own endpoint, silently absent when off or down) |
| **Hamrah (PWA)** | Installable (manifest, maskable icons, service worker with a built-in offline page). Pages and data already seen open offline; **adding, editing or deleting an expense offline queues it** on the device with its `Idempotency-Key` fixed at creation, shows it as *waiting to sync*, and syncs by itself exactly once. Because expenses are append-only, an expense's id *is* its version: an edit or delete based on something that changed meanwhile comes back `409 expense_stale` (with what it became) and waits as a **conflict** for the user (apply my change on the new version / drop it), never overwriting silently; server-rejected items stay visible with the reason. Opt-in **Web Push** per device mirrors in-app notifications: the sender is a Strategy, endpoints are restricted to the browser push services (SSRF), a Celery relay claims each notification once and prunes dead subscriptions. Logout wipes cache + queue. The API is never cached by the worker |
| **Maps** | Itinerary places can be searched (Neshan Search API behind a Strategy, key via env, off by default) and pinned to coordinates; "navigate" uses an RFC 5870 `geo:` link so the phone's own default maps app (Neshan, Balad, Google...) opens |
| **Onboarding** | Public `/welcome` landing page; a brand-new user is walked through name → first circle → first module, landing on that module's designed empty state |
| **RBAC** | owner · admin · member · viewer from one permission table (`circles/permissions.py`); services ask “may X?”, never “is owner?”; matrix + last-owner protection tested; UI hides what the server would refuse |
| **Auth / JWT** | OTP login, 15-min access + rotating refresh with **blacklist-after-rotation** (replay of a stolen token fails), server-side logout, per-IP OTP throttle on top of per-phone limits, separate `JWT_SIGNING_KEY`, tokens only in httpOnly cookies behind a same-origin BFF |
| **Scale** | Keyset pagination via row-value seek, revision-keyed read cache, streaming export, index-backed filters; 200k-expense benchmark on Postgres 16 in [docs/scalability.md](docs/scalability.md) |
| **Money** | `Money` value object, integer Rials only, largest-remainder `allocate` proven by property tests |
| **Reliability** | `Idempotency-Key` on writes, transactional outbox (at-least-once, `skip_locked` relay), DB constraints as the arbiter of races |
| **Payments** | `PaymentGateway` protocol, Zarinpal + fake adapters, server-side verify, replay-safe callbacks |
| **Frontend** | Typed client generated from OpenAPI, live split preview, Persian digits everywhere (input normalised both ways), RTL-first with logical properties, one "ledger" design system (flat ruled surfaces, "Neon Coast" dusk palette of pink, sunset orange and night violet, Lalezar headlines over Vazirmatn text), a labelled bottom tab bar under the thumb, motion only in response to a tap |

## Quality gates (CI)
`ruff` · `mypy --strict` · `import-linter` (architecture) · migrations-in-sync · `pytest` on **SQLite and Postgres** · OpenAPI-in-sync with the TS client · `tsc` · `vitest` · `next build` · **Playwright e2e** (mobile + desktop, seeded stack, RTL/overflow/Latin-digit guards, role checks). Plus `pip-audit`, `npm audit`, `gitleaks`, **CodeQL**, weekly Dependabot, and a job that **builds both Docker images and boots them** (this is what catches a dependency missing from an image). Tagging `vX.Y.Z` builds and pushes both images to GHCR and cuts a GitHub Release (`release.yml`).

```bash
make check           # everything except e2e
make e2e             # boots the seeded stack and runs Playwright
make bench           # 200k-expense benchmark (DATABASE_URL → Postgres)
```

## Architecture
Modular monolith with an enforced dependency graph ([ADR 0001](docs/adr/0001-architecture.md)):

```
emrooz                             ← read-only "today" view over every module
payments | notifications | safar | ashpazi   ← react to events / compose lower layers
        ledger                     ← expenses, splits, settlement, read cache
        circles                    ← circles, members, roles, invites
        accounts                   ← phone-OTP login, JWT, SMS adapters
        core                       ← Money, events/outbox, idempotency, pagination, error envelope
```
`import-linter` fails CI if a lower layer imports a higher one, or if an app's `api → services → selectors → models` layering is broken. Notifications learn about Safar only through event-type strings on the outbox, never imports.

## Enabling Web Push (optional)
Push is off by default (`PUSH_BACKEND=none`); the in-app bell always works. To enable it, generate a VAPID key pair once and set the four variables from `.env.example` (`PUSH_BACKEND=webpush`):
```bash
cd backend && python - <<'PY'
import base64
from cryptography.hazmat.primitives import serialization as s
from py_vapid import Vapid
v = Vapid(); v.generate_keys()
b64 = lambda x: base64.urlsafe_b64encode(x).rstrip(b"=").decode()
print("VAPID_PUBLIC_KEY=" + b64(v.public_key.public_bytes(s.Encoding.X962, s.PublicFormat.UncompressedPoint)))
print("VAPID_PRIVATE_KEY=" + b64(v.private_key.private_numbers().private_value.to_bytes(32, "big")))
PY
```
Keep the private key secret; the public key is served to browsers by `GET /api/v1/notifications/push/config/`. Run Celery beat so the 30-second relay is scheduled.

## Honest limits
- Zarinpal, Kavenegar and Docker Compose/GHCR release were written against their documentation/mocks and are **not exercised against live services** here.
- Benchmarks are single-node, untuned Postgres; see [docs/scalability.md](docs/scalability.md) for what was and was not done (no partitioning, no incremental balance table).
- **Neshan place search** follows Neshan's public API as documented (`Api-Key` header, `items[].location{x,y}`) but was **never called against the live service** (host unreachable from the build sandbox); parsing is defensive and any failure degrades to plain text. Same for Open-Meteo weather/AQI. No vendor-private Neshan/Balad URL schemes are hard-coded.
- **Push** is tested end-to-end only against a fake sender; no real browser subscription or FCM delivery has been exercised (unreachable from the sandbox), and Chrome-on-Android push depends on Google's FCM, which is unreliable inside Iran, so the in-app bell remains the source of truth. Offline queueing covers add / edit / delete of expenses only; settlements and payments need a connection on purpose. Conflict detection relies on the append-only ledger (edit = void + replace): it fixes a latent double-replacement race, but there is no field-level merge.
- Emrooz's official day-off flag covers fixed **solar** holidays only. Lunar occasions (Ashura, Eids...) come from the tabular Islamic calendar, can be 1-2 days off the real announcement, and are shown as *approximate*; prayer times are astronomical estimates, not an official table.
- GitHub Actions workflows pass `actionlint` and every job's commands were replayed locally, but the workflows themselves have **not run on GitHub**; the Docker images were not built here (no daemon).
- `npm audit` reports a High in the PostCSS bundled with Next 15.5.x (build-time CSS stringify; no attacker-controlled CSS here; no 15.x fix exists), so CI gates on *critical*.

## Roadmap
1. ✅ Core, accounts, circles, ledger, notifications, payments, web app, RBAC, JWT hardening, scale work, Safar, Ashpazi, demo + e2e
2. ✅ Ashpazi (cooking by today's prices)
3. ✅ Recurring expenses, maps, landing + onboarding, Emrooz (today)
4. ✅ Hamrah: PWA offline queue + Web Push
5. ✅ Today: one-tap dinner, prayer times, approximate lunar occasions; offline edit/delete with conflict resolution
6. ✅ Cooking loop: bought → pantry, "we cooked it" → pantry deducted (ADR 0004)
7. ✅ Monthly category budgets (Jalali months), once-only 80 % / 100 % alerts (ADR 0005)
8. ✅ Month calendar on Today: the whole Jalali month, tap a day to see what is on it and add an expense, a note or a meal (ADR 0007)

## Screens
| Expenses | Roles | Trip plan | Booking → ledger |
|---|---|---|---|
| ![](docs/demo/02-expenses.png) | ![](docs/demo/04-roles.png) | ![](docs/demo/07-trip-plan.png) | ![](docs/demo/11-share-to-ledger.png) |

| Today | Recurring | Cook by prices | Offline queue | Sync conflict |
|---|---|---|---|---|
| ![](docs/demo/12-today.png) | ![](docs/demo/13-recurring.png) | ![](docs/demo/14-cook.png) | ![](docs/demo/15-offline-queue.png) | ![](docs/demo/16-conflict.png) |

| Month calendar | Tap a day | Add a note |
|---|---|---|
| ![](docs/demo/17-calendar.png) | ![](docs/demo/18-day-sheet.png) | ![](docs/demo/19-add-note.png) |

Core tour (expenses, roles, trips): [docs/demo/tour.webm](docs/demo/tour.webm), recorded by Playwright against the seeded stack (`frontend/scripts/record-tour.cjs`). The second row above was captured the same way and shows the newer Today, Ashpazi and offline flows.
