.PHONY: up down build dev seed test migrate logs reset

up:
	docker compose up --build

down:
	docker compose down

build:
	docker compose build

dev:
	docker compose up

seed:
	docker compose exec backend python -m scripts.seed

reset:
	docker compose exec backend python -m scripts.reset

test:
	docker compose exec backend pytest

migrate:
	docker compose exec backend alembic upgrade head

logs:
	docker compose logs -f backend frontend
