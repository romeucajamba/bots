.PHONY: setup db migrate test lint fmt run bot worker beat

setup:
	uv sync
	test -f .env || cp .env.example .env

db:
	docker compose up -d db redis

migrate:
	uv run python manage.py migrate

test:
	uv run pytest -q

lint:
	uv run ruff check . && uv run ruff format --check . --exclude "*/migrations/*"

fmt:
	uv run ruff format . --exclude "*/migrations/*" && uv run ruff check . --fix

run:
	uv run python manage.py runserver

bot:
	uv run python manage.py run_discord_bot

worker:
	uv run celery -A config worker -l info

beat:
	uv run celery -A config beat -l info -s .venv/celerybeat-schedule
