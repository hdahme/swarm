import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import app
import engineering
import plans


class CommissionTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.enterContext(patch.object(app, "ROOT", Path(folder.name)))
        self.enterContext(patch.object(app, "LIVE", True))
        app.init()
        self.args = {
            "op": "start",
            "nodes": plans.template(plans.COMMISSION),
            "goal": "Test local parser",
            "src": "raw source packet",
            "target": "local-1",
            "confirmed": True,
            "approve_t3": True,
            "review": {
                "worker": "manual",
                "criteria": "Regression test",
                "files": {},
                "rounds": 1,
                "handoff": True,
            },
        }

    def submit(self, k, text):
        app.api({"op": "submit", "r": self.r, "k": k, "text": text})

    def start(self):
        self.r = app.api(self.args)
        for n in self.args["nodes"]:
            self.submit(
                n["id"], "Approved brief" if n["id"] == "ack" else "research notes"
            )

    def result(self, k, status="ready"):
        return {
            "request_id": f"{self.r}/{k}",
            "status": status,
            "changes": "parser.py",
            "checks": "unittest OK",
            "limitations": "local only",
        }

    def judge(self, i, decision):
        self.submit(
            f"swarm_review_{i}",
            json.dumps({"decision": decision, "evidence": "test case"}),
        )
        self.submit(f"swarm_ack_{i}", "acknowledged")

    def test_round_trip(self):
        self.start()
        for i in range(2):
            r, k, _, worker, payload = app.claim()
            self.assertEqual(worker, "t3")
            self.assertIn("Approved brief", payload[1])
            self.assertNotIn("raw source packet", payload[1])
            self.assertNotIn("research notes", payload[1])
            if i:
                self.assertIn("test case", payload[1])
            with patch("engineering.subprocess.run") as cli:
                cli.return_value.stdout = json.dumps(
                    {
                        "thread": {
                            "threadId": "local-1",
                            "status": "idle",
                            "pendingRequestCount": 0,
                        },
                        "output": self.result(k),
                    }
                )
                result = app.dispatch(r, k, payload)
                self.assertEqual(
                    cli.call_args.args[0][1:5], ["thread", "send", "local-1", "-"]
                )
                with self.assertRaisesRegex(ValueError, "Already dispatched"):
                    app.dispatch(r, k, payload)
            with app.db() as c:
                app.finish(c, r, k, result)
            self.judge(i, "revise")
        state = app.state(r)
        self.assertEqual(state["review"]["status"], "unresolved")
        self.assertEqual(state["controls"]["used"], 2)
        self.assertEqual(state["run"]["state"], "complete")

    def test_busy_and_interrupted(self):
        self.start()
        r, k, _, _, payload = app.claim()
        with patch("engineering.subprocess.run") as cli:
            cli.return_value.stdout = json.dumps(
                {
                    "thread": {
                        "threadId": "local-1",
                        "status": "waiting",
                        "pendingRequestCount": 1,
                    }
                }
            )
            self.assertIsNone(app.dispatch(r, k, payload))
            self.assertEqual(cli.call_count, 1)
        self.assertIsNone(app.claim())
        self.assertEqual(app.state(r)["controls"]["used"], 0)
        with app.db() as c:
            c.execute("delete from dispatch_queue")
        self.assertTrue(app.claim())
        app.init()
        app.api({"op": "resume", "r": r, "retry_interrupted": True})
        self.assertIsNone(app.claim())
        with self.assertRaises(ValueError):
            app.api({"op": "retry", "r": r, "k": k})
        app.api({"op": "retry", "r": r, "k": k, "approve_t3": True})
        self.assertTrue(app.claim())

    def test_blocked(self):
        self.start()
        r, k, *_ = app.claim()
        with app.db() as c:
            app.finish(
                c, r, k, engineering.bundle(self.result(k, "blocked"), f"{r}/{k}")
            )
        self.judge(0, "pass")
        self.assertEqual(app.state(r)["review"]["status"], "unresolved")
        self.assertIsNone(app.claim())

    def test_recover_report_after_interruption(self):
        self.start()
        r, k, _, _, payload = app.claim()
        with (
            patch("engineering.inspect", return_value="local-1"),
            patch("engineering.send", side_effect=TimeoutError),
            self.assertRaisesRegex(ValueError, "Delivery uncertain"),
        ):
            app.dispatch(r, k, payload)
        app.init()
        app.api({"op": "resume", "r": r})
        with self.assertRaises(ValueError):
            app.api(
                {"op": "recover_t3", "r": r, "k": k, "result": self.result("wrong")}
            )
        app.api({"op": "recover_t3", "r": r, "k": k, "result": self.result(k)})
        self.judge(0, "pass")
        self.assertEqual(app.state(r)["review"]["status"], "passed")

    def test_guards(self):
        for changes in (
            {"approve_t3": False},
            {"target": "--help"},
            {"confirmed": False},
        ):
            with self.assertRaises(ValueError):
                app.api({**self.args, **changes})
        with patch.object(app, "LIVE", False), self.assertRaises(ValueError):
            app.api(self.args)
        with self.assertRaises(ValueError):
            engineering.bundle({}, "r/k")
        with self.assertRaises(ValueError):
            plans.validate(plans.template("Single task", "t3"))
