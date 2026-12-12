# جیرینگ · Jiring

Shared money, trips, cooking and the city, all inside one **Circle** of people. Built for Iran: phone-OTP login,
Toman/Rial display, Jalali dates, RTL, Zarinpal and Kavenegar adapters.

**Stack:** Django 5 · DRF · Celery · Redis · PostgreSQL · (Next.js + TypeScript frontend, next)

## Run
```bash
cp .env.example .env && make up      # API on :8000, docs on /api/docs/
make check                           # ruff, mypy --strict, import-linter, pytest
```

## Architecture
Modular monolith with an enforced dependency graph. See [ADR 0001](docs/adr/0001-architecture.md).

```
backend/apps/
  core/      Money, phone normalisation, domain events + outbox, error envelope   (depends on nothing)
  accounts/  phone-OTP login, JWT, SMS gateway adapters
  circles/   circles, members (incl. guests), invite links
  ledger/    expenses, split strategies, settlement   <- next
```

## Roadmap
1. ✅ Core, accounts (OTP), circles
2. Ledger: split strategies, min-cash-flow settlement, Zarinpal
3. Next.js RTL PWA, generated TS client
4. Safar, Ashpazi, Emrooz modules
