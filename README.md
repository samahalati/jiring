<div dir="rtl">

# جیرینگ · Jiring

**دنگ و دفتر دوستانه.** هزینه‌ها، تسویه‌ی حساب و (به‌زودی) سفر و آشپزی، همه در یک «حلقه» از آدم‌ها.
ساخته‌شده برای ایران: ورود با پیامک، نمایش تومان، تاریخ شمسی، راست‌به‌چپ، درگاه زرین‌پال.

</div>

Shared expenses, settle-up and (soon) trips, cooking and the city, all inside one **Circle** of people.
Built for Iran: phone-OTP login, Toman/Rial display, Jalali dates, full RTL, Zarinpal + Kavenegar adapters.

**Stack:** Django 5 · DRF · Celery · Redis · PostgreSQL · Next.js 15 (App Router) · TypeScript strict · TanStack Query · Tailwind 4

## Run
```bash
cp .env.example .env && make up        # web :3000 · api :8000 (docs at /api/docs/)
make check                             # ruff, mypy --strict, import-linter, pytest, tsc, vitest, next build
```
Dev login: the OTP is printed in the `api` container log (`SMS_BACKEND=console`).

## What is in it
| Area | Highlights |
|---|---|
| **Ledger** | Append-only expenses (edit = void + replace), multi-payer, 5 split strategies (equal · shares · percent · exact · itemized receipt with proportional tax/tip), min-cash-flow settlement, balances *derived* on read, CSV export |
| **Money** | `Money` value object, integer Rials only, largest-remainder `allocate` proven by property tests |
| **Circles** | Guests by name, invite links, a guest can later *claim* their entry and keep history |
| **Payments** | `PaymentGateway` protocol, Zarinpal + fake adapters, server-side verify, replay-safe callbacks |
| **Notifications** | Consumers of the transactional outbox, idempotent by `event_id:user` |
| **Reliability** | `Idempotency-Key` on writes (retry-safe on flaky networks), DB constraints as the arbiter of races |
| **Frontend** | httpOnly-cookie session via a same-origin proxy, typed client generated from OpenAPI, live split preview, Persian digits, motion (morphing buttons, bouncing-dot loaders, spring sheets), blurred wallpaper |

## Architecture
Modular monolith with an enforced dependency graph ([ADR 0001](docs/adr/0001-architecture.md)):

```
payments | notifications        ← react to events, call ledger services
        ledger                  ← expenses, splits, settlement
        circles                 ← circles, members, invites
        accounts                ← phone-OTP login, JWT, SMS adapters
        core                    ← Money, events/outbox, idempotency, error envelope
```
`import-linter` fails CI if a lower layer imports a higher one, or if an app's `api → services → selectors → models` layering is broken.

## Roadmap
1. ✅ Core, accounts, circles, ledger, notifications, payments, web app
2. Safar (Nowruz trip planner) · Ashpazi (cooking by today's prices) · Emrooz (Tehran today)
3. PWA offline queue, Playwright e2e, Jalali date picker
