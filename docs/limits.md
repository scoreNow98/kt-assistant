# Known limits

Still open, from reviews of security, correctness and accuracy:

- Answers are grounded by the prompt only. The model always receives the best passages, even for a question the documents do not cover. It is first asked whether they hold the answer, but a small model can get that wrong and then write a confident wrong answer. A cut-off exists (`MAX_DISTANCE`) but is off: on the test set, questions with and without an answer look equally close, so it would turn away good questions too.
- On the test set it still answers 5 of the 20 questions the documents cannot answer, mostly about a client's own people and events, and says "not found" to 5 of the 80 they can. The page then offers the closest passages, so the reader can still look.
- The answer check looks for key facts and citations. It does not judge whether the rest of an answer is relevant or well written.
- An answer counts as "not found" when it says so or cites none of its sources, so a good answer without a source number is shown as not found too (4 of the 80). A confident wrong answer that cites a real source is still not caught.
- At most 8 answers are written at once per API process (`MAX_CONCURRENT_ANSWERS`); beyond that people see "busy, try again".
- Email addresses are not verified. On a server sign-up is by invite unless `OPEN_SIGNUP=1` is set; when it is open, anyone can create a company, and signup reveals whether an email already has an account.
- Uploaded documents can contain instructions aimed at the model; they can mislead answers within that workspace.
- The interface and keyword search are in English. Search by meaning uses a multilingual model, but other languages have not been tested.

## Next

Billing (needs a payment provider account), then connectors: GitHub repositories, then Slack and meeting notes.
