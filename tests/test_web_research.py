# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 Rohn Springfield
"""Market research from the web: a question about the outside world is researched through OpenRouter's web search
tool and answered with cited sources, instead of stopping on "No approved metric matches this request".

The case that started it: "Which distribution channel delivers the lowest cost per retained news media customer?"
asked in a workspace whose data says nothing about news media."""

from __future__ import annotations

import json

import httpx
import pytest

from lyst.analyst import web_research as W

from .conftest import ask

ASKED = "Which distribution channel delivers the lowest cost per retained news media customer?"

REPLY = (
    "Owned email newsletters deliver the lowest cost per retained subscriber for news publishers, typically well under "
    "paid social, as long as the list is engaged ([reutersinstitute.politics.ox.ac.uk](https://reutersinstitute.politics.ox.ac.uk/"
    "digital-news-report?utm_source=openai)).\n\n"
    "## How the channels compare\n"
    "- **Email newsletters**: the cheapest to keep, with the highest renewal rates ([1](https://www.inma.org/report?utm_source=openai)).\n"
    "- Paid social: cheap to acquire, but churn is highest.\n\n"
    "Sources disagree on search, which depends on the [INMA benchmark](https://www.inma.org/report).")


TABLE = {
    "title": "Cost per retained subscriber by channel",
    "summary": "Email newsletters cost the least per retained subscriber, about $18 a year [1].",
    "findings": ["Email keeps 62% of subscribers after a year [1].", "Paid social costs $95 per retained subscriber [2]."],
    "columns": [{"name": "channel", "label": "Channel", "kind": "text"},
                {"name": "cost_per_retained", "label": "Cost per retained subscriber", "kind": "currency",
                 "unit": "USD per year"},
                {"name": "retention_12m", "label": "12-month retention", "kind": "percent"},
                {"name": "source", "label": "Source", "kind": "text"}],
    "rows": [["Email newsletter", "$18", 62, "1"], ["Paid social", 95, "21.5%", "2"], ["Search", "40-50", None, "1, 2"]],
    "sources": [{"n": 1, "title": "Digital News Report 2026", "url": "https://reutersinstitute.politics.ox.ac.uk/digital-news-report"},
                {"n": 2, "title": "INMA subscription benchmarks", "url": "https://www.inma.org/report?utm_source=x"}],
}


def _completion(text: str = REPLY, annotations: list | None = None) -> dict:
    ann = annotations if annotations is not None else [
        {"type": "url_citation", "url_citation": {
            "url": "https://reutersinstitute.politics.ox.ac.uk/digital-news-report?utm_source=openai",
            "title": "Digital News Report 2026", "content": "Newsletters remain the most loyal channel."}}]
    return {"choices": [{"message": {"content": text, "annotations": ann}, "finish_reason": "stop"}],
            "model": "test/model", "provider": "Stub",
            "usage": {"prompt_tokens": 900, "completion_tokens": 300, "cost": 0.004,
                      "server_tool_use": {"web_search_requests": 2}}}


# -- reading the reply (pure) ---------------------------------------------------------------------------------------

@pytest.mark.parametrize("text,yes", [
    ("What is the market size for B2B analytics software in Europe?", True),
    ("Research the competitive landscape for meal kits", True),
    ("Research on the web: " + ASKED, True),
    ("What are industry benchmarks for SaaS churn?", True),
    ("Who are our main competitors in Canada?", True),
    ("What was revenue last quarter?", False),
    ("Why did operating margin decline?", False),
    ("Search for revenue by region", True),
])
def test_explicit_outside_research_is_recognised(text, yes):
    assert W.asks(text) is yes


def test_sources_come_from_annotations_and_links_without_tracking_and_become_numbers():
    raw = _completion()
    sources = W.sources_of(raw, REPLY)
    assert [s["url"] for s in sources] == ["https://reutersinstitute.politics.ox.ac.uk/digital-news-report",
                                           "https://www.inma.org/report"]
    assert sources[0]["title"] == "Digital News Report 2026" and sources[1]["domain"] == "inma.org"
    text = W._numbered_text(REPLY, sources)
    assert "utm_source" not in text and "](" not in text and "**" not in text
    assert "engaged [1]." in text and "INMA benchmark [2]" in text
    lead, blocks = W.blocks(text)
    assert lead.startswith("Owned email newsletters") and lead.endswith("[1].")
    assert blocks[0]["kind"] == "bullets" and blocks[0]["heading"] == "How the channels compare"
    assert blocks[0]["items"][0].startswith("Email newsletters: the cheapest")
    assert blocks[1] == {"kind": "text", "text": "Sources disagree on search, which depends on the INMA benchmark [2]."}


# -- through the analyst, on OpenRouter -----------------------------------------------------------------------------

@pytest.fixture
def on_openrouter(tmp_path, monkeypatch):
    from lyst import demo
    from lyst.app import Lyst
    from lyst.config import load_settings
    from lyst.llm import LLMClient

    monkeypatch.setenv("LYST_MASTER_KEY", "cd" * 32)
    monkeypatch.setenv("LYST_OPENROUTER_API_KEY", "sk-or-test")
    monkeypatch.setenv("LYST_LLM_TIER", "economy")
    bodies: list[dict] = []
    replies = {"classify": {"metrics": [], "phrase": "", "intent": "research"}, "research": _completion(),
               "data": _completion("```json\n" + json.dumps(TABLE) + "\n```", annotations=[])}

    def handler(request: httpx.Request):
        body = json.loads(request.content)
        bodies.append(body)
        if body.get("tools") and "Collect the figures" in body["messages"][0]["content"]:
            r = replies["data"]
            return r if isinstance(r, httpx.Response) else httpx.Response(200, json=r)
        if body.get("tools"):
            r = replies["research"]
            return r if isinstance(r, httpx.Response) else httpx.Response(200, json=r)
        text = json.dumps(replies["classify"]) if body.get("response_format") else "ok"
        return httpx.Response(200, json={"choices": [{"message": {"content": text}}], "usage": {}})

    app = Lyst.build(load_settings(tmp_path / "h"))
    app.services.llm = LLMClient(app.settings.llm, app.stores, transport=httpx.MockTransport(handler),
                                 credentials=app.credentials)
    app.needs.llm = app.services.llm
    owner = app.guard.create_user("o@x.test", "O")
    demo.seed(app, owner)
    try:
        yield app, owner, bodies, replies
    finally:
        app.close()


def test_a_market_question_is_researched_on_the_web_with_its_sources(on_openrouter):
    app, owner, bodies, _ = on_openrouter
    t = ask(app, owner, ASKED)
    r = t["result"]
    assert r["status"] == "complete" and r["mode"] == "research"
    assert r["answer"].startswith("Owned email newsletters") and "](" not in r["answer"]
    assert r["evidence"][0].startswith("[1] Digital News Report 2026")
    assert r["supporting"]["web_sources"][1]["url"] == "https://www.inma.org/report"
    assert r["supporting"]["web_searches"] == 2
    assert r["confidence"]["level"] == "web research" and r["confidence"]["checks"][0]["passed"]
    assert any("not from your workspace's data" in a for a in r["supporting"]["assumptions"])
    # the web search tool went with the question, and nothing from the workspace's data did
    sent = next(b for b in bodies if b.get("tools"))
    assert sent["tools"] == [{"type": "openrouter:web_search",
                              "parameters": {"max_results": 5, "max_total_results": 20}}]
    assert ASKED in json.dumps(sent) and "2024-01-01" not in json.dumps(sent)
    caps = [s["capability"] for s in app.runtime.trace(owner, t["id"])["steps"]]
    assert "web_research" in caps and "metric_value" not in caps
    rows = app.stores.control.query("SELECT workload, purpose, outcome FROM llm_calls WHERE workload = 'research'")
    assert rows == [{"workload": "research", "purpose": "research", "outcome": "ok"}]


def test_an_answer_that_cites_nothing_says_so(on_openrouter):
    app, owner, _, replies = on_openrouter
    replies["research"] = _completion("Email is usually cheapest to keep.", annotations=[])
    r = ask(app, owner, "What is the market size for news subscriptions in Canada?")["result"]
    assert r["mode"] == "research" and not r["evidence"]
    assert not r["confidence"]["checks"][0]["passed"] and "cited no page" in r["confidence"]["checks"][0]["detail"]
    assert r["actions"] and "without citing" in r["actions"][0]


def test_a_failed_search_is_said_plainly(on_openrouter):
    app, owner, _, replies = on_openrouter
    replies["research"] = httpx.Response(400, json={"error": {"message": "bad"}})
    r = ask(app, owner, ASKED)["result"]
    assert r["status"] == "unverified" and r["answer"].startswith("Lyst could not research this on the web")


def test_own_figures_still_go_to_the_governed_metrics(on_openrouter):
    app, owner, bodies, replies = on_openrouter
    replies["classify"] = {"metrics": ["revenue"], "phrase": "revenue", "intent": "value"}
    r = ask(app, owner, "What was revenue last quarter?")["result"]
    assert r.get("mode") != "research" and not any(b.get("tools") for b in bodies)


def test_web_research_can_be_turned_off(on_openrouter, monkeypatch):
    app, owner, bodies, _ = on_openrouter
    monkeypatch.setenv("LYST_WEB_RESEARCH", "0")
    r = ask(app, owner, ASKED)["result"]
    assert r.get("mode") != "research" and not any(b.get("tools") for b in bodies)


def test_no_metric_offers_web_research_in_needs_you(on_openrouter):
    app, owner, _, replies = on_openrouter
    replies["classify"] = {"metrics": [], "phrase": "", "intent": "value"}  # the model did not see it as research
    t = ask(app, owner, "What was EBITDA last quarter?")
    v = app.needs.view(owner, t["id"])
    first = v["choices"][0]
    assert first["id"] == "research" and first["question"] == "Research on the web: What was EBITDA last quarter?"
    out = app.needs.resolve(owner, t["id"], choice="research")
    app.runtime.drain()
    assert app.runtime.get(owner, out["task_id"])["result"]["mode"] == "research"


def test_a_model_without_tool_support_moves_to_the_next_model():
    from lyst.llm.gateway import Gateway

    seen = []

    def handler(request: httpx.Request):
        body = json.loads(request.content)
        seen.append(body["model"])
        if body["model"] == "a/no-tools":
            return httpx.Response(404, json={"error": {"message": "No endpoints found that support tool use"}})
        return httpx.Response(200, json=_completion())

    gw = Gateway(provider="openrouter", base_url="https://openrouter.test/api/v1", api_key="k",
                 http=httpx.Client(transport=httpx.MockTransport(handler)), sleep=lambda s: None)
    r = gw.complete([{"role": "user", "content": "q"}], models=["a/no-tools", "b/tools"], workload="research",
                    extra={"tools": [{"type": "openrouter:web_search"}]})
    assert seen == ["a/no-tools", "b/tools"] and r.raw["choices"][0]["message"]["annotations"]


@pytest.mark.parametrize("text,yes", [
    ("Can you put this data into a graphically presentation format?", True),
    ("Retrieve the data from the sources you found, then save the data and create a report with the graphs", True),
    ("Chart this", True),
    ("Make a dashboard of revenue by region for the board and send it to the whole leadership team next week", False),
    ("What about magazines?", False),
])
def test_follow_ups_that_ask_for_the_data_are_recognised(text, yes):
    assert W.follows_up(text) is yes


def test_a_table_is_checked_and_its_figures_read_as_numbers():
    cols, rows = W.table_of(json.loads(json.dumps(TABLE)))
    assert [c["kind"] for c in cols] == ["text", "currency", "percent", "text"]
    assert rows[0] == ["Email newsletter", 18.0, 0.62, "1"]
    assert rows[1][2] == pytest.approx(0.215) and rows[2][1] == 45.0 and rows[2][2] is None
    assert W.table_of({"columns": [{"name": "a"}, {"name": "b"}], "rows": [["x", "y"]]}) is None  # nothing to chart


@pytest.mark.parametrize("follow_up", [
    "Can you put this data into a graphically presentation format?",
    "Retrieve the data from the sources you found, then save the data and create a report with the graphs",
])
def test_a_follow_up_collects_the_figures_saves_them_and_charts_them(on_openrouter, follow_up):
    app, owner, bodies, _ = on_openrouter
    first = ask(app, owner, ASKED)
    assert first["result"]["mode"] == "research" and "Chart this data" in first["result"]["actions"][0]
    t = ask(app, owner, follow_up)
    r = t["result"]
    assert r["status"] == "complete" and r["mode"] == "research"
    assert r["answer"].startswith("Email newsletters cost the least")
    assert [c["title"] for c in r["charts"]] == ["Cost per retained subscriber by channel (USD per year)",
                                                 "12-month retention by channel"]
    assert r["charts"][0]["x"] == ["Email newsletter", "Search", "Paid social"] and r["charts"][1]["format"] == "percent"
    assert r["tables"][0]["rows"][0] == ["Email newsletter", 18.0, 0.62, "1"]
    # the sources carried forward, numbered as before, tracking removed
    assert r["supporting"]["web_sources"][1]["url"] == "https://www.inma.org/report"
    assert len(r["supporting"]["web_sources"]) == 2
    # saved as a dataset anyone with access can chart or ask about again, each row with its source's address
    name = r["supporting"]["research_data"]["dataset"]
    assert name == "web_cost_per_retained_subscriber_by_channel"
    rows = app.data.query(owner, "northwind", f'SELECT channel, retention_12m, source_url FROM "{name}" ORDER BY 1').rows
    assert list(rows[0]) == ["Email newsletter", 0.62, "https://reutersinstitute.politics.ox.ac.uk/digital-news-report"]
    # the earlier answer and its sources went to the model, with the request
    sent = [b for b in bodies if b.get("tools")][-1]
    assert "reutersinstitute" in sent["messages"][1]["content"] and follow_up[:20] in sent["messages"][1]["content"]
    caps = [s["capability"] for s in app.runtime.trace(owner, t["id"])["steps"]]
    assert "research_data" in caps


def test_a_follow_up_with_no_figures_says_so(on_openrouter):
    app, owner, _, replies = on_openrouter
    ask(app, owner, ASKED)
    replies["data"] = _completion("I could not find figures.", annotations=[])
    r = ask(app, owner, "Chart this data")["result"]
    assert r["status"] == "unverified" and r["answer"].startswith("Lyst could not collect the figures")


def test_chart_requests_without_an_earlier_research_answer_are_unchanged(on_openrouter):
    app, owner, bodies, _ = on_openrouter
    r = ask(app, owner, "Can you put this data into a graphically presentation format?")["result"]
    assert r.get("mode") != "research" or not r.get("charts")
    assert not any("Collect the figures" in b["messages"][0]["content"] for b in bodies if b.get("tools"))


def test_a_chart_request_that_names_a_dataset_reads_that_dataset(on_openrouter):
    app, owner, _, _ = on_openrouter
    ask(app, owner, ASKED)
    r = ask(app, owner, "Chart the support staffing dataset")["result"]
    assert r.get("mode") != "research"


def test_the_saved_figures_can_be_asked_about_like_any_data(on_openrouter):
    app, owner, _, replies = on_openrouter
    ask(app, owner, ASKED)
    ask(app, owner, "Chart this data and make a report")
    replies["classify"] = {"metrics": [], "phrase": "", "intent": "conversation"}
    r = ask(app, owner, "Tell me about the cost per retained subscriber by channel data")["result"]
    assert r["mode"] == "explore", r.get("answer")
    assert "web_cost_per_retained_subscriber_by_channel" in json.dumps(r["supporting"], default=str)
