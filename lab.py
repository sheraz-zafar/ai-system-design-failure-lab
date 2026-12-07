"""Three deterministic, offline reliability drills. Python 3.9+."""
from collections import Counter
from dataclasses import dataclass
from math import ceil


def reconnect(events, *, dedup):
    """Reduce synthetic replays; identifiers are scoped to a conversation."""
    seen, effects = set(), Counter()
    for conversation, event_id, amount in events:
        key = (conversation, event_id)
        if not dedup or key not in seen:
            effects[conversation] += amount
            seen.add(key)
    return dict(effects)


@dataclass(frozen=True)
class Attempt:
    latency_ms: int
    cost_micros: int  # USD millionths; integers avoid rounding at the gate.
    succeeds: bool


def serve(attempts, *, deadline_ms, budget_micros):
    """Admission with known synthetic reservations; reject before dispatch."""
    latency = spend = calls = 0
    for step in attempts:
        if latency + step.latency_ms > deadline_ms:
            return "deadline", latency, spend, calls
        if spend + step.cost_micros > budget_micros:
            return "budget", latency, spend, calls
        latency += step.latency_ms
        spend += step.cost_micros
        calls += 1
        if step.succeeds:
            return "ok", latency, spend, calls
    return "failed", latency, spend, calls


def evaluate(baseline, candidate, *, allowed_overall_drop=0, allowed_slice_drop=0):
    """Gate on aggregate and worst supported slice; rows share stable IDs."""
    if not baseline or baseline.keys() != candidate.keys():
        raise ValueError("baseline and candidate must cover the same nonempty IDs")
    baseline_by_slice, candidate_by_slice, size = Counter(), Counter(), Counter()
    for case, (group, passed) in baseline.items():
        other_group, other_passed = candidate[case]
        if group != other_group:
            raise ValueError(f"slice changed for {case}")
        size[group] += 1
        baseline_by_slice[group] += int(passed)
        candidate_by_slice[group] += int(other_passed)
    before, after = sum(baseline_by_slice.values()), sum(candidate_by_slice.values())
    # To avoid rounding, compare integer products (drops are percentage points).
    groups = sorted(g for g, n in size.items()
                    if 100 * (baseline_by_slice[g] - candidate_by_slice[g]) >
                    n * allowed_slice_drop)
    overall = 100 * (before - after) <= len(baseline) * allowed_overall_drop
    return overall and not groups, before, after, groups


def p95(values):
    """Nearest-rank percentile, not an interpolation."""
    if not values:
        raise ValueError("need at least one observation")
    return sorted(values)[ceil(0.95 * len(values)) - 1]


def demo():
    events = [("a", "e1", 1), ("a", "e1", 1), ("b", "e1", 1)]
    print(f"reconnect: naive {sum(reconnect(events, dedup=False).values())} effects"
          f" -> idempotent {sum(reconnect(events, dedup=True).values())} effects")
    paths = [[Attempt(320, 1100, True)] for _ in range(18)] + [
        [Attempt(450, 1300, False), Attempt(400, 1200, True)],
        [Attempt(250, 1700, False), Attempt(120, 900, True)],
    ]
    naive = [serve(path, deadline_ms=10_000, budget_micros=10_000) for path in paths]
    guarded = [serve(path, deadline_ms=700, budget_micros=2200) for path in paths]
    stopped = Counter(outcome for outcome, *_ in guarded)
    print(f"budget: p95 {p95([r[1] for r in naive])} -> "
          f"{p95([r[1] for r in guarded])} ms; ok {stopped['ok']}/20; "
          f"deadline blocks {stopped['deadline']}; spend blocks {stopped['budget']}")
    baseline = {f"s{i}": ("standard", i < 6) for i in range(8)}
    baseline.update({f"d{i}": ("degraded-input", True) for i in range(2)})
    candidate = {f"s{i}": ("standard", True) for i in range(8)}
    candidate.update({f"d{i}": ("degraded-input", False) for i in range(2)})
    ok, before, after, slices = evaluate(baseline, candidate)
    print(f"evals: {before}/10 -> {after}/10 aggregate; "
          f"{'SHIP' if ok else 'HOLD'} ({', '.join(slices)})")


if __name__ == "__main__":
    demo()
