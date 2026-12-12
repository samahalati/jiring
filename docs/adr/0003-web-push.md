# ADR 0003: Web Push as best-effort, SSRF-safe

**Status:** accepted

## Context
Browsers give the *client* a push-service URL and the server later POSTs to it. Accepting any URL there is
a server-side request forgery primitive. Push services (FCM for Chrome/Android) are also unreliable from
inside Iran.

## Decision
- **Allowlist the endpoint**: https only, no userinfo, port 443, host equal to or a subdomain of FCM, Mozilla
  autopush, Apple or WNS. Checked on subscribe *and again at send time* (rows stored before a rule change).
  Redirects are never followed (`max_redirects = 0`).
- **Strategy** (`PUSH_BACKEND` = none | webpush | fake), like SMS and payments. Off by default.
- **Claim, then send**: a Celery relay claims rows with `SELECT … FOR UPDATE SKIP LOCKED` (`pushed_at`)
  before sending, so retries and concurrent workers never double-push; notifications older than 15 minutes
  stay in-app only instead of arriving late.
- **The in-app bell remains the source of truth**; push is a nudge. Dead subscriptions (404/410) are pruned;
  a device that changes hands is re-assigned by endpoint; ten devices per user at most.
- **Payloads are ids in, same-origin path out**; the service worker accepts only same-origin paths, so a
  payload cannot send the user elsewhere. Web Push payloads are end-to-end encrypted, so the push service
  never sees expense text.

## Honest limits
Delivery through a real push service has not been exercised here (unreachable from the build sandbox); the
relay is tested against a fake sender and the browser side only for its UI contract.
