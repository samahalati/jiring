.PHONY: up down test lint fmt types arch check api-types web-check bench demo demo-local e2e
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
	cd backend && python manage.py migrate -v0 && python manage.py seed_load --expenses 200000 --members 12 | tee /tmp/jiring-bench.out
	cd backend && THROTTLE_USER=1000000/min python manage.py bench $$(sed "s/.*circle=\([^ ]*\).*/\1/" /tmp/jiring-bench.out)

demo: ## docker compose + seeded demo data (login code 123456)
	OTP_FIXED_CODE=123456 docker compose up --build -d
	docker compose exec api python manage.py seed_demo
	@echo "open http://localhost:3000  (phones 09120000001..04, code 123456)"

demo-local: ## no Docker: SQLite + local Redis; stop with scripts/e2e-stack.sh stop
	cd frontend && npm run build
	scripts/e2e-stack.sh start

e2e: ## boot the seeded stack and run Playwright
	cd frontend && npm run build
	scripts/e2e-stack.sh start
	cd frontend && npx playwright test; status=$$?; ../scripts/e2e-stack.sh stop; exit $$status
