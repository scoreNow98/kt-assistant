# KT Assistant

Knowledge-transfer assistant for service teams: one workspace per client, answers with links to the source document.

Status: **phase 5, ready for a first paying pilot** (billing not built yet). Each client workspace has four tabs:

- **Ask:** questions answered from the documents, with sources beside each answer (phase 3). A follow-up only counts within the same visit and 30 minutes, and the page shows when a question is being treated as a follow-up. An answer can be stopped, retried, or removed.
- **Start here:** an onboarding guide an admin creates in one click: five cited sections and a reading order.
- **Gaps:** questions from the last 30 days the documents could not answer, or whose answers were marked not helpful. Who asked is not shown. A gap closes by itself once the question is asked again and answered. Admins can dismiss junk questions.
- **Hand over:** someone leaving answers those gaps and a few standard questions; the answers are saved as a document that later answers cite.

## One-time setup

1. Install and open [Docker Desktop](https://www.docker.com/products/docker-desktop/).
2. Install [Ollama](https://ollama.com/download), open it, then download the two free models (about 4.5 GB):

```bash
ollama pull bge-m3      # embeddings, multilingual
ollama pull gemma3:4b   # answers
```

   Then make the version the app uses. Ollama's default window is about 4k tokens and it silently cuts longer prompts, so this one has 8k:

```bash
ollama create kt-gemma3 -f infra/Modelfile
```

3. Download the sample documents. Two open-source projects stand in for two clients; no company data is used.

```bash
./scripts/fetch_sample_data.sh   # FastAPI docs -> client-a, Ollama docs -> client-b
```

## Run

```bash
docker compose up --build
```

Open http://localhost:3000 and choose "Create a company account". The first account of a company is its admin.

Load the sample documents into two workspaces of your company (in a second terminal, several minutes the first time). Use the email you signed up with:

```bash
docker compose exec api python ingest.py you@example.com client-a /sample-data/client-a
docker compose exec api python ingest.py you@example.com client-b /sample-data/client-b
```

After an update that changes how documents are split, load them again with `--replace`:

```bash
docker compose exec api python ingest.py --replace you@example.com client-a /sample-data/client-a
```

Reload the page, open `client-a` and ask, for example, "How do I allow requests from a frontend on a different origin?".

## Who can see what

- An **admin** sees every workspace of the company, creates workspaces and invites people under "Team and access".
- A **member** sees only the workspaces an admin ticked for them.
- Another company sees nothing. This is enforced twice: in the API, and in Postgres itself with row-level security (`apps/api/schema.sql`).

Invites are links the admin copies and sends; the app does not send email. An admin, or the person who added it, can remove a document (in the document list of a workspace). Admins can remove a person (under "Team and access"); a removed person is signed out at once.

## Fixing mistakes

- **Wrong document:** the person who added it or an admin removes it from the document list of the workspace. Uploading a changed file with the same name asks whether to replace the old one.
- **Wrong file picked:** files of the wrong type, empty files and files over 20 MB are refused before upload, with a reason per file.
- **Wrong workspace:** an admin can rename or delete it. Deleting removes its documents, questions and guide.
- **Wrong question (or something pasted by mistake):** each person can remove their own question, or all of them, from a workspace. The text is erased; the question still counts toward the month's plan usage.
- **Wrong invite or role:** pending invites can be revoked and a person's role changed under "Team and access".
- **Junk in the gap report:** an admin can dismiss it.

## Check

```bash
docker compose exec api pytest                           # includes the cross-company leak tests
docker compose exec api python eval.py you@example.com   # does search find the right page? (seconds)
docker compose exec api python eval_answers.py you@example.com --every 20   # quick look at five answers
docker compose exec api python eval_answers.py you@example.com --save my-run   # all 100 answers (about 30 minutes on an M4)
```

The test set is 100 questions about the public sample documents (`apps/api/eval_questions.json`): 80 the documents answer and 20 they do not. An answer to one of the 80 passes when it contains every expected fact, cites an expected page and cites only sources it was given. For the other 20 the only right answer is "not found", with nothing else claimed. A test checks that every expected fact really is in its page.

Baseline, 24 December 2026, `gemma3:4b` and `bge-m3` on a Mac with an M4 (`apps/api/eval_results/stage1-baseline.json`):

| Check | Score |
| --- | --- |
| Search: right page in the top 8 | 78 of 80 |
| Search: right page first | 65 of 80 |
| Answers: questions the documents answer | 68 of 80 |
| Answers: "not found" when it should be | 6 of 20 |
| **All answers** | **74 of 100** |

### Which page comes first: before and after

Measured on the 80 questions the documents answer, on the same Mac:

| Search | Right page first | In the top 8 | Extra time per question |
| --- | --- | --- | --- |
| Before: keywords count as much as meaning | 65 | 78 | none |
| Meaning only, no keywords | 71 | 78 | none |
| **Now: keywords count one tenth as much** | **73** | 77 | none |
| Now + `gemma3:4b` asked to rank the top 8 | 73 | 77 | about 6 s |
| Now + a reranker model (`ms-marco-MiniLM-L6-v2`) | 64 | 77 | about 0.9 s |

Keywords used to pull up pages that only shared common words with the question. They now count for less, but the best keyword match always gets a place in the top 4, so a search for an error code or a setting name still finds it.

Neither reranker is in the app, because neither beat the free change. `apps/api/eval_rerank.py` repeats the reranker model check. The weight was chosen on these same 80 questions, so expect a smaller gain on new ones: choosing it on one half and scoring on the other, 1,000 times, typically gave 71 of 80 (68 to 73). That is a real step up from 65, but no better than meaning only; keywords stay for exact names and codes.

Better search did not give better answers. All 100 questions again (`apps/api/eval_results/stage2-weighted.json`):

| Answers | Before | Now |
| --- | --- | --- |
| Questions the documents answer | 68 of 80 | 65 of 80 |
| "Not found" when it should be | 6 of 20 | 8 of 20 |
| **All** | **74 of 100** | **73 of 100** |

11 questions went from wrong to right and 12 from right to wrong, which is no measurable change. In 12 of the 15 answerable questions it still gets wrong, the model was given the right page. Six of the 15 are answers with citations that then say "I could not find this in the documents". The next improvement has to come from the answer step, not from search.

`--save NAME` keeps every answer and mark in `apps/api/eval_results/`, so two versions can be compared question by question. After correcting the answer key, `--rescore NAME` marks the saved answers again without asking the model.

`eval.py` also prints how close the best matches were and, when it can, suggests a value for `MAX_DISTANCE`. This is an optional cut-off (set in `.env`) that makes the assistant answer "not found" without calling the model when nothing in the documents is close enough.

## Change the models

The API talks to any OpenAI-compatible server. Create a `.env` file next to `docker-compose.yml`:

```bash
LLM_BASE_URL=http://host.docker.internal:11434/v1
LLM_API_KEY=ollama
EMBED_MODEL=bge-m3
CHAT_MODEL=kt-gemma3
```

Documents embedded with one embedding model are not searched with another, so reload the documents after changing `EMBED_MODEL`.

## Layout

```
apps/api/     FastAPI backend: main.py routes, auth.py logins, db.py connections, rag.py search and answers, admin.py operator commands
apps/web/     Next.js frontend
infra/        database setup and the production Caddy config
scripts/      helper scripts
```

`eval.py` prints three scores: search by meaning alone, meaning and keywords counting equally (how the app worked at the baseline), and the weighting the app uses now.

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

## Plans and limits

Each company has a plan with a monthly question limit and limits on documents and people (`PLANS` in `apps/api/main.py`; the numbers are placeholders until pricing is set). Admins see usage under "Team and access". Until billing exists, change a company's plan by hand:

```bash
docker compose exec api python admin.py usage someone@company.com
docker compose exec api python admin.py set-plan someone@company.com team
```

## Deploy to a server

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
- **Logs:** `docker compose -f docker-compose.prod.yml logs -f api`. Every question adds one line of numbers (see "Speed and cost per question").
- **Backups:** `./scripts/backup.sh docker-compose.prod.yml` saves the database to `backups/` and keeps the newest 14. Run it daily with cron (the line is at the top of the script) and copy `backups/` off the server.
- **Restore:** `./scripts/restore.sh backups/<file>.sql.gz docker-compose.prod.yml` replaces all data with that backup after asking you to confirm.

## Known limits

From the review of phase 5 (security, correctness and accuracy), still open:

- Answers are grounded by the prompt only. The model always receives the best passages, even for a question the documents do not cover, so a small model can write a confident wrong answer. `MAX_DISTANCE` is the cut-off for this; it is off until tuned with `eval.py`.
- The model is weak at refusing: it says "not found" for only 8 of the 20 questions the documents cannot answer. It also sometimes adds "I could not find this in the documents" after a good answer, which the app then shows as not found.
- The answer check looks for key facts and citations. It does not judge whether the rest of an answer is relevant or well written.
- An answer counts as "not found" when it says so or cites none of its sources; a confident wrong answer that cites a real source is still not caught.
- At most 8 answers are written at once per API process (`MAX_CONCURRENT_ANSWERS`); beyond that people see "busy, try again".
- Any company can sign up without verifying an email address, and signup reveals whether an email already has an account.
- Uploaded documents can contain instructions aimed at the model; they can mislead answers within that workspace.

## Next

Billing (needs a payment provider account), then connectors: GitHub repositories, then Slack and meeting notes.
