from collections import Counter

import rag


def test_chunk_splits_on_headings_but_not_on_code_comments():
    # min_chars=0 turns merging off, to see the splits. Headings are now a path: "Run" sits under "Setup".
    text = "intro\n\n# Setup { #setup }\ninstall it\n```python\n# not a heading\nx = 1\n```\n## Run\nstart it\n"
    assert rag.chunk(text, min_chars=0) == [
        ("", "intro"),
        ("Setup", "install it\n```python\n# not a heading\nx = 1\n```"),
        ("Setup > Run", "start it"),
    ]


def test_chunk_heading_path_follows_levels():
    text = "# A\n" + "a" * 400 + "\n## B\n" + "b" * 400 + "\n### C\n" + "c" * 400 + "\n## D\n" + "d" * 400 + "\n# E\n" + "e" * 400
    assert [h for h, _ in rag.chunk(text)] == ["A", "A > B", "A > B > C", "A > D", "E"]


def test_chunk_merges_short_sections_into_the_next_keeping_their_heading():
    text = "# Ports\nUse 8080.\n# Env\nSet DEBUG=1.\n# Deploy\n" + "Run make deploy. " * 30 + "\n# Last\nshort"
    assert rag.chunk(text) == [
        ("Deploy", "Ports\nUse 8080.\n\nEnv\nSet DEBUG=1.\n\n" + ("Run make deploy. " * 30).strip()),
        ("Last", "short"),  # nothing follows, so it stays
    ]


def test_chunk_uses_front_matter_title_and_drops_the_block():
    text = '---\ntitle: "Quick start"\nsidebarTitle: Start\n---\n' + "x" * 400 + "\n## Install\n" + "y" * 400
    assert rag.chunk(text) == [("Quick start", "x" * 400), ("Quick start > Install", "y" * 400)]
    # A "# Title" repeating the front matter title is not doubled.
    assert [h for h, _ in rag.chunk("---\ntitle: Quick start\n---\n# Quick start\n" + "x" * 400)] == ["Quick start"]
    # Without a closing line it is not front matter.
    assert rag.chunk("---\ntitle: x\n" + "z" * 400)[0][1].startswith("---")


def test_not_found_needs_a_valid_citation():
    sources = [{"n": 1, "document": "a.md"}, {"n": 2, "document": "b.md"}]
    assert not rag.is_not_found("Restart it [2].", sources)
    assert rag.is_not_found("Restart it.", sources)  # no citation
    assert rag.is_not_found("Restart it [3].", sources)  # cites a source that was not shown
    assert rag.is_not_found("Sorry, I could not find this in the documents [1].", sources)
    assert rag.is_not_found(rag.NOT_FOUND, [])


def test_eval_answers_scoring():
    from eval_answers import score

    sources = [{"n": 1, "document": "tutorial/cors.md"}, {"n": 2, "document": "tutorial/testing.md"}]
    cors = {"expect": ["tutorial/cors.md"], "facts": ["CORSMiddleware", "origin|domain"]}
    assert score(cors, "Add corsmiddleware for the Domain [1].", sources) == (True, "ok")  # any case, either word
    assert score(cors, "Add CORSMiddleware [1].", sources)[0] is False  # every fact is needed
    assert score(cors, "Add CORSMiddleware, origin [2].", sources)[0] is False  # wrong document
    assert score(cors, "Add CORSMiddleware, origin [1][5].", sources)[0] is False  # [5] was not a source
    assert score(cors, rag.NOT_FOUND, sources)[0] is False
    several = {"expect": ["a.md", "tutorial/testing.md"], "facts": ["TestClient"]}
    assert score(several, "Use TestClient [2].", sources) == (True, "ok")
    unanswerable = {"expect": None}
    assert score(unanswerable, rag.NOT_FOUND, sources)[0] is True
    assert score(unanswerable, "It is 42 [1].", sources)[0] is False
    assert score(unanswerable, "Probably 42.", sources)[0] is False  # a guess, even without a source
    assert score(unanswerable, f"It is 42 [1]. {rag.NOT_FOUND}", sources)[0] is False  # a guess, then a refusal
    code = "Add CORSMiddleware for the origin [1].\n```python\nprint(r.choices[0])\n```\nor `r.choices[0]`"
    assert score(cors, code, sources) == (True, "ok")  # [0] in code is not a citation
    # The app shows both of these as "not found", so they fail, for different reasons.
    assert score(cors, "Add CORSMiddleware for the origin.", sources) == (False, "cites no source")
    assert score(cors, f"Add CORSMiddleware, origin [1]. {rag.NOT_FOUND}", sources) == (False, "says not found")


def test_eval_rank_needs_the_exact_page():
    from eval import rank

    found = [{"document": "cloud/faq.mdx"}, {"document": "gpu.mdx"}, {"document": "faq.mdx"}]
    assert rank(found, ["faq.mdx"]) == 3  # cloud/faq.mdx is another page
    assert rank(found, ["faq.mdx", "gpu.mdx"]) == 2
    assert rank(found, ["cli.mdx"]) is None


def test_eval_questions_are_100_and_well_formed():
    from collections import Counter

    from eval import load_questions

    questions = load_questions()
    assert len(questions) == 100 and len({q["id"] for q in questions}) == 100
    assert len({q["question"].lower() for q in questions}) == 100
    assert Counter(q["expect"] is None for q in questions) == {False: 80, True: 20}
    for q in questions:
        assert q["workspace"] in ("client-a", "client-b")
        assert q["expect"] is None or (q["expect"] and q["facts"]), q["id"]


def test_practice_questions_are_not_in_the_test_set():
    """Prompts are tuned on the practice questions. If one were in the test set too, the score would flatter the app."""
    from eval import load_questions

    test, practice = load_questions(), load_questions(practice=True)
    assert len({q["question"].lower() for q in practice}) == len(practice) == 56
    assert not {q["question"].lower() for q in test} & {q["question"].lower() for q in practice}


def test_eval_facts_are_in_the_expected_pages():
    """Guards the answer key itself: a fact the page does not contain could never be answered from it."""
    from pathlib import Path

    import pytest

    from eval import has_fact, load_questions

    here = Path(__file__).resolve()
    root = next((p / "sample-data" for p in here.parents if (p / "sample-data" / "client-a").exists()), None)
    if root is None:
        pytest.skip("sample data not downloaded")
    for q in load_questions() + load_questions(practice=True):
        for page in q["expect"] or []:
            text = (root / q["workspace"] / page).read_text()
            assert all(has_fact(text, fact) for fact in q["facts"]), (q["id"], page)


def test_eval_suggests_max_distance_only_without_overlap():
    from eval import suggest_max_distance

    assert suggest_max_distance([0.2, 0.3], [0.5, 0.6]) == 0.4
    assert suggest_max_distance([0.2, 0.55], [0.5, 0.6]) is None
    assert suggest_max_distance([0.2], []) is None


def test_chunk_caps_long_text():
    pieces = rag.chunk("word " * 2000, max_chars=500)  # one 10,000-character line
    assert len(pieces) > 5 and all(len(text) <= 1000 for _, text in pieces)
    pieces = rag.chunk("\n\n".join(["line " * 60] * 20), max_chars=500)
    assert len(pieces) > 5 and all(len(text) < 1000 for _, text in pieces)


def test_unsupported_file_type_is_rejected():
    import pytest

    with pytest.raises(ValueError):
        rag.extract("photo.png", b"x")


def test_chat_stream_reads_server_sent_events(monkeypatch):
    from contextlib import contextmanager

    events = [
        'data: {"choices":[{"delta":{"role":"assistant"}}]}',
        "",
        'data: {"choices":[{"delta":{"content":"Use make "}}]}',
        ": keep-alive comment",
        'data: {"choices":[{"delta":{"content":"restart [1]"}}],"usage":{"prompt_tokens":12,"completion_tokens":3}}',  # some servers count along
        'data: {"choices":[],"usage":{"prompt_tokens":12,"completion_tokens":5}}',
        "data: [DONE]",
    ]

    class Response:
        def raise_for_status(self):
            pass

        def iter_lines(self):
            return iter(events)

    @contextmanager
    def fake_stream(method, url, **kwargs):
        assert kwargs["json"]["stream"] is True and kwargs["json"]["stream_options"] == {"include_usage": True}
        yield Response()

    monkeypatch.setattr(rag.httpx, "stream", fake_stream)
    used = Counter()
    assert "".join(rag.chat_stream("system", "user", used)) == "Use make restart [1]"
    assert used == {"calls": 1, "reported": 1, "input": 12, "output": 5}


def source(n=1):
    return {"n": n, "document": "runbook.md", "heading": "Deploy", "text": "Restart with make restart."}


def test_the_model_decides_whether_the_sources_hold_the_answer_before_it_writes(monkeypatch):
    asked = []
    monkeypatch.setattr(rag, "chat_stream", lambda system, user, used: asked.append("answer") or iter(["Use make restart [1]"]))
    for reply in ("NO", "No.", "**NO**"):
        monkeypatch.setattr(rag, "chat", lambda system, user, used, max_tokens=None, reply=reply: asked.append(user) or reply)
        assert "".join(rag.answer_stream([source()], "Who owns billing?")) == rag.NOT_FOUND
    assert len(asked) == 3 and "answer" not in asked  # one check each time, and no answer was asked for
    assert "Restart with make restart." in asked[0] and "Who owns billing?" in asked[0]


def test_an_answer_is_written_unless_the_check_says_no(monkeypatch):
    prompts = []
    monkeypatch.setattr(rag, "chat_stream", lambda system, user, used: prompts.append((system, user)) or iter(["Use make ", "restart [1]"]))
    for reply in ("YES", "Yes.", "", "Normally you", "Note that"):  # only a clear NO may hide an answer
        monkeypatch.setattr(rag, "chat", lambda system, user, used, max_tokens=None, reply=reply: prompts.append((system, user)) or reply)
        assert "".join(rag.answer_stream([source()], "How do I restart?")) == "Use make restart [1]"
    (check_system, check), (system, user) = prompts[:2]
    start = user[: user.index("How do I restart?") + len("How do I restart?")]
    assert check_system == system and check.startswith(start)  # so a local model reads the sources only once
    assert rag.NOT_FOUND not in system + user  # told about it here, small models add it to good answers
    assert "at most five sentences" in user[len(start) :]  # without a limit, one answer repeated itself for minutes


def test_a_check_without_text_does_not_stop_the_answer(monkeypatch):
    """A model that thinks first can spend the check's few tokens on that and send no text at all."""
    monkeypatch.setattr(rag, "_post", lambda path, body: {"choices": [{"message": {"content": None}}]})
    monkeypatch.setattr(rag, "chat_stream", lambda system, user, used: iter(["Use make restart [1]"]))
    assert "".join(rag.answer_stream([source()], "How do I restart?")) == "Use make restart [1]"


def test_the_check_is_short_and_counted_in_tokens_and_cost(monkeypatch):
    reply = {"choices": [{"message": {"content": "NO"}}], "usage": {"prompt_tokens": 2000, "completion_tokens": 2}}
    sent = []
    monkeypatch.setattr(rag, "_post", lambda path, body: sent.append(body) or reply)
    used = Counter()
    assert "".join(rag.answer_stream([source()], "Who owns billing?", used)) == rag.NOT_FOUND
    assert used == {"calls": 1, "reported": 1, "input": 2000, "output": 2}
    assert sent[0]["max_tokens"] <= 5  # else a small model may write a whole answer here, and then again


def test_rewriting_a_follow_up_counts_its_tokens(monkeypatch):
    reply = {"choices": [{"message": {"content": "How do I restart it?"}}], "usage": {"prompt_tokens": 80, "completion_tokens": 7}}
    monkeypatch.setattr(rag, "_post", lambda path, body: reply)
    used = Counter()
    assert rag.rewrite("and restart?", [{"question": "q", "answer": "a"}], used) == "How do I restart it?"
    assert used == {"calls": 1, "reported": 1, "input": 80, "output": 7}


def test_tokens_and_cost_are_unknown_rather_than_zero_when_not_reported(monkeypatch):
    monkeypatch.setattr(rag, "PRICE_INPUT", 0.5)
    monkeypatch.setattr(rag, "PRICE_OUTPUT", 2.0)
    assert rag.tokens_and_cost(Counter(calls=1, reported=1, input=1_000_000, output=500_000)) == (1_000_000, 500_000, 1.5)
    assert rag.tokens_and_cost(Counter(calls=2, reported=1, input=10, output=1)) == (None, None, None)
    assert rag.tokens_and_cost(Counter()) == (0, 0, 0.0)  # nothing found, so the model was not called
    monkeypatch.setattr(rag, "PRICE_OUTPUT", None)
    assert rag.tokens_and_cost(Counter(calls=1, reported=1, input=10, output=1)) == (10, 1, None)


def test_keywords_keep_only_word_characters():
    assert rag._keywords("Why does E1234 & allow_origins :* fail?") == "Why | does | E1234 | allow_origins | fail"
    assert rag._keywords("कैसे चलाएं?") == "कैसे | चलाएं"


def test_unreadable_files_raise_value_error_not_a_crash():
    import pytest

    for name, data in [("broken.pdf", b"%PDF-1.4 not really"), ("broken.docx", b"PK\x03\x04 nope")]:
        with pytest.raises(ValueError):
            rag.extract(name, data)


def test_utf16_and_nul_bytes_are_read_as_text():
    assert rag.extract("notes.txt", "Restart with make restart".encode("utf-16")) == [(None, "Restart with make restart")]
    assert rag.extract("notes.txt", b"a\x00b") == [(None, "ab")]


def test_docx_tables_are_kept():
    import io

    from docx import Document

    doc = Document()
    doc.add_heading("Owners", level=1)
    table = doc.add_table(rows=1, cols=2)
    table.rows[0].cells[0].text, table.rows[0].cells[1].text = "billing", "Priya"
    buf = io.BytesIO()
    doc.save(buf)
    text = rag.extract("owners.docx", buf.getvalue())[0][1]
    assert "# Owners" in text and "billing | Priya" in text


def test_fit_keeps_best_sources_within_budget(monkeypatch):
    monkeypatch.setattr(rag, "MAX_CONTEXT_CHARS", 1000)
    sources = [{"n": i, "document": "d.md", "heading": "h", "text": "x" * 400} for i in range(1, 9)]
    assert [s["n"] for s in rag.fit(sources)] == [1, 2]
    assert [s["n"] for s in rag.fit([{"n": 1, "document": "d", "heading": "h", "text": "x" * 5000}])] == [1]


def test_cited_order_follows_the_text():
    assert rag.cited_order("First [3]. Then [1, 3]. Also [Source 2].") == [3, 1, 2]


def test_titan_embeddings_use_bedrocks_own_address_one_text_at_a_time(monkeypatch):
    calls = []

    class Reply:
        def raise_for_status(self):
            pass

        def json(self):
            return {"embedding": [float(len(calls)), 0.0], "inputTextTokenCount": 3}

    def fake_post(url, json, headers, timeout):
        calls.append((url, json))
        return Reply()

    monkeypatch.setattr(rag.httpx, "post", fake_post)
    monkeypatch.setattr(rag, "LLM_BASE_URL", "https://bedrock-runtime.ap-south-1.amazonaws.com/openai/v1")
    monkeypatch.setattr(rag, "EMBED_MODEL", "amazon.titan-embed-text-v2:0")
    assert rag.embed(["first", "second"]) == [[1.0, 0.0], [2.0, 0.0]]
    url = "https://bedrock-runtime.ap-south-1.amazonaws.com/model/amazon.titan-embed-text-v2:0/invoke"
    assert calls == [(url, {"inputText": "first"}), (url, {"inputText": "second"})]
