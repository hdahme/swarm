import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import app, missions, engineering, experiment


class MissionTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.enterContext(patch.object(app, "ROOT", self.root))
        self.enterContext(patch.object(app, "LIVE", True))
        self.enterContext(patch("engineering.checkout", side_effect=lambda b, t, r: r))
        app.init()

    def start(self, **opts):
        args = dict(
            op="mission",
            repo=str(self.root),
            goal="Identify a useful mechanism",
            target="local",
            criteria="Matched test",
            limit=60,
            hours=24,
            deliveries=6,
            waves=3,
            confirmed=True,
            approve_t3=True,
        )
        self.r = app.api(dict(args, **opts))
        return self.r

    def get(self):
        return app.state(self.r)["review"]

    def claim(self, prefix):
        r, k, _, worker, payload = app.claim()
        self.assertEqual(r, self.r)
        self.assertTrue(k.startswith(prefix), k)
        return k, payload

    def finish(self, key, result):
        with app.db() as c:
            app.publish_staged(
                c,
                self.r,
                key,
                result if isinstance(result, str) else json.dumps(result),
            )
        self.assertEqual(
            next(t["state"] for t in app.state(self.r)["tasks"] if t["k"] == key),
            "done",
        )

    def ideas(self, width=3):
        for i in range(width):
            key, prompt = self.claim("idea_")
            if i:
                self.assertNotIn("private-first-proposal" + key[:-1], prompt)
            self.finish(
                key,
                dict(
                    mechanism=key,
                    prediction="private-first-proposal" + key[:-1],
                    control="cash",
                    stop="fail",
                    value="high",
                ),
            )

    def decide(self, action, idea="idea_0_a"):
        key, _ = self.claim("director_")
        self.finish(
            key,
            dict(
                action=action,
                idea=idea,
                reason="better evidence",
                reflection="reviewed risk",
                protocol="frozen rules",
            ),
        )

    def trial(self, status="ready"):
        self.decide("test")
        self.finish(
            self.claim("challenge_")[0],
            dict(decision="approve", protocol="check the mean", evidence="checked"),
        )
        key, payload = self.claim("trial_")
        self.assertIn("check the mean", payload[1])
        self.finish(
            key,
            engineering.bundle(
                dict(
                    request_id=self.r + "/" + key,
                    status=status,
                    changes="mean",
                    checks="INPUTS 1,3\nMETRIC mean 2",
                    limitations="small",
                ),
                self.r + "/" + key,
            ),
        )

    def judge(self, decision):
        self.finish(
            self.claim("judge_")[0],
            dict(
                decision=decision,
                evidence="checked mean",
                next="pivot",
                revisit="more data",
            ),
        )

    def test_pivot_memory_and_isolation(self):
        first = self.start()
        self.ideas()
        self.trial()
        self.judge("rejected")
        self.decide("explore")
        self.ideas()
        self.decide("exhausted", "")
        self.finish(
            self.claim("closure_")[0],
            dict(decision="accept", evidence="negative accepted"),
        )
        self.assertEqual(self.get()["status"], "exhausted")
        self.start()
        self.assertEqual(self.get()["memory"][0]["run"], first)
        self.start(repo="/different")
        self.assertFalse(self.get()["memory"])
        self.start(memory=False)
        self.assertFalse(self.get()["memory"])

    def test_parallel_and_restart(self):
        self.start(breadth=6)
        jobs = [self.claim("idea_") for _ in range(6)]
        self.assertEqual(len({k for k, _ in jobs}), 6)
        self.assertEqual(app.state(self.r)["activity"]["peak"], 6)
        self.assertIsNone(app.claim())
        app.init()
        s = app.state(self.r)
        self.assertEqual(s["run"]["state"], "active")
        self.assertTrue(all(t["state"] == "ready" for t in s["tasks"]))
        self.assertIsNone(app.claim())

    def test_unapproved_reproduction(self):
        with self.assertRaises(ValueError):
            self.start(reproduce=True)

    @unittest.skipUnless(experiment.available(), "macOS sandbox")
    def test_reproduction(self):
        self.start(reproduce=True, approve_execution=True)
        self.ideas()
        self.trial()
        adversary, _ = self.claim("adversary_")
        audit, blind = self.claim("audit_")
        self.assertNotIn("METRIC mean 2", blind)
        self.assertIn("1,3", blind)
        code = "values=[1,3]\nassert sum(values)!=sum([2,3])\nprint('METRIC mean',sum(values)/len(values))"
        self.finish(audit, dict(summary="mean", files={"experiment.py": code}))
        key, payload = self.claim("replay_")
        self.finish(key, experiment.run(payload, 10))
        self.assertIsNone(app.claim())
        self.finish(adversary, "selection bias is possible")
        self.judge("supported")
        self.assertTrue(self.get()["verified"])
        self.decide("success")
        self.finish(
            self.claim("closure_")[0], dict(decision="accept", evidence="checked")
        )
        self.assertEqual(self.get()["status"], "success")

    def test_report_only_cannot_pass(self):
        self.start()
        self.ideas()
        self.trial()
        self.judge("supported")
        key, _ = self.claim("director_")
        with app.db() as c:
            app.publish_staged(
                c,
                self.r,
                key,
                json.dumps(
                    dict(
                        action="success",
                        idea="idea_0_a",
                        reason="claim",
                        reflection="claim",
                        protocol="stop",
                    )
                ),
            )
        self.assertEqual(self.get()["status"], "reflecting")
        self.assertIsNone(app.claim())

    def test_deadline(self):
        self.start()
        with app.db() as c:
            p = missions.policy(c, self.r)
            p["deadline"] = 0
            missions.save(c, self.r, p)
        self.assertIsNone(app.claim())
        self.assertEqual(self.get()["status"], "budget")

    def test_audit_mismatch_and_routing(self):
        with self.assertRaises(ValueError):
            self.start(audit_target="local")
        self.start(audit_target="separate")
        self.ideas()
        self.trial()
        key, payload = self.claim("independent_")
        self.assertEqual(payload[0], "separate")
        self.assertNotIn("METRIC mean 2", payload[1])
        self.finish(
            key,
            engineering.bundle(
                dict(
                    request_id=self.r + "/" + key,
                    status="ready",
                    changes="audit",
                    checks="METRIC mean 3",
                    limitations="mismatch",
                ),
                self.r + "/" + key,
            ),
        )
        self.judge("supported")
        self.assertFalse(self.get()["verified"])

    def test_uncertain_t3_pauses_after_restart(self):
        self.start()
        self.ideas()
        self.decide("test")
        self.finish(
            self.claim("challenge_")[0],
            dict(decision="approve", protocol="measure", evidence="ok"),
        )
        k, _ = self.claim("trial_")
        with app.db() as c:
            app.event(c, self.r, k, "dispatching", "local")
        app.init()
        self.assertEqual(app.state(self.r)["run"]["state"], "paused")
        self.assertIsNone(app.claim())

    def test_exhaustion_veto(self):
        self.start()
        self.ideas()
        self.decide("exhausted", "")
        self.finish(
            self.claim("closure_")[0],
            dict(decision="continue", evidence="untested rival"),
        )
        self.assertEqual(self.get()["reason"], "untested rival")
        self.assertIn("untested rival", self.claim("director_")[1])

    def test_rejected_design_cannot_dispatch(self):
        self.start()
        self.ideas()
        self.decide("test")
        self.finish(
            self.claim("challenge_")[0],
            dict(decision="revise", evidence="leak", protocol="shift"),
        )
        self.assertEqual(self.get()["iteration"], 0)
        self.assertIn("leak", self.claim("director_")[1])

    def test_director_contract(self):
        fields = ["action","reason","reflection","protocol"]
        data = dict(action="test",reason="compare",reflection="learn",protocol="x"*6500)
        self.assertEqual(missions.structured(json.dumps(data),fields),data)
        for bad, expected in [({}, "protocol must be text"), (" ", "protocol empty"),
                              ("z"*24001, "protocol length 24001 exceeds 24000")]:
            with self.assertRaisesRegex(ValueError, expected):
                missions.structured(json.dumps(dict(data,protocol=bad)), fields)
        with self.assertRaisesRegex(ValueError, "protocol missing"):
            missions.structured("{}",fields)
        schema=missions.director_schema()
        self.assertEqual(set(schema["required"]),set(fields+["idea","reopen"]))
        self.assertFalse(schema["additionalProperties"])

    def test_director_cli_enforces_schema(self):
        def launch(args, **kwargs):
            self.assertEqual(args[-1], "-")
            schema=json.loads(Path(args[args.index("--output-schema")+1]).read_text())
            self.assertEqual(schema,missions.director_schema())
            Path(args[args.index("-o")+1]).write_text("ok")
            from unittest.mock import Mock
            return Mock(returncode=0, communicate=Mock(return_value=("", "")))
        with patch("app.subprocess.Popen",side_effect=launch):
            self.assertEqual(app.invoke(app.providers.DESIGNER, "decide",
                schema=missions.director_schema()), "ok")

    def test_local_format_recovery(self):
        self.start()
        self.ideas()
        key,_=self.claim("director_")
        obj=dict(action="test",idea="idea_0_a",reason="compare",
                 reflection=["alternative retained"],protocol={"control":"cash","cost":0.01})
        self.finish(key,"```json\n"+json.dumps(obj)+"\n```")
        self.assertEqual(json.loads(self.get()["protocol"]),obj["protocol"])
        self.assertEqual(self.get()["status"],"challenging")
        self.assertEqual(app.state(self.r)["controls"]["used"],4)
        self.assertTrue(any(e["t"]=="format repaired" for e in app.state(self.r)["events"]))

    def test_repair_resubmits_only_invalid_task(self):
        self.start()
        self.ideas()
        key,_=self.claim("director_")
        draft=dict(action="test",idea="idea_0_b",reason="specific draft",reflection="risk")
        with app.db() as c:
            app.publish_staged(c,self.r,key,json.dumps(draft))
            c.execute("update dispatch_queue set due=0")
        app.init()
        retry,prompt=self.claim("director_")
        self.assertEqual(retry,key)
        self.assertIn("protocol missing",prompt)
        self.assertIn("specific draft",prompt)
        self.assertEqual(self.get()["journal"],[])
        self.finish(retry,dict(draft,protocol="freeze control"))
        state=app.state(self.r)
        self.assertEqual(len(self.get()["journal"]),1)
        self.assertEqual([t["attempt"] for t in state["tasks"][:3]],[1,1,1])
        self.assertTrue(any(e["t"]=="response recovered" for e in state["events"]))
        self.assertNotIn("protocol missing",self.claim("challenge_")[1])

    def test_repair_budget_cannot_bypass_approval(self):
        self.start()
        self.ideas()
        self.decide("test")
        for _ in range(4):
            key,_=self.claim("challenge_")
            with app.db() as c:
                app.publish_staged(c,self.r,key,json.dumps(dict(
                    decision=["approve"],evidence="check",protocol="foo")))
                c.execute("update dispatch_queue set due=0")
        self.assertIsNone(app.claim())
        self.assertEqual(self.get()["iteration"],0)
        self.assertEqual(app.state(self.r)["tasks"][-1]["state"],"failed")

    def test_claude_schema_and_result(self):
        import response_recovery
        from unittest.mock import Mock
        schema=response_recovery.contract("challenge_1")
        obj=dict(decision="revise",protocol="test",evidence="counterexample")
        def launch(args, **kwargs):
            self.assertEqual(json.loads(args[args.index("--json-schema")+1]),schema)
            return Mock(returncode=0,communicate=Mock(return_value=(
                json.dumps(dict(structured_output=obj,result="")),"")))
        with patch("app.subprocess.Popen",side_effect=launch):
            self.assertEqual(json.loads(app.invoke(app.providers.CRITIC,"review",schema=schema)),obj)
