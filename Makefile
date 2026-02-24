.PHONY: run reset-schema migrate seed fresh test test-unit test-integration test-cov

PYTHON := uv run python
ALEMBIC := uv run alembic
PYTEST := uv run pytest

run:
	@echo "Starting development server..."
	uv run uvicorn src.main:app --reload

reset-schema:
	@echo "Resetting schema..."
	$(PYTHON) -m src.scripts.reset_schema

migrate:
	@echo "Running migrations..."
	$(ALEMBIC) upgrade head

seed:
	@echo "Seeding database..."
	$(PYTHON) -m src.locations.seed

fresh: reset-schema migrate seed
	@echo "Database reset, migrated, and seeded."

test:
	@echo "Running all tests..."
	$(PYTEST) -v

test-unit:
	@echo "Running unit tests (no database/redis required)..."
	$(PYTEST) -m "not integration" -v

test-integration:
	@echo "Running integration tests (requires database and redis)..."
	@echo "Make sure Docker containers are running: docker-compose up -d"
	$(PYTEST) -m "integration" -v

test-cov:
	@echo "Running tests with coverage..."
	$(PYTEST) --cov=src --cov-report=html --cov-report=term-missing -v
