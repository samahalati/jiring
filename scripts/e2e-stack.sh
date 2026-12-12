#!/usr/bin/env bash
# Boot the whole app (seeded Django + built Next.js) for e2e/demo without Docker.
#   scripts/e2e-stack.sh start | stop
# Needs: Redis on :6379, backend venv installed, frontend built (`npm run build`).
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
RUN="${E2E_RUN_DIR:-/tmp/jiring-e2e}"
export DJANGO_SETTINGS_MODULE=config.settings.dev
export DATABASE_URL="${DATABASE_URL:-sqlite:///$RUN/db.sqlite3}"
export PLACES_BACKEND=fake WEATHER_BACKEND=fake PUSH_BACKEND=fake VAPID_PUBLIC_KEY=BEtestOnlyPublicKeyNotARealOne
export CELERY_TASK_ALWAYS_EAGER=true OTP_FIXED_CODE="${OTP_FIXED_CODE:-123456}"
export THROTTLE_OTP=1000/min THROTTLE_USER=100000/min THROTTLE_ANON=100000/min
export REDIS_URL="${REDIS_URL:-redis://localhost:6379/5}"   # own DB index: safe to flush
PY="${PYTHON:-$ROOT/backend/.venv/bin/python}"

case "${1:-start}" in
  start)
    "$0" stop; sleep 1   # never leave a stale server bound to the ports
    mkdir -p "$RUN"; rm -f "$RUN/db.sqlite3"
    redis-cli -u "$REDIS_URL" flushdb >/dev/null 2>&1 || true   # old OTP cooldowns would 429 the first logins
    (cd "$ROOT/backend" && "$PY" manage.py migrate -v0 && "$PY" manage.py seed_demo)
    (cd "$ROOT/backend" && setsid nohup "$PY" manage.py runserver 8000 --noreload >"$RUN/api.log" 2>&1 </dev/null & echo $! >"$RUN/api.pid")
    (cd "$ROOT/frontend" && BACKEND_URL=http://localhost:8000 setsid nohup npx next start -p 3000 >"$RUN/web.log" 2>&1 </dev/null & echo $! >"$RUN/web.pid")
    for url in http://localhost:8000/api/schema/ http://localhost:3000/login; do
      for _ in $(seq 60); do curl -sf -o /dev/null "$url" && break; sleep 1; done
      curl -sf -o /dev/null "$url" || { echo "timeout waiting for $url"; exit 1; }
    done
    echo "ready: http://localhost:3000  (demo phones 09120000001..04, code $OTP_FIXED_CODE)";;
  stop)
    for f in api web; do [ -f "$RUN/$f.pid" ] && kill "$(cat "$RUN/$f.pid")" 2>/dev/null || true; done
    pkill -f "manage.py runserver 8000" 2>/dev/null || true
    pkill -f "next-server" 2>/dev/null || true;;
esac
