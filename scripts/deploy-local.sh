#!/usr/bin/env bash
# Builds and starts the production version on this computer at http://localhost:8080. Costs nothing.
# Run it again after a code change; data is kept. Stop it with: docker compose -p kt-local stop
set -euo pipefail
cd "$(dirname "$0")/.."

models=$(curl -sf http://localhost:11434/api/tags) || { echo "Open Ollama first, then run this again."; exit 1; }
for model in bge-m3 kt-gemma3; do
  grep -q "\"$model:latest\"" <<< "$models" || { echo "The model $model is missing. See \"Run it\" in README.md."; exit 1; }
done

if [ ! -f .env.local ]; then  # made once: the database keeps the password it was created with
  (umask 077; cat > .env.local <<ENV
DOMAIN=localhost
DB_PASSWORD=$(openssl rand -hex 24)
APP_DB_PASSWORD=$(openssl rand -hex 24)
LLM_BASE_URL=http://host.docker.internal:11434/v1
LLM_API_KEY=ollama
EMBED_MODEL=bge-m3
CHAT_MODEL=kt-gemma3
PRICE_INPUT_PER_MILLION=0
PRICE_OUTPUT_PER_MILLION=0
OPEN_SIGNUP=0
ENV
  )
fi

docker compose --env-file .env.local -f docker-compose.prod.yml -f docker-compose.local.yml up -d --build --quiet-pull
for _ in $(seq 60); do
  curl -sf http://localhost:8080/api/health > /dev/null && { echo "Running at http://localhost:8080"; exit 0; }
  sleep 1
done
echo "It did not start. Look at: docker compose -p kt-local logs api"; exit 1
