.PHONY: up down build logs test-backend test-frontend seed migrate

up:
	docker compose up --build

down:
	docker compose down

build:
	docker compose build

logs:
	docker compose logs -f

migrate:
	docker compose exec backend alembic upgrade head

seed:
	docker compose exec backend python -m app.seed.seed

test-backend:
	cd backend && pytest -v

test-frontend:
	cd frontend && npm test
