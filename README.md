# KT Assistant

[![Tests](https://github.com/scoreNow98/kt-assistant/actions/workflows/tests.yml/badge.svg?branch=main)](https://github.com/scoreNow98/kt-assistant/actions/workflows/tests.yml)

When a project changes hands, the answers are in documents nobody has time to read. KT Assistant answers questions from a project's own documents and shows the passages it used, so you can check them. It is built for service teams, with one private workspace per client.

![A question answered in the client-a workspace, with the source passages beside the answer](docs/screenshot.jpg)

## What it does

- **Ask:** answers with numbered sources, and "not found" when the documents do not say.
- **Start here:** a cited guide and reading order for someone new to the project.
- **Gaps:** the questions the documents could not answer.
- **Hand over:** a person leaving answers those gaps, and later answers cite them.

Clients are kept apart twice: by the API, and by Postgres row-level security, which hides other clients' rows even if the API has a bug.

## How it works

```mermaid
flowchart LR
  D[Documents] --> P[("Passages in Postgres<br/>+ pgvector")]
  Q[Question] --> S["Search by meaning<br/>and by keywords"]
  P --> S
  S --> T[Best 8 passages] --> M{"AI model: is the<br/>answer in there?"}
  M -- yes --> A["Answer with<br/>its sources"]
  M -- no --> N["Not found"]
```

FastAPI and Postgres 17 (pgvector) behind a Next.js web app. The models run locally in Ollama, or on any API that speaks the OpenAI format.

## How good is it?

Measured on a fresh install with a test set of 100 questions about public documents, using a small local model (`gemma3:4b`) on a Mac with an M4:

| | |
| --- | --- |
| Right page found first | 72 of 80 questions |
| Correct answers, when the documents have one | 65 of 80 |
| Correctly says "not found", when they do not | 15 of 20 |
| Typical time for a full answer | 18 s in the test run; 10 to 16 s for single questions |

The weak spot is the small model, not the search: in 14 of the 15 answerable questions it got wrong, it had been given the right page. How this is measured, and what was tried: [docs/evaluation.md](docs/evaluation.md).

## Decisions worth knowing

- **Decide first, then write.** The model must say YES or NO to "is the answer in these passages?" before it may write. That took correct "not found" answers from 3 to 15 of 20, and the total from 65 to 80 of 100. Moving the same rule around inside one prompt did not help.
- **No reranker.** I tested two. Neither put the right page first more often than changing how much keywords count, which is free. One made it worse (64 of 80).
- **Logs hold numbers, never text.** Each question logs its time, tokens and cost, but not the question or the answer, because clients type private things.
- **Unknown is not zero.** If the price of a model is not set, the cost shows as "not known", not $0.

## Run it

You need [Docker Desktop](https://www.docker.com/products/docker-desktop/) and [Ollama](https://ollama.com/download), both open. The models are free and take about 4.5 GB.

```bash
ollama pull bge-m3 && ollama pull gemma3:4b
ollama create kt-gemma3 -f infra/Modelfile   # the same model with room for longer prompts
./scripts/fetch_sample_data.sh               # public FastAPI and Ollama docs, as two pretend clients
docker compose up --build
```

Open http://localhost:3000 and create a company account; its first account is the admin. Then, in a second terminal, load the sample documents with the email you signed up with (several minutes the first time):

```bash
docker compose exec api python ingest.py you@example.com client-a /sample-data/client-a
docker compose exec api python ingest.py you@example.com client-b /sample-data/client-b
```

Reload the page, open `client-a` and ask "How do I allow requests from a frontend on a different origin?".

## Tests

```bash
docker compose run --rm api pytest
```

They run against a real Postgres with the AI models faked, and include attempts to read another company's data. GitHub runs them on every pull request.

## More

- [Using it](docs/using.md): the tabs, who sees what, fixing mistakes, changing the models
- [Running the production version](docs/server.md): free on your own computer or on a server, plus alerts, logs, backups, speed and cost
- [AWS plan](docs/aws.md): one small server and Amazon Bedrock. Not deployed.
- [How good are the answers?](docs/evaluation.md): the test set, scores and experiments
- [Known limits](docs/limits.md) and what comes next

```
apps/api/     FastAPI backend: main.py routes, rag.py search and answers, schema.sql tables and access rules
apps/web/     Next.js frontend
infra/        database setup, the model file, the production Caddy config and the AWS scripts
scripts/      sample data, local deploy, backup and restore
```

## Licence

[MIT](LICENSE). The sample documents belong to the FastAPI and Ollama projects (both MIT) and are downloaded, not stored here.
