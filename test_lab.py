import contextlib
import io
import unittest
from lab import Attempt, demo, evaluate, p95, reconnect, serve


class LabTests(unittest.TestCase):
    def test_replay_scoped_to_conversation(self):
        rows = [("a", "x", 1), ("a", "x", 1), ("b", "x", 1)]
        self.assertEqual(reconnect(rows, dedup=True), {"a": 1, "b": 1})

    def test_deadline_rejects_before_dispatch(self):
        actions = [Attempt(600, 100, False), Attempt(101, 100, True)]
        self.assertEqual(serve(actions, deadline_ms=700, budget_micros=400),
                         ("deadline", 600, 100, 1))

    def test_cost_gate_rejects_before_dispatch(self):
        actions = [Attempt(100, 150, False), Attempt(100, 100, True)]
        self.assertEqual(serve(actions, deadline_ms=700, budget_micros=249),
                         ("budget", 100, 150, 1))
        self.assertEqual(serve(actions, deadline_ms=200, budget_micros=250),
                         ("ok", 200, 250, 2))

    def test_p95_is_nearest_rank(self):
        self.assertEqual(p95(list(range(1, 21))), 19)

    def test_flat_aggregate_hides_slice_loss(self):
        base = {1: ("common", False), 2: ("rare", True)}
        new = {1: ("common", True), 2: ("rare", False)}
        self.assertEqual(evaluate(base, new), (False, 1, 1, ["rare"]))

    def test_gate_rejects_missing_cases_or_moved_slices(self):
        with self.assertRaises(ValueError):
            evaluate({1: ("a", True)}, {})
        with self.assertRaises(ValueError):
            evaluate({1: ("a", True)}, {1: ("b", True)})

    def test_expected_cli_output(self):
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            demo()
        self.assertEqual(buf.getvalue().splitlines(), [
            "reconnect: naive 3 effects -> idempotent 2 effects",
            "budget: p95 370 -> 320 ms; ok 18/20; deadline blocks 1; spend blocks 1",
            "evals: 8/10 -> 8/10 aggregate; HOLD (degraded-input)",
        ])


if __name__ == "__main__":
    unittest.main()
