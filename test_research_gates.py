"""Offline counterfactual. Supply a saved pre-gate JSON via SWARM_PREGATE."""
import json
import os
from pathlib import Path
import unittest

import landscape
import missions


def evaluate(data):
    separation = data["P1_log_rank_sep_increment"]
    alignment = data["P2_tcos_noninferiority"]
    return (
        not separation["inconclusive"] and separation["lo"] is not None and separation["lo"] > 0,
        not alignment["inconclusive"] and alignment["lo"] is not None and alignment["lo"] > -0.02,
        data["P3_distinct_rows"] >= 89,
    )


class ResearchGates(unittest.TestCase):
    def test_proxy_gain_does_not_rescue_failed_gate(self):
        path = os.getenv("SWARM_PREGATE")
        data = json.loads(Path(path).read_text()) if path else {
            "P1_log_rank_sep_increment": {"inconclusive": False, "lo": 0.01},
            "P2_tcos_noninferiority": {"inconclusive": False, "lo": -0.04},
            "P3_distinct_rows": 50,
        }
        checks = evaluate(data)
        self.assertEqual(checks, (True, False, False))
        if path:
            self.assertEqual(checks, tuple(data[f"P{i}_pass"] for i in range(1, 4)))
            self.assertEqual(all(checks), data["STAGE1_PASS"])

        item = dict(state="proposed", prediction="All three gates pass")
        policy = dict(portfolio={"candidate": item, "baseline": dict(state="proposed")})
        gate = dict(idea="candidate", rival="baseline", purpose="falsify",
                    event="All three gates pass", p=65, q=55, cost=1,
                    protocol="Check separation, alignment and diversity before judging")
        judging = dict(gate, cost=5, p=95, q=5, event="Candidate wins blind comparison",
                       protocol="Run blind judging")
        self.assertEqual(landscape.select(policy["portfolio"], [judging, gate]), gate)

        # Simulate an informed reviewer. Swarm does not infer a verdict from raw metrics.
        review = dict(decision="supported" if all(checks) else "kill",
                      headline=item["prediction"], prior="deterministic retrieval",
                      contribution="separation alone improved", evidence=str(checks),
                      resolution="experiment", next="drop", revisit="new mechanism")
        record = missions.assess(json.dumps(review), item, design=False)
        landscape.learn(policy, dict(record, idea="candidate"))
        self.assertEqual(record["decision"], "kill")
        self.assertFalse(policy.get("archive"))
        self.assertNotIn("revision", item)

    def test_thresholds(self):
        data = dict(P1_log_rank_sep_increment=dict(lo=0.01, inconclusive=False),
                    P2_tcos_noninferiority=dict(lo=-0.019, inconclusive=False),
                    P3_distinct_rows=89)
        self.assertTrue(all(evaluate(data)))
        data["P2_tcos_noninferiority"]["lo"] = -0.02
        self.assertFalse(all(evaluate(data)))
