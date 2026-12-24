# How good are the answers?

## Run the checks

```bash
docker compose exec api python eval.py you@example.com   # does search find the right page? (seconds)
docker compose exec api python eval_answers.py you@example.com --every 20   # quick look at five answers
docker compose exec api python eval_answers.py you@example.com --save my-run   # all 100 answers (about 30 minutes on an M4)
```

`eval.py` prints three scores: search by meaning alone, meaning and keywords counting equally (how the app worked at the baseline), and the weighting the app uses now.

## The test set

The test set is 100 questions about the public sample documents (`apps/api/eval_questions.json`): 80 the documents answer and 20 they do not. An answer to one of the 80 passes when it contains every expected fact, cites an expected page and cites only sources it was given. For the other 20 the only right answer is "not found", with nothing else claimed. A test checks that every expected fact really is in its page.

## Score on a fresh install

24 December 2026, the production version with `gemma3:4b` and `bge-m3` on a Mac with an M4 (`apps/api/eval_results/stage5-fresh-install.json`):

| Check | Score |
| --- | --- |
| Search: right page in the top 8 | 79 of 80 |
| Search: right page first | 72 of 80 |
| Answers: questions the documents answer | 62 of 80 |
| Answers: "not found" when it should be | 3 of 20 |
| **All answers** | **65 of 100** |
| Time for a full answer | 18 s typical; the slowest 1 in 20 take 36 s or more |

In 17 of the 18 answerable questions it got wrong, the model had been given the right page. When the documents have no answer it usually writes about something related; in 6 of those 17 failures it does add "I could not find this in the documents", but only at the end.

This is lower than the experiments below, which gave 74 and 73. They used documents loaded on 15 November, the day before the app started joining very short sections to the next one. Between the last experiment and this run, 11 questions went from wrong to right and 19 from right to wrong. If both versions were equally good, a gap that big would still turn up about 1 time in 5, so the new splitting is a likely cause but not a proven one.

Compare the experiments below with each other, not with this table. Their main result holds on a fresh install too: the right page comes first for 72 questions with the current keyword weight, 67 when keywords count as much as meaning, and 70 without keywords.

## Baseline

24 December 2026, `gemma3:4b` and `bge-m3` on a Mac with an M4 (`apps/api/eval_results/stage1-baseline.json`):

| Check | Score |
| --- | --- |
| Search: right page in the top 8 | 78 of 80 |
| Search: right page first | 65 of 80 |
| Answers: questions the documents answer | 68 of 80 |
| Answers: "not found" when it should be | 6 of 20 |
| **All answers** | **74 of 100** |

## Which page comes first: before and after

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

## Did better search give better answers?

No. All 100 questions again (`apps/api/eval_results/stage2-weighted.json`):

| Answers | Before | Now |
| --- | --- | --- |
| Questions the documents answer | 68 of 80 | 65 of 80 |
| "Not found" when it should be | 6 of 20 | 8 of 20 |
| **All** | **74 of 100** | **73 of 100** |

11 questions went from wrong to right and 12 from right to wrong, which is no measurable change. In 12 of the 15 answerable questions it still gets wrong, the model was given the right page. Six of the 15 are answers with citations that then say "I could not find this in the documents". The next improvement has to come from the answer step, not from search.

## Comparing versions

`--save NAME` keeps every answer and mark in `apps/api/eval_results/`, so two versions can be compared question by question. After correcting the answer key, `--rescore NAME` marks the saved answers again without asking the model.

`eval.py` also prints how close the best matches were and, when it can, suggests a value for `MAX_DISTANCE`. This is an optional cut-off (set in `.env`) that makes the assistant answer "not found" without calling the model when nothing in the documents is close enough.
