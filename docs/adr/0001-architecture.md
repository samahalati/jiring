# ADR 0001: Modular monolith with a shared kernel

**Status:** accepted

## Context
Jiring (جیرینگ) merges four products (bill splitting, trip planning, cooking, city feed) around one
concept, the *Circle*. They share identity, money and notifications, and one developer must be able to run the
whole thing. Microservices would add operational cost without a scaling need.

## Decision
One Django project, one app per bounded context under `apps/`, enforced by **import-linter** in CI:

| Rule | Why (SOLID) |
|---|---|
| `core` imports no feature app | Dependency inversion: the kernel never knows its users |
| `circles → accounts → core` only | Acyclic dependencies, so apps can be extracted later |
| `api → services → selectors → models` inside an app | Single responsibility per layer |

## Patterns in use
- **Service layer / selectors** (CQRS-lite): writes are atomic use-cases; reads are side-effect-free queries.
- **Strategy + Adapter**: `SmsSender` protocol with console, in-memory and Kavenegar implementations
  (open/closed: a new gateway is a new class, no edits elsewhere).
- **Value object**: `Money` is an immutable integer-Rial type; `allocate` is proven by property tests to never
  create or lose a Rial.
- **Transactional outbox**: events are written in the same transaction as the change, then relayed by a Celery
  beat task with `SELECT … FOR UPDATE SKIP LOCKED`. At-least-once delivery, so handlers are idempotent.
- **One error envelope**: services raise `DomainError`s, one exception handler maps them to HTTP.

## ACID decisions
- Every write use-case is `@transaction.atomic`.
- Invariants live in the database (unique and check constraints), not in `if exists()` pre-checks, so races
  resolve correctly: duplicate guests and double joins cannot slip through.
- Money is `int` Rials everywhere; there is no float and no rounding drift.

## Consequences
Slightly more files than a plain Django project, in exchange for testable use-cases and enforceable boundaries.
