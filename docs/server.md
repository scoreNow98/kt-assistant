# Running it on a server

Any Linux server with Docker works, for example a small VM. Point a domain's DNS A record at it, then on the server:

```bash
git clone https://github.com/scoreNow98/kt-assistant.git && cd kt-assistant
cp .env.example .env   # fill in DOMAIN, the two passwords and the model API
docker compose -f docker-compose.prod.yml up -d --build
```

Caddy gets an HTTPS certificate for the domain by itself. The web app and the API share the domain; the API is under `/api`.

Models: a hosted OpenAI-compatible API is the easy choice. To keep everything free and on the server instead, add `--profile local-models` to run Ollama there (needs about 8 GB of memory free), set the model lines in `.env` as shown in `.env.example`, then pull the models once:

```bash
docker compose -f docker-compose.prod.yml exec ollama ollama pull bge-m3
docker compose -f docker-compose.prod.yml exec ollama ollama pull gemma3:4b
docker compose -f docker-compose.prod.yml exec -T ollama sh -c 'cat > /tmp/Modelfile && ollama create kt-gemma3 -f /tmp/Modelfile' < infra/Modelfile
```

## Alerts, logs and backups

- **Alerts:** set `ALERT_WEBHOOK_URL` to a Slack, Google Chat or Discord incoming webhook. Server errors and model-server outages are posted there, at most once a minute.
- **Logs:** `docker compose -f docker-compose.prod.yml logs -f api`. Every question adds one line of numbers (see below).
- **Backups:** `./scripts/backup.sh docker-compose.prod.yml` saves the database to `backups/` and keeps the newest 14. Run it daily with cron (the line is at the top of the script) and copy `backups/` off the server.
- **Restore:** `./scripts/restore.sh backups/<file>.sql.gz docker-compose.prod.yml` replaces all data with that backup after asking you to confirm.

## Speed and cost per question

Every question is measured, and the numbers are kept in three places:

- **Log:** one line per question, also when it fails or the person leaves half way. It holds ids and numbers only: never the question, the answer or an email address.

  ```bash
  docker compose logs api | grep "question {"
  ```

  ```
  question {"outcome": "answered", "workspace": 7, "user": 3, "model": "kt-gemma3", "rewrite_ms": 0, "search_ms": 95, "sources": 8, "first_word_ms": 4210, "total_ms": 13480, "input_tokens": 2950, "output_tokens": 310, "cost_usd": 0.00045, "message": 128}
  ```

  `outcome` is `answered`, `not_found`, `failed` or `stopped` (the person left before the end).
- **Database:** the same numbers next to the saved answer (`messages`).
- **App:** admins see this month's typical and slow times and the cost, for the company and for each workspace, under "Team and access". `python admin.py usage <email>` prints the same.

To see costs, set `PRICE_INPUT_PER_MILLION` and `PRICE_OUTPUT_PER_MILLION` in `.env` from your model provider's price page (dollars per million tokens), or `0` for a model you run yourself. Until then the cost is "not known", never shown as free. The price is applied when the question is asked, so a later price change does not alter old costs.

Not counted: the search's own embedding call (about 10 tokens), building a "Start here" guide, and loading documents.
