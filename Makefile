.PHONY: up down test lint fmt types arch check api-types web-check bench demo
up:    ; docker compose up --build
down:  ; docker compose down
test:  ; cd backend && python -m pytest
lint:  ; cd backend && ruff check .
fmt:   ; cd backend && ruff format . && ruff check . --fix
types: ; cd backend && mypy apps config
arch:  ; cd backend && lint-imports
api-types: ## regenerate the OpenAPI schema and the typed TS client
	cd backend && python manage.py spectacular --file ../frontend/openapi.json --settings=config.settings.test
	cd frontend && npm run gen:api
web-check: ; cd frontend && npm run typecheck && npm test && npm run build
check: lint types arch test web-check   ## everything CI runs

bench: ## seed 200k expenses and benchmark the hot paths (DATABASE_URL must point at a Postgres)
	cd backend \&\& python manage.py migrate -v0 \&\& python manage.py seed_load --expenses 200000 --members 12 | tee /tmp/jiring-bench.out
	cd backend \&\& THROTTLE_USER=1000000/min python manage.py bench $$(sed "s/.*circle=\([^ ]*\).*/\1/" /tmp/jiring-bench.out)
