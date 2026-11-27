#!/bin/sh
set -e

mkdir -p "${UPLOAD_DIR:-/app/storage/uploads}" "${GENERATED_DIR:-/app/storage/generated}"

if [ -f "alembic.ini" ]; then
  echo "Running Alembic migrations..."
  alembic upgrade head || echo "No migrations applied or migration warning."
fi

if [ -f "app/seed/seed.py" ]; then
  echo "Running full idempotent seed..."
  python -m app.seed.seed || echo "Seed step skipped or failed."
elif [ -f "app/seed/seed_base.py" ]; then
  echo "Running base idempotent seed..."
  python -m app.seed.seed_base || echo "Base seed step skipped or failed."
fi

exec uvicorn app.main:app --host 0.0.0.0 --port 8000
