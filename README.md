# AI System Design Failure Lab

Three interview drills where the happy path passes and the real design decision only shows up when you break it. Run them locally in a minute. No API key, dependency install, or real user data.

```sh
python3 lab.py
python3 -m unittest -v
```

Expected output:

```text
reconnect: naive 3 effects -> idempotent 2 effects
budget: p95 370 -> 320 ms; ok 18/20; deadline blocks 1; spend blocks 1
evals: 8/10 -> 8/10 aggregate; HOLD (degraded-input)
```

## 1. Reconnect: an ACK gets lost after commit

```text
Client ── event(id, conversation) ──▶ Router ──▶ transactional receipt + effect
       ◀──────────── ACK ────────────┘              ▲
Client ── replay after lost ACK ────────────────────┘
```

**Interview prompt:** A user sees a duplicate action after reconnect, but logs show only one request on the current socket. Explain what happened and where you'd enforce the invariant.

**Try:** Remove the conversation from the dedup key. The duplicate disappears, but a valid event in a second conversation is now lost. Add a test for that counterexample.

**What to listen for:** The same event ID survives reconnect, with scoping across conversations. The receiver commits dedup and effect atomically before ACK, or uses an outbox with an idempotent consumer for another system. Acknowledge the tradeoff between retention and replay horizon; in-memory state is not enough across restarts. Measure duplicates prevented and expired/out-of-window replays.

## 2. Fallback: faster p95, fewer answers

```text
Incoming request → remaining time + spend reservation → dispatch or stop
                         ▲                                │
                         └──── failed attempt + usage ────┘
```

**Interview prompt:** A fallback makes more calls succeed, but it pushes some requests beyond deadline and spend caps. What admission rule would you use, and which metrics would stop you from gaming it?

**Try:** Raise only one budget. One stop disappears, but not the other. Compare completion rate, p95 time-to-result including stops, and actual spend; completed-only latency can hide lost requests. With 20 samples, this nearest-rank p95 also hides the worst observation.

**What to listen for:** Reserve time and money before each retry, cancel late work when supported, and track success, fallbacks, and errors by reason. Real retries need conservative estimates, provider timeouts and reconciliation of billed usage. Under load, make a cheap fallback or an explicit degraded response a product decision, not an invisible error.

## 3. Regression: same average, failed slice

```text
Frozen case IDs → baseline results ─┐
             └─→ candidate results ─┴─▶ aggregate + slice gates → ship / hold
```

**Interview prompt:** Both builds score 80%. Why might you refuse to ship? How would you keep two unusual cases from making an unstable production decision?

**Try:** Add a case to just one run. The gate rejects the comparison instead of pretending missing cases passed. Then design a minimum sample size and a human review path for small but important cohorts.

**What to listen for:** Use matched fixtures with denominators, keep critical slices visible, and distinguish a small-sample alert from a high-confidence regression. Pair hold/review/rollback rules with shadow or canary observations. Keep fixtures synthetic or safely de-identified.

### Scope

This is a teaching simulation, not a transport implementation, load test, billing system, or production evaluation framework. Its contrast with broad resources like the [System Design Primer](https://github.com/donnemartin/system-design-primer) and the [AI System Design Guide](https://github.com/ombharatiya/ai-system-design-guide) is narrow and practical: three runnable counterexamples you can edit while you explain the tradeoffs.

MIT licensed. Python 3.9+.
