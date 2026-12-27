import subprocess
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

    def test_scripted_commission(self):
        args = dict(
            op="commission", goal="Compare methods", repo="/example", target="local-1",
            criteria="Run regression tests", worker="codex", reviewer="claude",
            proposal=plans.local_plan("Compare methods"), limit=20, rounds=1,
            confirmed=True, approve_t3=True,
        )
        with self.assertRaises(ValueError):
            app.api(dict(args, approve_t3=False))
        with patch("engineering.checkout", return_value="/example"):
            r = app.api(args)
        self.assertFalse(app.state(r)["controls"]["workspace"])
        for expected in ("research_0", "research_1", "research_2", "request", "reply", "ack"):
            _, k, _, worker, _ = app.claim()
            self.assertEqual(k, expected)
            self.assertEqual(worker, "claude" if k in ("research_1", "reply") else "codex")
            with app.db() as c:
                app.finish(c, r, k, "design evidence")
        for i in range(2):
            _, k, _, worker, payload = app.claim()
            self.assertEqual(worker, "t3")
            self.assertIn('"checkout": "/example"', payload[1])
            with patch("engineering.inspect", side_effect=engineering.Busy) as inspect:
                self.assertIsNone(app.dispatch(r, k, payload))
                self.assertEqual(inspect.call_args.args[-1], "/example")
            with app.db() as c:
                c.execute("delete from dispatch_queue")
            self.assertEqual(app.claim()[1], k)
            self.r = r
            with app.db() as c:
                app.finish(c, r, k, engineering.bundle(self.result(k), f"{r}/{k}"))
            for key, text in [
                (f"swarm_review_{i}", json.dumps(dict(decision="pass" if i else "revise", evidence="tests"))),
                (f"swarm_ack_{i}", "acknowledged"),
            ]:
                self.assertEqual(app.claim()[1], key)
                with app.db() as c:
                    app.finish(c, r, key, text)
        self.assertEqual(app.state(r)["review"]["status"], "passed")

    def test_checkout_mismatch(self):
        root = app.ROOT / "Projects" / "example"
        (root / ".git").mkdir(parents=True)
        with patch("engineering.Path.home", return_value=app.ROOT.resolve()), patch("engineering.subprocess.run") as cli:
            cli.return_value.stdout = "[]"
            with self.assertRaisesRegex(ValueError, "does not belong"):
                engineering.checkout("t3", "local-1", str(root))
            thread = dict(threadId="local-1", status="idle", pendingRequestCount=0,
                          worktreePath=str(root.parent))
            cli.side_effect = [
                subprocess.CompletedProcess([], 0, json.dumps(dict(thread=thread))),
                subprocess.CompletedProcess([], 0, json.dumps([thread])),
            ]
            with self.assertRaisesRegex(ValueError, "checkout changed"):
                engineering.inspect("t3", "local-1", str(root))

    def test_sidebar_tracks_planning_through_delivery(self):
        args = dict(op="commission", goal="Compare methods", repo="/example",
                    target="local-1", criteria="Run tests", worker="codex",
                    reviewer="claude", planner="codex", limit=20, rounds=1,
                    confirmed=True, approve_t3=True, src="private packet")
        ids = []

        def planner(*_):
            row = app.api(dict(op="state", sidebar=True))["requests"][0]
            self.assertEqual(row["state"], "planning")
            ids.append(row["id"])
            return json.dumps(plans.local_plan("Compare methods"))

        with patch("engineering.checkout", return_value="/example"), patch("app.invoke", planner):
            r = app.api(args)
        self.assertEqual(ids, [r])
        with app.db() as c:
            c.execute("update tasks set state='ready' where k='deliver'")
            c.execute("insert into dispatch_queue values(?,?,?)", (r, "deliver", 99))
        rows = app.state(r, sidebar=True)["requests"]
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["repo"], "/example")
        self.assertEqual(rows[0]["steps"][-1]["state"], "queued")
        self.assertNotIn("private packet", json.dumps(rows))
        with patch("engineering.checkout", return_value="/example"), patch(
            "app.invoke", side_effect=ValueError("planner unavailable")
        ), self.assertRaises(ValueError):
            app.api(args)
        self.assertEqual(app.state(r, sidebar=True)["requests"][0]["state"], "failed")

    def test_partial_feedback_and_budget(self):
        self.start()
        for i in range(2):
            r, k, _, _, payload = app.claim()
            if i:
                self.assertIn("acknowledged", payload[1])
                self.assertIn("test case", payload[1])
            with app.db() as c:
                app.finish(c, r, k, engineering.bundle(self.result(k, "partial"), f"{r}/{k}"))
            self.judge(i, "pass")
            if not i:
                self.assertFalse(any(t["k"].startswith("swarm_probe") for t in app.state(r)["tasks"]))
        self.assertEqual(app.state(r)["review"]["status"], "unresolved")
        self.assertIsNone(app.claim())

    def test_continue_blocked_once(self):
        self.start()
        r, k, *_ = app.claim()
        with app.db() as c:
            app.finish(c, r, k, engineering.bundle(self.result(k, "blocked"), f"{r}/{k}"))
        self.judge(0, "revise")
        req = dict(op="continue_research", r=r, note="new local diagnostic", confirmed=True)
        with self.assertRaises(ValueError):
            app.api(dict(req, confirmed=False))
        app.api(req)
        with self.assertRaises(ValueError):
            app.api(req)
        _, k, _, _, payload = app.claim()
        self.assertEqual(k, "swarm_revision_1")
        for evidence in ["new local diagnostic", "test case", "acknowledged", "parser.py"]:
            self.assertIn(evidence, payload[1])
        with app.db() as c:
            app.finish(c, r, k, engineering.bundle(self.result(k, "blocked"), f"{r}/{k}"))
        self.judge(1, "revise")
        with self.assertRaises(ValueError):
            app.api(req)

    def test_research_budget_and_closure_challenge(self):
        self.args["review"]["rounds"] = 8
        self.start()
        for i in range(9):
            r, k, _, worker, payload = app.claim()
            self.assertEqual(worker, "t3")
            self.assertIn(f'"remaining_revisions": {8-i}', payload[1])
            if i == 1:
                self.assertIn("unresolved rival", payload[1])
            with app.db() as c:
                app.finish(c, r, k, engineering.bundle(self.result(k), f"{r}/{k}"))
                prompt = app.prompt(c, r, f"swarm_review_{i}")
                if i:
                    self.assertIn("unresolved rival", prompt)
            self.submit(f"swarm_review_{i}", json.dumps(dict(
                decision="pass" if i in (0, 8) else "revise",
                evidence="evidence", investigate="" if i in (0, 8) else f"control {i}")))
            self.submit(f"swarm_ack_{i}", "CONTINUE unresolved rival" if not i else f"disposition {i}")
        state = app.state(r)
        self.assertEqual(len(state["tasks"]), 32)
        self.assertEqual(state["review"]["status"], "passed")
        self.assertIsNone(app.claim())

    def test_parallel_commission_and_snapshot(self):
        import providers
        roots = [dict(id="a", role="Mechanism", after=[], task="Propose A"),
                 dict(id="b", role="Claude critic", after=[], task="Propose B")]
        (app.ROOT / "sample.csv").write_text("actual,expected\n11,10")
        with patch("engineering.checkout", return_value=str(app.ROOT)):
            self.r = app.api(dict(op="commission", goal="Audit", repo=str(app.ROOT),
                target="local-1", criteria="verify", worker=providers.DESIGNER,
                reviewer=providers.CRITIC, proposal=roots, limit=60, rounds=20,
                inspect=["sample.csv"], confirmed=True, approve_t3=True))
        first, second = app.claim(), app.claim()
        self.assertEqual((first[3],second[3]), (providers.DESIGNER,providers.CRITIC))
        self.assertIsNone(app.claim())
        for item in [first,second]:
            with app.db() as c:
                app.finish(c, self.r, item[1], "finding " + item[1])
        for k in ["request","reply","ack","deliver"]:
            r, key, _, _, payload = app.claim()
            self.assertEqual(key,k)
            if k == "request":
                for j in range(2):
                    self.assertIn(f"finding research_{j}", payload)
            with app.db() as c:
                app.finish(c,r,k,engineering.bundle(self.result(k), f"{r}/{k}") if k=="deliver" else "approved")
        (app.ROOT / "sample.csv").write_text("changed")
        prompt = app.claim()[-1]
        self.assertIn("11,10",prompt)
        self.assertNotIn("changed file",prompt)
        self.assertNotIn("11,10",json.dumps(app.state(r,sidebar=True)["requests"]))

    def test_inspection_scope(self):
        root = app.ROOT
        (root/"sample.csv").write_text("x"*32769)
        (root/"link.csv").symlink_to(root/"sample.csv")
        (root/"alias").symlink_to(root, target_is_directory=True)
        for name in ["../sample.csv", "/etc/passwd", ".env", "credentials.txt", "a/*"]:
            with self.assertRaises(ValueError):
                engineering.snapshots(root,[name])
        for name in ["link.csv","alias/sample.csv","sample.csv","missing.py"]:
            self.assertIn("error",engineering.snapshots(root,[name])[name])

    def test_model_receipts(self):
        import providers
        receipt = {}
        args, _ = providers.prepare(providers.CRITIC,"claude",None,"review",{})
        self.assertIn("--effort",args)
        self.assertIn("high",args)
        response = json.dumps(dict(result="done",modelUsage={"opus":{}},total_cost_usd=.12))
        self.assertEqual(providers.decode(providers.CRITIC,None,response,receipt),"done")
        self.assertEqual(receipt["reported"],["opus"])
        self.assertEqual(receipt["usd"],.12)
        args, _ = providers.prepare(providers.DESIGNER,"codex","reply","design",{})
        self.assertIn('model_reasoning_effort="high"',args)
        out = app.ROOT / "reply"
        out.write_text("research")
        receipt = {}
        line = json.dumps(dict(type="turn.completed",usage=dict(input_tokens=100)))
        self.assertEqual(providers.decode(providers.DESIGNER,out,line,receipt),"research")
        self.assertEqual(receipt["input_tokens"],100)
        self.assertNotIn("reported",receipt)
