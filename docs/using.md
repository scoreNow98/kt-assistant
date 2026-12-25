# Using KT Assistant

## The four tabs of a workspace

- **Ask:** questions answered from the documents, with sources beside each answer. A follow-up only counts within the same visit and 30 minutes, and the page shows when a question is being treated as a follow-up. An answer can be stopped, retried, or removed.
- **Start here:** an onboarding guide an admin creates in one click: five cited sections and a reading order.
- **Gaps:** questions from the last 30 days the documents could not answer, or whose answers were marked not helpful. Who asked is not shown. A gap closes by itself once the question is asked again and answered. Admins can dismiss junk questions.
- **Hand over:** someone leaving answers those gaps and a few standard questions; the answers are saved as a document that later answers cite.

## Loading documents again

After an update that changes how documents are split, load them again with `--replace`:

```bash
docker compose exec api python ingest.py --replace you@example.com client-a /sample-data/client-a
```

## Who can see what

- An **admin** sees every workspace of the company, creates workspaces and invites people under "Team and access".
- A **member** sees only the workspaces an admin ticked for them.
- Another company sees nothing. This is enforced twice: in the API, and in Postgres itself with row-level security ([`apps/api/schema.sql`](../apps/api/schema.sql)).

Invites are links the admin copies and sends; the app does not send email. An admin, or the person who added it, can remove a document (in the document list of a workspace). Admins can remove a person (under "Team and access"); a removed person is signed out at once.

## Fixing mistakes

- **Wrong document:** the person who added it or an admin removes it from the document list of the workspace. Uploading a changed file with the same name asks whether to replace the old one.
- **Wrong file picked:** files of the wrong type, empty files and files over 20 MB are refused before upload, with a reason per file.
- **Wrong workspace:** an admin can rename or delete it. Deleting removes its documents, questions and guide.
- **Wrong question (or something pasted by mistake):** each person can remove their own question, or all of them, from a workspace. The text is erased; the question still counts toward the month's plan usage.
- **Wrong invite or role:** pending invites can be revoked and a person's role changed under "Team and access".
- **Junk in the gap report:** an admin can dismiss it.

## Change the models

The API talks to any OpenAI-compatible server. Create a `.env` file next to `docker-compose.yml`:

```bash
LLM_BASE_URL=http://host.docker.internal:11434/v1
LLM_API_KEY=ollama
EMBED_MODEL=bge-m3
CHAT_MODEL=kt-gemma3
```

Documents embedded with one embedding model are not searched with another, so reload the documents after changing `EMBED_MODEL`.

## Plans and limits

Each company has a plan with a monthly question limit and limits on documents and people (`PLANS` in `apps/api/main.py`; the numbers are placeholders until pricing is set). Admins see usage under "Team and access". Until billing exists, change a company's plan by hand:

```bash
docker compose exec api python admin.py usage someone@company.com
docker compose exec api python admin.py set-plan someone@company.com team
```
