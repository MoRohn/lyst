# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (C) 2026 Rohn Springfield
"""The model gateway: every model call Lyst makes goes through ``Gateway.complete``.

A Python port of Acumane's AcuRout (Acumane's ACUROUT.md and ``packages/agent-core/src/ai-gateway``):

* **Admission.** A call takes a lease before its request starts: total calls in flight under the
  upstream limit, the pool under its limit, background never inside the interactive reserve, the
  tenant (workspace) under its per-pool limit, and estimated tokens in flight under the global and
  per-tenant token limits. Lyst has one engine process, so the count lives in memory, as Acumane's
  does without a database. Waiters queue per pool with a bound and a deadline; past it an
  interactive call is refused as busy and a background call is deferred.
* **Adaptive concurrency.** Each (model, pool) route has a live limit under the pool ceiling: it
  starts at half, grows by one after as many healthy calls as its limit, halves on a 429, 5xx,
  timeout or network failure (at most once every 5 s), and a Retry-After pauses the route (up to
  60 s) while other models keep running.
* **Retries.** Capped exponential backoff with full jitter (250 ms doubling to 4 s) or the
  provider's Retry-After. 429 and 5xx retry up to 3 tries, then the next model in the tier; a
  Retry-After over 10 s moves straight to the next model. 402 is read by
  ``error.metadata.limit_source``: the in-flight budget waits and retries once; a call too big for
  the budget is not retried; exhausted credit is not retried or moved, since every model draws on it.
* **Routing.** Per workload: OpenRouter performance thresholds (not ``sort``) and a default output
  limit, usage accounting on, response healing for non-streamed JSON, Lyst's referer and title.

Differences from Acumane, on purpose: waiters are served first-come rather than round-robin by
tenant (the per-tenant limit still caps any one workspace), and limits are per process.
"""

from __future__ import annotations

import json
import math
import random
import threading
import time
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

import httpx

from .policy import DEFAULT_POOL, INTERACTIVE_LATENCY, WORKLOAD_ROUTING, AdmissionLimits, admission_limits

OPENROUTER_URL = "https://openrouter.ai/api/v1"
OPENROUTER_SITE = "https://github.com/MoRohn/lyst"
OPENROUTER_TITLE = "Lyst"


class GatewayError(RuntimeError):
    outcome = "error"


class Busy(GatewayError):
    """An interactive call could not get a lease before its deadline."""

    outcome = "busy"

    def __init__(self, retry_after: float, reason: str):
        super().__init__(f"Lyst's model capacity is busy right now ({reason}). Try again in {retry_after:.0f} seconds.")
        self.retry_after = retry_after


class Deferred(GatewayError):
    """A background call could not get a lease; the task step should run on a later tick."""

    outcome = "deferred"


class CreditsExhausted(GatewayError):
    outcome = "credits"


class CallTooLarge(GatewayError):
    outcome = "credits"


class RequestRejected(GatewayError):
    """A 4xx other than 429/402: the request's own fault. Not retried, moves no limit."""


class Exhausted(GatewayError):
    """Every model and retry failed."""


@dataclass
class CallResult:
    text: str
    model: str
    provider: str | None
    input_tokens: int | None
    output_tokens: int | None
    cost_usd: float | None
    attempts: int
    queue_ms: int
    latency_ms: int
    raw: dict[str, Any]


@dataclass
class CallRecord:
    """One upstream request, for llm_calls."""

    model: str
    pool: str
    workload: str
    tenant: str
    status: int | None
    outcome: str
    queue_ms: int
    latency_ms: int
    attempt: int
    provider: str | None = None
    input_tokens: int | None = None
    output_tokens: int | None = None
    cost_usd: float | None = None


# --------------------------------------------------------------------------- adaptive routes


@dataclass
class Route:
    ceiling: int
    limit: int
    inflight: int = 0
    healthy: int = 0
    last_cut: float = 0.0
    paused_until: float = 0.0

    def ok(self, now: float) -> None:
        self.healthy += 1
        if self.healthy >= self.limit and self.limit < self.ceiling:
            self.limit += 1
            self.healthy = 0

    def backoff(self, now: float) -> None:
        self.healthy = 0
        if now - self.last_cut >= 5:
            self.limit = max(1, self.limit // 2)
            self.last_cut = now

    def pause(self, now: float, seconds: float) -> None:
        self.paused_until = max(self.paused_until, now + min(seconds, 60))


# ----------------------------------------------------------------------------- admission


@dataclass
class Lease:
    pool: str
    tenant: str
    tokens: int
    route: tuple[str, str]
    queue_ms: int


@dataclass
class _Counts:
    total: int = 0
    pool: dict[str, int] = field(default_factory=lambda: {"interactive": 0, "background": 0})
    tenant_pool: dict[tuple[str, str], int] = field(default_factory=dict)
    tokens: int = 0
    tenant_tokens: dict[str, int] = field(default_factory=dict)


class Admission:
    def __init__(self, limits: AdmissionLimits, clock: Callable[[], float] = time.monotonic):
        self.limits = limits
        self.clock = clock
        self.counts = _Counts()
        self.routes: dict[tuple[str, str], Route] = {}
        self.waiting = {"interactive": 0, "background": 0}
        self.refusals: dict[str, int] = {}
        self._cv = threading.Condition()

    def route(self, model: str, pool: str) -> Route:
        key = (model, pool)
        if key not in self.routes:
            ceiling = self.limits.pools[pool].max_inflight
            self.routes[key] = Route(ceiling=ceiling, limit=max(1, math.ceil(ceiling / 2)))
        return self.routes[key]

    def _refusal(self, pool: str, tenant: str, tokens: int, route: Route, now: float) -> str | None:
        lim, c = self.limits, self.counts
        p = lim.pools[pool]
        if c.total >= lim.max_inflight:
            return "upstream"
        if pool == "background" and c.total >= lim.max_inflight - lim.interactive_reserve:
            return "reserve"
        if c.pool[pool] >= p.max_inflight:
            return "pool"
        if c.tenant_pool.get((tenant, pool), 0) >= p.per_tenant:
            return "tenant"
        # A call larger than a token limit on its own is let through when nothing else is running.
        if c.tokens + tokens > lim.max_tokens and c.total > 0:
            return "tokens"
        if c.tenant_tokens.get(tenant, 0) + tokens > lim.per_tenant_tokens and c.tenant_tokens.get(tenant, 0) > 0:
            return "tenant_tokens"
        if route.paused_until > now or route.inflight >= route.limit:
            return "route"
        return None

    def acquire(self, pool: str, tenant: str, tokens: int, model: str) -> Lease:
        p = self.limits.pools[pool]
        start = self.clock()
        deadline = start + p.max_wait_s
        with self._cv:
            route = self.route(model, pool)
            reason = self._refusal(pool, tenant, tokens, route, start)
            if reason and self.waiting[pool] >= p.max_queue:
                self.refusals["queue_full"] = self.refusals.get("queue_full", 0) + 1
                raise (Busy(2, "queue full") if pool == "interactive" else Deferred("queue full"))
            self.waiting[pool] += 1
            try:
                while reason:
                    remaining = deadline - self.clock()
                    if remaining <= 0:
                        self.refusals[reason] = self.refusals.get(reason, 0) + 1
                        if pool == "interactive":
                            raise Busy(max(1.0, route.paused_until - self.clock()), reason)
                        raise Deferred(reason)
                    self._cv.wait(timeout=min(remaining, 0.25))
                    reason = self._refusal(pool, tenant, tokens, route, self.clock())
            finally:
                self.waiting[pool] -= 1
            c = self.counts
            c.total += 1
            c.pool[pool] += 1
            c.tenant_pool[(tenant, pool)] = c.tenant_pool.get((tenant, pool), 0) + 1
            c.tokens += tokens
            c.tenant_tokens[tenant] = c.tenant_tokens.get(tenant, 0) + tokens
            route.inflight += 1
        return Lease(pool, tenant, tokens, (model, pool), int((self.clock() - start) * 1000))

    def release(self, lease: Lease, outcome: str, retry_after: float | None = None) -> None:
        with self._cv:
            c = self.counts
            c.total -= 1
            c.pool[lease.pool] -= 1
            c.tenant_pool[(lease.tenant, lease.pool)] -= 1
            c.tokens -= lease.tokens
            c.tenant_tokens[lease.tenant] -= lease.tokens
            route = self.routes[lease.route]
            route.inflight -= 1
            now = self.clock()
            if outcome == "ok":
                route.ok(now)
            elif outcome in ("throttled", "timeout", "upstream_error", "network"):
                route.backoff(now)
            if retry_after:
                route.pause(now, retry_after)
            self._cv.notify_all()

    def snapshot(self) -> dict[str, Any]:
        with self._cv:
            return {"inflight": self.counts.total, "pools": dict(self.counts.pool), "waiting": dict(self.waiting),
                    "tokens": self.counts.tokens, "refusals": dict(self.refusals),
                    "routes": {f"{m}|{p}": {"limit": r.limit, "inflight": r.inflight,
                                            "paused_s": max(0.0, round(r.paused_until - self.clock(), 1))}
                               for (m, p), r in self.routes.items()}}


# ------------------------------------------------------------------------------- the gateway


def read_stream(lines, on_delta: Callable[[str | None], None]) -> dict[str, Any]:
    """Assemble a streamed chat completion (Server-Sent Events of ``chat.completion.chunk``) while passing each piece of
    answer text to ``on_delta``. Comment lines (OpenRouter's ``: OPENROUTER PROCESSING``) and reasoning are skipped;
    usage, the model, the provider and the finish reason are taken from whichever chunk carries them. A stream that
    ends without ``[DONE]`` or a finish reason was cut: ``ValueError``."""
    text: list[str] = []
    out: dict[str, Any] = {"choices": [{"message": {"content": ""}, "finish_reason": None}]}
    done = False
    for line in lines:
        if not line or line.startswith(":") or not line.startswith("data:"):
            continue
        payload = line[5:].strip()
        if payload == "[DONE]":
            done = True
            break
        chunk = json.loads(payload)
        if chunk.get("error"):
            out["error"] = chunk["error"]
            done = True
            break
        for k in ("model", "provider", "usage"):
            if chunk.get(k):
                out[k] = chunk[k]
        for choice in chunk.get("choices") or []:
            piece = (choice.get("delta") or {}).get("content")
            if piece:
                text.append(piece)
                on_delta(piece)
            if choice.get("finish_reason"):
                out["choices"][0]["finish_reason"] = choice["finish_reason"]
    if not done and out["choices"][0]["finish_reason"] is None:
        raise ValueError("the stream ended before the reply did")
    out["choices"][0]["message"]["content"] = "".join(text)
    return out


def retry_delay(attempt: int, retry_after: float | None, rng: random.Random) -> float:
    if retry_after is not None:
        return retry_after
    cap = min(4.0, 0.25 * 2 ** (attempt - 1))
    return rng.uniform(0, cap)


def _retry_after(resp: httpx.Response) -> float | None:
    value = resp.headers.get("retry-after")
    if not value:
        return None
    try:
        return max(0.0, float(value))
    except ValueError:
        return None


def _limit_source(resp: httpx.Response) -> tuple[str | None, str | None]:
    try:
        err = resp.json().get("error", {})
        meta = err.get("metadata") or {}
        return meta.get("limit_source"), meta.get("reason") or err.get("message")
    except (ValueError, AttributeError):
        return None, None


class Gateway:
    MAX_TRIES = 3

    def __init__(self, *, provider: str, base_url: str, api_key: str | None, http: httpx.Client,
                 limits: AdmissionLimits | None = None, sleep: Callable[[float], None] = time.sleep,
                 rng: random.Random | None = None, on_call: Callable[[CallRecord], None] | None = None,
                 timeout_s: float = 60.0):
        self.provider = provider
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key
        self.http = http
        self.admission = Admission(limits or admission_limits())
        self.sleep = sleep
        self.rng = rng or random.Random()  # noqa: S311 - retry jitter, not security
        self.on_call = on_call or (lambda r: None)
        self.timeout_s = timeout_s
        self.reasoning_refused: set[str] = set()  # models whose provider rejected a reasoning setting the catalog listed

    # -- request shaping --------------------------------------------------------------------

    def _body(self, model: str, messages: list[dict], workload: str, *, json_mode: bool, max_tokens: int | None,
              reasoning_effort: str | None, extra: dict | None, pool: str = "interactive",
              reasoning: dict | None = None) -> dict[str, Any]:
        routing = WORKLOAD_ROUTING.get(workload, {})
        if pool == "interactive" and not routing.get("provider"):
            # a person is waiting even on a short classification: prefer fast endpoints, as chat does
            routing = {**routing, "provider": INTERACTIVE_LATENCY}
        body: dict[str, Any] = {"model": model, "messages": messages, "temperature": 0,
                                "max_tokens": max_tokens or routing.get("max_tokens") or 1024}
        if json_mode:
            body["response_format"] = {"type": "json_object"}
        if self.provider == "openrouter":
            body["usage"] = {"include": True}
            if routing.get("provider"):
                body["provider"] = routing["provider"]
            if reasoning_effort:
                body["reasoning"] = {"effort": reasoning_effort}
            elif reasoning and model not in self.reasoning_refused:
                body["reasoning"] = reasoning
            if json_mode:
                body["plugins"] = [{"id": "response-healing"}]
        if extra:
            body.update(extra)
        return body

    def _headers(self, tenant: str = "platform") -> dict[str, str]:
        h = {}
        key = self.api_key(tenant) if callable(self.api_key) else self.api_key
        if key:
            h["Authorization"] = f"Bearer {key}"
        if self.provider == "openrouter":
            h["HTTP-Referer"] = OPENROUTER_SITE
            h["X-Title"] = OPENROUTER_TITLE
        return h

    # -- the call ---------------------------------------------------------------------------

    def complete(self, messages: list[dict], *, models: list[str], workload: str = "chat", tenant: str = "platform",
                 pool: str | None = None, json_mode: bool = False, max_tokens: int | None = None,
                 reasoning_effort: str | None = None, extra: dict | None = None,
                 reasoning_for: Callable[[str, str], dict | None] | None = None,
                 on_delta: Callable[[str | None], None] | None = None, stream_json: bool = False,
                 timeout_s: float | None = None, whole: bool = False) -> CallResult:
        """``reasoning_for(model, workload)`` may lower a model's reasoning for a quick call (``policy.quick_reasoning``).
        If the provider rejects that setting the model is remembered and never sent it again; the call moves to the
        next model, or, on the last (or only, pinned) model, retries it once without the setting.

        ``on_delta`` streams the reply: the request is sent with ``stream: true`` and each piece of answer text is passed
        to it as it arrives (reasoning is never passed on). Admission, retries, the model walk and accounting are the
        same as for a plain call, and the result is the same ``CallResult``. Before a retry or the next model, after
        text was passed on, ``on_delta(None)`` says to discard it. JSON calls are not streamed, unless the caller opts in
        with ``stream_json`` because it checks each piece of the object itself before showing it (``lyst.apps``)."""
        if json_mode and not stream_json:
            on_delta = None
        pool = pool or DEFAULT_POOL.get(workload, "interactive")
        est = sum(len(m.get("content") or "") for m in messages) // 4 + (
            max_tokens or WORKLOAD_ROUTING.get(workload, {}).get("max_tokens") or 1024)
        tries_total = 0
        last_error = "no models to try"
        emitted = [False]  # text was passed on since the caller last discarded
        if on_delta is not None:
            sink = on_delta

            def on_delta(piece: str | None) -> None:
                emitted[0] = piece is not None
                sink(piece)
        for model in models:
            in_flight_budget_retried = False
            length_retried = False
            reasoning = reasoning_for(model, workload) if reasoning_for and not reasoning_effort else None
            attempt = 0
            while attempt < self.MAX_TRIES:
                attempt += 1
                tries_total += 1
                if emitted[0]:  # text from an earlier attempt was passed on: the caller discards it first
                    on_delta(None)
                lease = self.admission.acquire(pool, tenant, est, model)
                start = time.monotonic()
                status, outcome, retry_after, resp, streamed = None, "error", None, None, None
                rec = CallRecord(model, pool, workload, tenant, None, "error", lease.queue_ms, 0, tries_total)
                body = self._body(model, messages, workload, json_mode=json_mode, max_tokens=max_tokens,
                                  reasoning_effort=reasoning_effort, extra=extra, pool=pool, reasoning=reasoning)
                try:
                    if on_delta is None:
                        resp = self.http.post(f"{self.base_url}/chat/completions", headers=self._headers(tenant),
                                              json=body, timeout=timeout_s or self.timeout_s)
                    else:
                        resp, streamed = self._stream(body, tenant, on_delta, timeout_s)
                    status = resp.status_code
                    if streamed is not None and streamed.get("error"):
                        # an error inside a 200 stream (the provider failed mid-reply): retried like a 5xx, or a 429
                        status = 429 if str((streamed["error"] or {}).get("code")) == "429" else 502
                    retry_after = _retry_after(resp)
                    if status == 200:
                        outcome = "ok"
                    elif status == 429:
                        outcome = "throttled"
                    elif status == 402:
                        outcome = "credits"
                    elif status >= 500:
                        outcome = "upstream_error"
                    else:
                        outcome = "rejected"
                except httpx.TimeoutException:
                    outcome = "timeout"
                except (httpx.HTTPError, ValueError):  # ValueError: a stream cut mid-event
                    outcome = "network"
                finally:
                    latency = int((time.monotonic() - start) * 1000)
                    self.admission.release(lease, outcome, retry_after if outcome == "throttled" else None)
                rec.status, rec.outcome, rec.latency_ms = status, outcome, latency
                if outcome == "ok":
                    data = streamed if streamed is not None else resp.json()
                    usage = data.get("usage") or {}
                    rec.provider = data.get("provider")
                    rec.input_tokens = usage.get("prompt_tokens")
                    rec.output_tokens = usage.get("completion_tokens")
                    rec.cost_usd = usage.get("cost")
                    choice = (data.get("choices") or [{}])[0]
                    msg = choice.get("message") or {}
                    content = msg.get("content") or ""
                    # A reasoning model can spend the whole budget before the answer, or stop mid-JSON: one retry with a
                    # larger budget on the same model, recorded as "truncated", rather than a cut-off answer.
                    cut = choice.get("finish_reason") == "length"
                    if cut and not length_retried and (json_mode or whole or not content.strip()):
                        length_retried = True
                        rec.outcome = "truncated"
                        self.on_call(rec)
                        # a call that must come back whole (``whole``: a researched answer) doubles a budget that is
                        # already large, as reasoning models spend thousands of tokens before they write
                        max_tokens = (min(32000, (max_tokens or 1024) * 2) if whole
                                      else min(4096, (max_tokens or 1024) * 3))
                        attempt -= 1
                        continue
                    if cut and whole:
                        # still cut off with the larger budget: a half answer is never shown; the next model tries
                        rec.outcome = "truncated"
                        self.on_call(rec)
                        last_error = f"{model}: the answer was cut off at the token limit"
                        break
                    if not content.strip() and not msg.get("tool_calls"):
                        # a stop with no text (the model spent its answer thinking, or returned nothing): never a reply;
                        # the next model in the walk is tried, and with none left the call fails like any other
                        rec.outcome = "empty"
                        self.on_call(rec)
                        last_error = f"{model}: empty reply"
                        break
                    self.on_call(rec)
                    return CallResult(content, data.get("model") or model, rec.provider,
                                      rec.input_tokens, rec.output_tokens, rec.cost_usd, tries_total,
                                      lease.queue_ms, latency, data)
                self.on_call(rec)
                if outcome == "rejected" and reasoning and model not in self.reasoning_refused and "reasoning" in resp.text.lower():
                    # the provider refused the lower thinking setting the catalog listed: remember it; walking a tier,
                    # go to the next model (it would think at length here), else retry this one without the setting
                    self.reasoning_refused.add(model)
                    if model != models[-1]:
                        last_error = f"{model}: reasoning setting refused"
                        break
                    attempt -= 1
                    continue
                if outcome == "rejected" and status == 404 and (extra or {}).get("tools") and model != models[-1]:
                    # no endpoint of this model takes tools (OpenRouter answers 404): a tool call, such as web
                    # research, goes on to the next model in the tier instead of failing
                    last_error = f"{model}: no endpoint supports the tools asked for"
                    break
                if outcome == "rejected":
                    raise RequestRejected(f"{model} rejected the request ({status})")
                if outcome == "credits":
                    source, reason = _limit_source(resp)
                    if source == "openrouter_in_flight_budget" and not in_flight_budget_retried:
                        in_flight_budget_retried = True
                        self.sleep(retry_after if retry_after is not None else 1.0)
                        attempt -= 1  # the one budget retry does not count against the 3 tries
                        continue
                    if source == "openrouter_credits" and reason and "weight_exceeds_budget" in reason:
                        raise CallTooLarge("this call alone exceeds the key's budget")
                    raise CreditsExhausted("the OpenRouter key is out of credit or over its limit")
                last_error = f"{model}: {outcome}" + (f" ({status})" if status else "")
                if retry_after is not None and retry_after > 10:
                    break  # long pause asked: go to the next model now
                if attempt < self.MAX_TRIES:
                    self.sleep(retry_delay(attempt, retry_after, self.rng))
        raise Exhausted(f"every model failed; last: {last_error}")

    def _stream(self, body: dict[str, Any], tenant: str, on_delta: Callable[[str | None], None],
                timeout_s: float | None = None) -> tuple[httpx.Response, dict[str, Any] | None]:
        """One streamed request. Returns the response and, for a 200, the reply assembled into the shape of a plain
        completion (``choices[0].message.content``, ``finish_reason``, ``usage``, ``model``, ``provider``), so the
        caller treats both alike. A provider error sent inside the stream is returned under ``error``."""
        body = {**body, "stream": True}
        if self.provider != "openrouter":  # OpenAI-compatible servers report usage in the last chunk only on request
            body["stream_options"] = {"include_usage": True}
        with self.http.stream("POST", f"{self.base_url}/chat/completions", headers=self._headers(tenant), json=body,
                              timeout=timeout_s or self.timeout_s) as resp:
            if resp.status_code != 200:
                resp.read()
                return resp, None
            if "text/event-stream" not in resp.headers.get("content-type", ""):
                # a server that ignored ``stream`` and answered with one completion: pass its text on whole
                resp.read()
                data = resp.json()
                content = ((data.get("choices") or [{}])[0].get("message") or {}).get("content")
                if content:
                    on_delta(content)
                return resp, data
            return resp, read_stream(resp.iter_lines(), on_delta)

    def embed(self, texts: list[str], *, model: str, tenant: str = "platform") -> tuple[list[list[float]], CallRecord]:
        """Embeddings through the same admission and accounting (background pool, workload embed)."""
        est = sum(len(t) for t in texts) // 4
        lease = self.admission.acquire("background", tenant, est, model)
        start = time.monotonic()
        rec = CallRecord(model, "background", "embed", tenant, None, "error", lease.queue_ms, 0, 1)
        outcome, retry_after = "error", None
        try:
            resp = self.http.post(f"{self.base_url}/embeddings", headers=self._headers(tenant),
                                  json={"model": model, "input": texts, **({"usage": {"include": True}} if self.provider == "openrouter" else {})},
                                  timeout=self.timeout_s)
            rec.status = resp.status_code
            retry_after = _retry_after(resp)
            if resp.status_code == 200:
                outcome = "ok"
                data = resp.json()
                vectors = [d["embedding"] for d in sorted(data["data"], key=lambda d: d.get("index", 0))]
                usage = data.get("usage") or {}
                rec.input_tokens, rec.cost_usd = usage.get("prompt_tokens") or usage.get("total_tokens"), usage.get("cost")
                return vectors, rec
            outcome = "throttled" if resp.status_code == 429 else ("credits" if resp.status_code == 402 else
                                                                  ("upstream_error" if resp.status_code >= 500 else "rejected"))
            raise RequestRejected(f"embeddings failed ({resp.status_code})") if outcome == "rejected" else \
                Exhausted(f"embeddings failed: {outcome} ({resp.status_code})")
        except httpx.TimeoutException as exc:
            outcome = "timeout"
            raise Exhausted("embeddings timed out") from exc
        except httpx.HTTPError as exc:
            outcome = "network"
            raise Exhausted(f"embeddings network error: {exc}") from exc
        finally:
            rec.outcome, rec.latency_ms = outcome, int((time.monotonic() - start) * 1000)
            self.admission.release(lease, outcome, retry_after if outcome == "throttled" else None)
            self.on_call(rec)

    def key_status(self, tenant: str = "platform") -> dict[str, Any] | None:
        """OpenRouter's view of this key: limit, usage and what remains (GET /api/v1/key)."""
        if self.provider != "openrouter":
            return None
        resp = self.http.get(f"{self.base_url}/key", headers=self._headers(tenant), timeout=10)
        resp.raise_for_status()
        return resp.json().get("data", {})
