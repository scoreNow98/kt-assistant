# Known limits

Still open, from reviews of security, correctness and accuracy:

- Answers are grounded by the prompt only. The model always receives the best passages, even for a question the documents do not cover, so a small model can write a confident wrong answer. A cut-off exists (`MAX_DISTANCE`) but is off: on the test set, questions with and without an answer look equally close, so it would turn away good questions too.
- The model is weak at refusing: it says "not found" for only 3 of the 20 questions the documents cannot answer. It also sometimes adds "I could not find this in the documents" after a good answer, which the app then shows as not found.
- The answer check looks for key facts and citations. It does not judge whether the rest of an answer is relevant or well written.
- An answer counts as "not found" when it says so or cites none of its sources; a confident wrong answer that cites a real source is still not caught.
- At most 8 answers are written at once per API process (`MAX_CONCURRENT_ANSWERS`); beyond that people see "busy, try again".
- Email addresses are not verified. On a server sign-up is by invite unless `OPEN_SIGNUP=1` is set; when it is open, anyone can create a company, and signup reveals whether an email already has an account.
- Uploaded documents can contain instructions aimed at the model; they can mislead answers within that workspace.
- The interface and keyword search are in English. Search by meaning uses a multilingual model, but other languages have not been tested.

## Next

Billing (needs a payment provider account), then connectors: GitHub repositories, then Slack and meeting notes.
