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

    def test_behavior_and_wildcard_without_extra_calls(self):
        self.start(breadth=2,limit=3)
        self.assertEqual(len(app.state(self.r)["tasks"]), 2)
        for question in ("dated observations", "outside the given examples"):
            key, prompt = self.claim("idea_")
            self.assertIn(question, prompt)
            self.assertIn(self.get()["lenses"][key]["question"], prompt)
            self.finish(key, dict(mechanism=key, prediction="event", control="baseline",
                                  stop="no difference", value="cheap"))
        _, prompt = self.claim("director_")
        self.assertIn("assigned_lenses", prompt)
        self.assertIn("Audit omissions", prompt)
        self.assertIn("verified", prompt)

    def test_lens_rotation_and_persistence(self):
        for width in range(2,9):
            p = dict(width=width)
            for wave in range(5):
                missions.assign_lenses(p,wave)
                names = [v["name"] for k,v in p["lenses"].items() if k.startswith(f"idea_{wave}_")]
                self.assertEqual(len(set(names)), width)
                p = json.loads(json.dumps(p))
            self.assertEqual(len({v["name"] for v in p["lenses"].values()}),8)

    def test_landscape(self):
        with self.assertRaises(ValueError):
            self.start(landscape=True, limit=6)
        self.start(landscape=True)
        for i in range(3):
            key, prompt = self.claim("survey_")
            self.assertIn(self.get()["lenses"][f"idea_0_{chr(97+i)}"]["question"], prompt)
            self.assertNotIn("private-map", prompt)
            self.assertEqual(self.get()["waves"], 0)
            self.finish(key, dict(frontier="private-map-"+key, analogy="analogy-"+key,
                                  blindspot="unknown timing"))
        p = self.get()
        self.assertEqual(p["waves"], 1)
        pairs = list(p["pairings"].values())
        self.assertEqual(len(set(a for a,b in pairs)), 2)
        self.assertEqual(len(set(b for a,b in pairs)), 2)
        for i in range(3):
            key, prompt = self.claim("idea_")
            self.assertIn(p["lenses"][key]["question"], prompt)
            if key in p["independent"]:
                self.assertNotIn("private-map-", prompt)
                self.assertNotIn("research_seed", prompt)
                self.assertIn("runner-up", prompt)
            else:
                a, b = p["pairings"][key]
                self.assertNotEqual(a, b)
                self.assertIn("private-map-"+a, prompt)
                self.assertIn("analogy-"+b, prompt)
                self.assertNotIn("private-map-"+b, prompt)
            self.finish(key, dict(mechanism=key, prediction="signal", control="matched",
                                  stop="no effect", value="low cost"))
        _, prompt = self.claim("director_")
        for key in p["landscape"]:
            self.assertIn("private-map-"+key, prompt)

    def test_independent_reset_and_targeted_pivot(self):
        self.start(breadth=2,src="No paid data. Example: journals.")
        self.ideas(2)
        key,prompt = self.claim("director_")
        self.assertIn("independent_proposals",prompt)
        self.finish(key,dict(action="explore",idea="",reason="overlap",reflection="shared bias",
                             protocol="try the overlooked route",reopen=""))
        for i in range(2):
            key,prompt = self.claim("idea_1_")
            self.assertIn("No paid data. Example: journals.",prompt)
            if key.endswith("_a"):
                self.assertIn("omission_to_investigate",prompt)
                self.assertIn("try the overlooked route",prompt)
            else:
                self.assertNotIn("try the overlooked route",prompt)
                self.assertNotIn("private-first-proposal",prompt)
                self.assertNotIn("shared bias",prompt)
            self.finish(key,dict(mechanism=key,prediction="event",control="matched",stop="fail",value="cheap"))

    def test_contrast_deck(self):
        pool = ["Customers", "Filings", "Grants", "Suppliers", "Patents"]
        self.start(angles=pool)
        p = self.get()
        assigned = [t["role"] for t in app.state(self.r)["tasks"]]
        self.assertEqual(len(set(assigned)), 3)
        self.assertEqual(set(assigned + p["angle_deck"]), set(pool))
        second = missions.draw_angles(json.loads(json.dumps(p)))
        self.assertEqual(len(set(second)), 3)
        self.assertEqual(set(assigned + second), set(pool))
        key, prompt = self.claim("idea_")
        self.assertIn("assigned perspective: " + assigned[0], prompt)

    def test_contrast_defaults(self):
        self.start(contrast=True, breadth=8)
        self.assertEqual(len(self.get()["angle_deck"]), 2)
        self.start(angles=[" Buyers ", "buyers"])
        self.assertEqual(len(self.get()["angles"]), 3)
        for bad in ([""], ["x"*241], "abc", [1], ["a"]*41):
            with self.assertRaises(ValueError):
                self.start(angles=bad)

    def get(self):
        return app.state(self.r)["review"]

    def claim(self, prefix):
        r, k, _, worker, payload = app.claim()
        self.assertEqual(r, self.r)
        self.assertTrue(k.startswith(prefix), k)
        return k, payload

    def finish(self, key, result):
        if key.startswith(("challenge_", "judge_")) and isinstance(result, dict):
            if result["decision"] in ("revise", "rejected", "defect", "inconclusive"):
                result = {"objections": [result["evidence"]], **result}
            result = {"resolution": "experiment", "headline": "uplift", "prior": "baseline study",
                      "contribution": "unexpected uplift", **result}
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

    def decide(self, action, idea="idea_0_a", responses=None):
        key, _ = self.claim("director_")
        self.finish(
            key,
            dict(
                action=action, responses=responses or [],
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

    def test_kill_blocks_dispatch_and_reopening(self):
        self.start()
        self.ideas()
        self.decide("test")
        self.finish(self.claim("challenge_")[0], dict(
            decision="kill", evidence="textbook", protocol="drop"))
        p = self.get()
        self.assertEqual(p["iteration"], 0)
        self.assertEqual(p["portfolio"]["idea_0_a"]["state"], "kill")
        key, _ = self.claim("director_")
        with app.db() as c, self.assertRaisesRegex(ValueError, "live portfolio"):
            missions.advance(c, self.r, key, json.dumps(dict(
                action="test", idea="idea_0_a", reason="retry", reflection="retry",
                reopen="new sample", protocol="repeat")), p, app.event)

    def test_narrowing_after_revision_drops_result(self):
        self.start()
        self.ideas()
        self.decide("test")
        self.finish(self.claim("challenge_")[0], dict(
            decision="revise", evidence="selection bias", protocol="randomize"))
        self.decide("test", responses=[dict(id="challenge_1.1", action="experiment", detail="randomize")])
        key, prompt = self.claim("challenge_")
        context = json.loads(prompt.splitlines()[-1])
        self.assertEqual(context["previous_review"]["protocol"], "randomize")
        self.assertEqual(context["first_headline"], "private-first-proposalidea_0_")
        with self.assertRaisesRegex(ValueError, "new experiment"):
            missions.assess(json.dumps(dict(
                decision="approve", headline="uplift", prior="baseline",
                contribution="uplift", resolution="none", evidence="added caveat",
                protocol="same test")), self.get()["portfolio"]["idea_0_a"], design=True)
        self.finish(key, dict(decision="narrower", headline="selected cases only",
                              evidence="lost scope", protocol="drop"))
        self.assertEqual(self.get()["portfolio"]["idea_0_a"]["state"], "narrower")
        self.assertEqual(self.get()["iteration"], 0)

    def test_mid_evidence_never_seeds_archive_or_revision(self):
        self.start()
        self.ideas()
        self.trial()
        self.judge("kill")
        p = self.get()
        self.assertFalse(p.get("archive"))
        self.assertFalse(p["verified"])
        self.assertNotIn("revision", p["journal"][-1]["finding"])

    def test_objection_lifecycle(self):
        self.start()
        self.ideas()
        self.decide("test")
        key, _ = self.claim("challenge_")
        self.finish(key, dict(decision="revise", evidence="two problems", protocol="repair",
                              objections=["missing control", "unsupported generalization"]))
        app.init()
        p = self.get()
        self.assertEqual(p["author"], app.providers.CRITIC)
        self.assertEqual(p["worker"], app.providers.DESIGNER)
        item = p["portfolio"]["idea_0_a"]
        answers = [dict(id=key+".1", action="experiment", detail="shuffle labels"),
                   dict(id=key+".2", action="deletion", detail="remove generalization")]
        for bad in [[], answers[:1], answers[:1]*2, [answers[0], dict(answers[1], action="caveat")]]:
            with self.assertRaises(ValueError):
                missions.objections.respond(item, dict(responses=bad), "director_2")
        self.decide("test", responses=answers)
        challenge, prompt = self.claim("challenge_")
        active = json.loads(prompt.splitlines()[-1])["pending_objections"]
        self.assertEqual(active[key+".1"]["response"]["detail"], "shuffle labels")
        checks = [dict(id=key+".1", verdict="accept", evidence="shuffle specified"),
                  dict(id=key+".2", verdict="accept", evidence="generalization removed")]
        approval = dict(decision="approve", protocol="shuffle labels", evidence="checked",
                        signoffs=checks)
        with self.assertRaisesRegex(ValueError, "Original reviewer"):
            missions.objections.review(item, approval, challenge, p["author"])
        for bad in [[], checks[:1], [checks[0], dict(checks[1], verdict="reject")]]:
            with self.assertRaises(ValueError):
                missions.objections.review(item, dict(approval, signoffs=bad), challenge, p["worker"])
        self.finish(challenge, approval)
        ledger = self.get()["portfolio"]["idea_0_a"]["objections"]
        self.assertEqual(ledger[key+".1"]["status"], "testing")
        self.assertEqual(ledger[key+".2"]["status"], "closed")
        trial, _ = self.claim("trial_")
        self.finish(trial, engineering.bundle(dict(request_id=self.r+"/"+trial, status="ready",
            changes="shuffle", checks="METRIC shuffled 0", limitations="small"), self.r+"/"+trial))
        judge, prompt = self.claim("judge_")
        self.assertEqual(list(json.loads(prompt.splitlines()[-1])["pending_objections"]), [key+".1"])
        self.finish(judge, dict(decision="supported", evidence="control zero", next="stop",
                                revisit="new data", signoffs=[dict(checks[0], evidence="shuffled 0")]))
        row = self.get()["portfolio"]["idea_0_a"]["objections"][key+".1"]
        self.assertEqual(row["closed_by"], judge)
        self.assertEqual([entry["task"] for entry in row["history"]], ["director_2", challenge, judge])

    def test_falsifier_order(self):
        board = {i: {"state": "proposed"} for i in "ab"}
        cheap = dict(idea="a", rival="b", purpose="falsify", cost=2,
                     p=52, q=50, event="uplift", protocol="check")
        support = dict(cheap, purpose="support", cost=1, p=100)
        reviewer = dict(support, purpose="reviewer")
        tests = [support, reviewer, dict(cheap, cost=3, p=100), dict(cheap, p=51), cheap]
        self.assertEqual(missions.landscape.select(board, tests), cheap)
        with self.assertRaisesRegex(ValueError, "falsifier"):
            missions.landscape.select(board, [support, reviewer])

    def test_comparison_to_revision(self):
        self.start()
        self.ideas()
        k, _ = self.claim("director_")
        cheap = dict(purpose="falsify", idea="idea_0_b", rival="idea_0_c", cost=1, p=80, q=20,
                     event="mean exceeds 3", protocol="measure mean")
        self.finish(k, dict(action="test", idea="idea_0_a", protocol="draft",
                            reason="contrast", reflection="learn", comparisons=[
                                dict(cheap, cost=4, p=100, q=0, protocol="expensive"),
                                dict(cheap, p=50, q=50), cheap]))
        k, prompt = self.claim("challenge_")
        self.assertEqual(json.loads(prompt.splitlines()[-1])["selected_test"], cheap)
        self.assertEqual(self.get()["selected"], "idea_0_b")
        self.finish(k, dict(decision="approve", evidence="ok",
                            protocol="measure mean, B 80% vs C 20% above 3"))
        k, (_, payload) = self.claim("trial_")
        self.assertIn("B 80% vs C 20%", payload)
        self.finish(k, engineering.bundle(dict(request_id=self.r+"/"+k, status="ready",
            changes="mean", checks="METRIC mean 2", limitations="small"), self.r+"/"+k))
        k, prompt = self.claim("judge_")
        self.assertEqual(json.loads(prompt.splitlines()[-1])["review_note"]["observation"], ["mean", 2])
        self.finish(k, dict(decision="rejected", evidence="mean 2 contradicts uplift",
                            next="test saturation at high load", revisit="new sample", quality="10"))
        self.assertFalse(self.get().get("archive"))
        self.decide("explore")
        note = json.loads(self.claim("idea_")[1].splitlines()[-1])["assigned_failure"]
        for phrase in ("private-first-proposal", "mean 2", "saturation"):
            self.assertIn(phrase, note)

    def test_elite_seeds_next_wave(self):
        self.start()
        self.ideas()
        self.trial()
        self.judge("supported")
        self.decide("explore")
        seed = json.loads(self.claim("idea_")[1].splitlines()[-1])["elite_seed"]
        self.assertEqual(seed["trial"], "trial_1")
        self.assertEqual(seed["metric"], ["mean", 2])

    def test_archive_competition(self):
        import landscape
        policy = dict(portfolio={}, checks=[], report_status="ready")
        for i, (cost, quality, verified) in enumerate([
                ("low", 50, False), ("low", 60, False), ("low", 40, False),
                ("high", 30, True), ("high", 99, False)]):
            policy["portfolio"][i] = dict(mechanism=str(i), family="feedback",
                                          prediction="rise", cost=cost)
            landscape.learn(policy, dict(idea=i, trial=i, evidence="result",
                            decision="supported", quality=quality, verified=verified))
        self.assertEqual({e["idea"] for e in policy["archive"].values()}, {1, 3})

    def test_estimated_budget(self):
        import controls
        self.start(limit=1,spend_cents=2650,deliveries=1,waves=1)
        with app.db() as c:
            r=self.r
            self.assertTrue(controls.reserve(c,r,app.event,"first"))
            controls.settle(c,r,dict(usd=1.25))
            self.assertTrue(controls.reserve(c,r,app.event,"second"))
            controls.settle(c,r,dict(input_tokens=20000,output_tokens=1000))
            self.assertFalse(controls.reserve(c,r,app.event,"map",2))
            self.assertTrue(controls.reserve(c,r,app.event,"trial",1))
            self.assertTrue(controls.reserve(c,r,app.event,"third"))
            self.assertFalse(controls.reserve(c,r,app.event,"fourth"))
            self.assertEqual(controls.get(c,r)["spend"],dict(cap=2650,reported=125,tokens=25,trials=2000,unknown=500))
        self.assertEqual(app.state(r)["run"]["state"],"paused")

    def test_migrate_prior_spend(self):
        self.start(limit=80)
        self.claim("idea_")
        with app.db() as c:
            c.execute("update tasks set state='ready' where r=?",(self.r,))
            app.event(c,self.r,"idea_0_a","model usage",json.dumps(dict(usd=1.25)))
        app.api(dict(op="pause",r=self.r))
        app.api(dict(op="spend_budget",r=self.r,confirmed=True,spend_cents=50000))
        self.assertEqual(app.state(self.r)["controls"]["spend"]["reported"],125)
        self.assertTrue(self.get()["spend_mode"])

    def test_bounded_refill(self):
        import concurrent.futures
        self.start(limit=1, ceiling=8)
        def attempt(_):
            with app.db() as c:
                return app.controls.reserve(c, self.r, app.event)
        with concurrent.futures.ThreadPoolExecutor(6) as pool:
            self.assertEqual(sum(pool.map(attempt, range(9))),8)
        app.init()
        state=app.state(self.r)
        self.assertEqual(state["run"]["state"],"paused")
        self.assertEqual(state["controls"]["used"],8)
        self.assertEqual(state["controls"]["limit"],8)
        self.assertEqual(sum(e["t"]=="attempts replenished" for e in state["events"]),2)
        for ceiling in (7,101,True,8.5):
            with self.assertRaises(ValueError):
                app.api(dict(op="set_ceiling",r=self.r,ceiling=ceiling,confirmed=True))
        with self.assertRaises(ValueError):
            app.api(dict(op="set_ceiling",r=self.r,ceiling=12))
        app.api(dict(op="set_ceiling",r=self.r,ceiling=12,confirmed=True))
        self.assertEqual(app.state(self.r)["run"]["state"],"paused")
        app.api(dict(op="resume",r=self.r))
        self.assertIsNotNone(app.claim())
        self.assertEqual(app.state(self.r)["controls"]["limit"],12)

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
        self.assertEqual(set(schema["required"]),set(fields+["idea","reopen","comparisons","responses"]))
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

    def test_balance(self):
        self.start(breadth=8, balanced=True)
        workers=[app.claim()[3] for _ in range(8)]
        self.assertEqual(set(workers[:4]),set(app.providers.POOL))
        self.assertEqual([workers.count(w) for w in app.providers.POOL],[2]*4)
        with app.db() as c:
            for k in ["director_1","challenge_1","judge_1","trial_1","audit_1"]:
                n=dict(id=k,worker="pinned")
                missions.route(c,self.r,n,app.event)
                self.assertEqual(n["worker"],"pinned")
            n=dict(id="design_2_1",worker=app.providers.CRITIC)
            missions.route(c,self.r,n,app.event)
            self.assertEqual(n["worker"],app.providers.CRITIC)
        self.assertEqual(sum(x["calls"] for x in app.state(self.r)["activity"]["providers"].values()),8)

    def test_provider_isolation(self):
        from unittest.mock import Mock
        for w in [app.providers.GEMINI,app.providers.OLLAMA,"opencode:other/model"]:
            def launch(args, **kw):
                self.assertEqual("OLLAMA_API_KEY" in kw["env"],w==app.providers.OLLAMA)
                if w.startswith("opencode"):self.assertIn("--pure",args)
                return Mock(returncode=0,communicate=Mock(return_value=("", "")))
            with patch.dict("os.environ",OLLAMA_API_KEY="fixture"),patch("app.subprocess.Popen",side_effect=launch),patch("providers.decode",return_value="ok"):
                self.assertEqual(app.invoke(w,"test"),"ok")
