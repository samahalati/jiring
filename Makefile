.PHONY: up down test lint fmt types arch check api-types web-check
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
