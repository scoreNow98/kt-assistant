# How good are the answers?

## Run the checks

```bash
docker compose exec api python eval.py you@example.com   # does search find the right page? (seconds)
docker compose exec api python eval_answers.py you@example.com --every 20   # quick look at five answers
docker compose exec api python eval_answers.py you@example.com --practice   # the 56 practice questions, to try a change on (about 15 minutes)
docker compose exec api python eval_answers.py you@example.com --save my-run   # all 100 answers (about 30 minutes on an M4)
```

`eval.py` prints three scores: search by meaning alone, meaning and keywords counting equally (how the app worked at the baseline), and the weighting the app uses now.

## The test set

Try a change on the 56 practice questions first (`--practice`, from `apps/api/eval_practice.json`): 32 the documents answer and 24 they do not. None of them is in the test set, so the 100 test questions stay a fair test.

The test set is 100 questions about the public sample documents (`apps/api/eval_questions.json`): 80 the documents answer and 20 they do not. An answer to one of the 80 passes when it contains every expected fact, cites an expected page and cites only sources it was given. For the other 20 the only right answer is "not found", with nothing else claimed. A test checks that every expected fact really is in its page.

## Score on a fresh install

25 December 2026, the production version with `gemma3:4b` and `bge-m3` on a MacBook Air with an M4. "Before" is the day before, when one prompt both decided and wrote:

| Check | Before | Now |
| --- | --- | --- |
| Search: right page in the top 8 | 79 of 80 | 79 of 80 |
| Search: right page first | 72 of 80 | 72 of 80 |
| Answers: questions the documents answer | 62 of 80 | 65 of 80 |
| Answers: "not found" when it should be | 3 of 20 | **15 of 20** |
| **All answers** | **65 of 100** | **80 of 100** |
| Time for a full answer, typical | 18 s | 18 s |
| Slowest 1 in 20 | 36 s or more | 30 s or more |

The answers are in `apps/api/eval_results/`: `stage5-fresh-install.json` (before) and `check-first.json` (now).

23 questions went from wrong to right and 8 from right to wrong. If both versions were equally good, a gap that big would turn up about 1 time in 100. The gain is in "not found" (12 gained, none lost); for questions with an answer, 65 against 62 is no measurable change.

What still goes wrong:

- Of the 80 questions with an answer, 15 fail: 5 are turned away as "not found", 5 miss a key fact, 4 cite no source and 1 cites the wrong page. In 14 of the 15 the model had been given the right page.
- Of the 20 without an answer, 5 still get one, about something related. Four of these ask about the client's own people and events, the harder kind (4 of 8 right, against 11 of 12 for the rest).

The test asks 100 questions without a break, which probably slows down a laptop without a fan. Seven single questions in the app took 10 to 16 s, with the first words after 7 to 12 s.

## Decide first, then write

One prompt used to ask for two things at once: answer the question, or reply "I could not find this in the documents". The small model started writing and remembered the second part at the end, or never. It even added that sentence to five answers that were otherwise right.

Now it is first asked "Do the sources above contain the answer to this question? Reply with one word: YES or NO", and may write only if it does not say NO. The wording was chosen on the practice questions, and the 100 test questions were then run once:

| Asked on the practice questions | Rightly said no, of 24 | Wrongly said no, of 32 |
| --- | --- | --- |
| **Do the sources contain the answer to this question?** | **17** | 1 |
| ...the information asked for? | 11 | 0 |
| ...the information asked for? Text about a similar topic does not count | 10 | 0 |
| Is there enough to answer, or are they only about something related? | 9 | 0 |
| Do they answer exactly this, or are they only about something similar? | 6 | 0 |
| Say in one sentence what is there or missing, then FOUND or MISSING | 1 | 0 |

- **Moving the rule was not enough.** In a single prompt, with the rule below the sources and next to the question, the model said "not found" for 3 of 24. Splitting the job is what helped.
- **Stricter wording did worse, not better.** Only measuring showed that.
- **It had a side effect.** Without the old rule, one practice answer had no place to stop and repeated a sentence for almost three minutes. "Answer in at most five sentences" fixed that; the slowest of the 100 answers took 42 s.

The check starts with the same text as the answer, so a local model reads the sources once and the check itself takes about 0.3 s. A hosted model may bill both readings.

## Why the older scores are higher than 65

The 65 is lower than the experiments below, which gave 74 and 73. They used documents loaded on 15 November, the day before the app started joining very short sections to the next one. Between the last experiment and the run that gave 65, 11 questions went from wrong to right and 19 from right to wrong. If both versions were equally good, a gap that big would still turn up about 1 time in 5, so the new splitting is a likely cause but not a proven one.

Compare the experiments below with each other, not with the table above. Their main result holds on a fresh install too: the right page comes first for 72 questions with the current keyword weight, 67 when keywords count as much as meaning, and 70 without keywords.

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

11 questions went from wrong to right and 12 from right to wrong, which is no measurable change. In 12 of the 15 answerable questions it still gets wrong, the model was given the right page. Six of the 15 are answers with citations that then say "I could not find this in the documents". So the next improvement had to come from the answer step, not from search: see [Decide first, then write](#decide-first-then-write).

## Comparing versions

`--save NAME` keeps every answer and mark in `apps/api/eval_results/`, so two versions can be compared question by question. After correcting the answer key, `--rescore NAME` marks the saved answers again without asking the model.

`eval.py` also prints how close the best matches were and, when it can, suggests a value for `MAX_DISTANCE`. This is an optional cut-off (set in `.env`) that makes the assistant answer "not found" without calling the model when nothing in the documents is close enough.
