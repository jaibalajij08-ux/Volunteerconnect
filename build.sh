#!/usr/bin/env bash
# Build script executed by Render on every deployment
set -o errexit

pip install -r requirements.txt
python manage.py collectstatic --no-input
python manage.py migrate --no-input

if [ "${SEED_DEMO_DATA:-false}" = "true" ]; then
  python manage.py seed_data
fi
