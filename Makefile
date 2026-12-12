.PHONY: up down test lint fmt types arch check
up:    ; docker compose up --build
down:  ; docker compose down
test:  ; cd backend && python -m pytest
lint:  ; cd backend && ruff check .
fmt:   ; cd backend && ruff format . && ruff check . --fix
types: ; cd backend && mypy apps config
arch:  ; cd backend && lint-imports
check: lint types arch test   ## everything CI runs
