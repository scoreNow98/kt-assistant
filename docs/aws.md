# Running it on AWS (optional)

**Not deployed.** This is a plan for the cheapest setup. The two scripts were tested against a fake AWS only, and the Amazon models have not been tried. To run the same production version free on your own computer, see [server.md](server.md).

One small server in Mumbai runs the whole app. Amazon Bedrock runs the AI models, so the server needs no graphics card.

```mermaid
flowchart LR
  V[Visitor] -- HTTPS --> C
  subgraph S["One t4g.small server (2 GB)"]
    C[Caddy] --> W[Web app]
    C --> A[API] --> D[("Postgres<br/>+ pgvector")]
  end
  A --> B["Amazon Bedrock<br/>AI models"]
```

## What it costs

A new AWS account gets $100 of credits. On the **Free plan** AWS cannot charge you: when the credits or six months run out, it closes the account instead. Prices for Mumbai, checked 24 December 2026:

| | Credits used |
| --- | --- |
| Server (t4g.small) | $8.18 a month |
| Public address | $3.65 a month |
| Disk (20 GB) | $1.82 a month |
| **Always on** | **about $13.65 a month** |
| Questions (`gpt-oss-20b`, estimate) | about $0.35 per 1,000 |
| Loading the sample documents once (Titan) | about $0.01 |

A company on the trial plan can ask 500 questions a month.

## 1. Account

1. Sign up at [aws.amazon.com/free](https://aws.amazon.com/free/), choose the **Free plan**, and turn on two-step sign-in (MFA).
2. In Billing, create a monthly budget of $20 with an email alert.
3. Set the region at the top right to **Asia Pacific (Mumbai)**.

## 2. Server

Open **CloudShell** (the terminal icon at the top of the console) and run:

```bash
git clone https://github.com/scoreNow98/kt-assistant.git && bash kt-assistant/infra/aws-create.sh
```

It prints the server's address. Get a free name for that address, for example at [duckdns.org](https://www.duckdns.org).

## 3. Model key

In the Bedrock console, still in Mumbai, open **API keys** and create a long-term key that expires after the demo period. AWS advises these keys only for trying things out; a real product should use short-lived ones. The key goes into `.env` on the server and nowhere else.

## 4. App

In the EC2 console select the server, then **Connect**, then **EC2 Instance Connect**. Wait two minutes after creating it so Docker is installed. Then:

```bash
git clone https://github.com/scoreNow98/kt-assistant.git && cd kt-assistant && cp .env.example .env
sed -i "s/^DB_PASSWORD=.*/DB_PASSWORD=$(openssl rand -hex 24)/; s/^APP_DB_PASSWORD=.*/APP_DB_PASSWORD=$(openssl rand -hex 24)/" .env
nano .env
```

Fill in your domain, your key and these lines:

```
LLM_BASE_URL=https://bedrock-runtime.ap-south-1.amazonaws.com/openai/v1
EMBED_MODEL=amazon.titan-embed-text-v2:0
CHAT_MODEL=openai.gpt-oss-20b-1:0
PRICE_INPUT_PER_MILLION=0.08
PRICE_OUTPUT_PER_MILLION=0.35
```

Start it, then check that both models answer. The last command should print `1024` and a short greeting:

```bash
docker compose -f docker-compose.prod.yml up -d --build
docker compose -f docker-compose.prod.yml exec api python -c "import rag, collections; print(len(rag.embed(['hi'])[0]), rag.chat('Be brief.', 'Say hello', collections.Counter()))"
```

If the greeting comes with the model's own reasoning, use `mistral.ministral-3-8b-instruct` ($0.18 in and out) instead.

## 5. Company and documents

Sign-up is closed on a live server. This prints a one-time link; open it to create your admin account:

```bash
docker compose -f docker-compose.prod.yml exec api python admin.py add-company "Demo Company"
```

Then load the public sample documents with the email you used:

```bash
./scripts/fetch_sample_data.sh
for c in client-a client-b; do docker compose -f docker-compose.prod.yml run --rm -v ./sample-data:/sample-data:ro api python ingest.py you@example.com $c /sample-data/$c; done
```

Invite visitors from "Team and access". Give them the member role.

## 6. Measure it again

These are different models from the ones in [evaluation.md](evaluation.md), so those scores do not apply until this is run:

```bash
docker compose -f docker-compose.prod.yml exec api python eval.py you@example.com
docker compose -f docker-compose.prod.yml exec api python eval_answers.py you@example.com
```

## Update, and delete

Update: `git pull && docker compose -f docker-compose.prod.yml up -d --build`. Backups: see [server.md](server.md).

When the demo is over, delete everything from CloudShell, then remove the Bedrock key:

```bash
bash kt-assistant/infra/aws-delete.sh
```
