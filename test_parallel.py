import json
import test_missions
import app
import engineering


class Parallel(test_missions.unittest.TestCase):
    setUp = test_missions.MissionTests.setUp
    start = test_missions.MissionTests.start
    ideas = test_missions.MissionTests.ideas
    decide = test_missions.MissionTests.decide
    claim = test_missions.MissionTests.claim
    get = test_missions.MissionTests.get
    finish = test_missions.MissionTests.finish

    def test_dropped_lanes_join_without_dispatch(self):
        self.start(lanes=2, breadth=2, inspect=["research/latest.csv"])
        self.ideas(2)
        self.decide("test")
        lead = self.claim("challenge_")[0]
        self.finish(self.claim("design_")[0], dict(reason="contrast", protocol="test"))
        other = self.claim("challenge_")[0]
        for key, decision in [(lead, "kill"), (other, "narrower")]:
            self.finish(key, dict(decision=decision, evidence="no novelty", protocol="drop"))
        p = self.get()
        self.assertEqual({v["state"] for v in p["portfolio"].values()}, {"kill", "narrower"})
        self.assertEqual(p["iteration"], 0)
        self.claim("director_")

    def test_revisions_stay_parallel(self):
        self.start(lanes=3, inspect=["research/latest.csv"])
        self.ideas()
        self.decide("test")
        lead = self.claim("challenge_")[0]
        for _ in range(2):
            k, _ = self.claim("design_")
            self.finish(k, dict(reason="design", protocol="prior " + k))
        for k in [lead, self.claim("challenge_")[0], self.claim("challenge_")[0]]:
            self.finish(
                k,
                dict(decision="revise", evidence="critique " + k, protocol="fix " + k),
            )
        self.decide("test", "idea_0_b", responses=[
            dict(id="challenge_1_1.1", action="experiment", detail="randomize")])
        self.claim("challenge_")
        for tag in ["1", "1_2"]:
            key, prompt = self.claim("design_")
            self.assertIn("Revise only", prompt)
            self.assertIn("fix challenge_" + tag, prompt)
            pending = json.loads(prompt.splitlines()[-1])["pending_objections"]
            self.assertEqual(list(pending), [f"challenge_{tag}.1"])
        self.assertEqual(len(self.get()["batch"]), 3)
        self.assertEqual(self.get()["iteration"], 0)
        self.assertIsNone(app.claim())

    def test_approval_does_not_wait_for_other_designs(self):
        self.start(lanes=2, breadth=2, inspect=["research/latest.csv"])
        self.ideas(2)
        self.decide("test")
        lead = self.claim("challenge_")[0]
        other = self.claim("design_")[0]
        approval = dict(decision="approve", evidence="reviewed", protocol="frozen")
        self.finish(lead, approval)
        first, (_, payload) = self.claim("map_")
        self.assertEqual(
            [j["idea"] for j in json.loads(payload.splitlines()[-1])["jobs"]],
            ["idea_0_a"],
        )
        self.finish(other, dict(reason="new", protocol="other"))
        self.finish(self.claim("challenge_")[0], approval)
        self.assertIsNone(app.claim())
        self.finish(
            first,
            engineering.bundle(
                dict(
                    request_id=self.r + "/" + first,
                    status="partial",
                    changes="none",
                    checks="no receipt",
                    limitations="missing",
                ),
                self.r + "/" + first,
            ),
        )
        second, (_, payload) = self.claim("map_")
        self.assertNotEqual(first, second)
        self.assertEqual(
            [j["idea"] for j in json.loads(payload.splitlines()[-1])["jobs"]],
            ["idea_0_b"],
        )
        self.assertEqual(self.get()["iteration"], 2)

    def test_wave(self):
        self.wave(False)

    def test_blind_verification(self):
        self.wave(True)

    def test_requires_dedicated_paths(self):
        for opts in (
            dict(lanes=5),
            dict(lanes=2),
            dict(lanes=2, inspect=["latest.csv"]),
        ):
            with self.assertRaises(ValueError):
                self.start(**opts)

    def wave(self, reproduce):
        self.start(
            lanes=3,
            inspect=["research/latest.csv"],
            reproduce=reproduce,
            approve_execution=reproduce,
        )
        self.ideas()
        self.decide("test")
        a = self.claim("challenge_")[0]
        b = self.claim("design_")[0]
        d = self.claim("design_")[0]
        for key in (d, b):
            self.finish(key, dict(reason="novel", protocol="freeze " + key))
        x = self.claim("challenge_")[0]
        y = self.claim("challenge_")[0]
        for key in (y, a, x):
            self.finish(
                key,
                dict(
                    decision="approve" if key != x else "revise",
                    evidence="review",
                    protocol="approved " + key,
                ),
            )
        key, (_, payload) = self.claim("map_")
        jobs = json.loads(payload.splitlines()[-1])["jobs"]
        self.assertEqual(len(jobs), 2)
        self.assertEqual(len(set(j["directory"] for j in jobs)), 2)
        for i, j in enumerate(jobs):
            path = self.root / j["directory"]
            path.mkdir(parents=True)
            (path / "latest.csv").write_text("lane" + str(i))
            (path / "receipt.txt").write_text(
                json.dumps(
                    dict(
                        request_id=j["request_id"],
                        status="ready",
                        changes="trial",
                        checks=f"METRIC delta {i}\nINPUTS row {i}",
                        limitations="exposed",
                    )
                )
            )
        self.finish(
            key,
            engineering.bundle(
                dict(
                    request_id=self.r + "/" + key,
                    status="ready",
                    changes="map",
                    checks="ok",
                    limitations="local",
                ),
                self.r + "/" + key,
            ),
        )
        if reproduce:
            rivals = []
            audits = []
            for i in range(2):
                rivals.append(self.claim("adversary_")[0])
                audit, blind = self.claim("audit_")
                self.assertIn(f"row {i}", blind)
                self.assertNotIn(f"row {1 - i}", blind)
                audits.append(audit)
            for audit in reversed(audits):
                self.finish(
                    audit, dict(summary="audit", files={"experiment.py": "print(1)"})
                )
            for _ in audits:
                replay, _ = self.claim("replay_")
                self.finish(replay, "PASS\nMETRIC delta " + str(int(replay[-1]) - 1))
            for rival in rivals:
                self.finish(rival, "Challenge")
        judges = [self.claim("judge_") for _ in jobs]
        for j, prompt in reversed(judges):
            self.assertIn("lane" + str(int(j[-1]) - 1), prompt)
            self.finish(
                j,
                dict(
                    decision="supported" if j == "judge_1" else "rejected",
                    evidence="negative " + j,
                    next="pivot",
                    revisit="none",
                ),
            )
        self.assertEqual(len(self.get()["last_wave"]), 3)
        self.assertEqual(next(iter(self.get()["archive"].values()))["trial"], "trial_1")
        notes = [v["revision"] for v in self.get()["portfolio"].values() if "revision" in v]
        self.assertEqual(len(notes), 1)
        self.assertIn("negative judge_2", notes[0])
        if reproduce:
            self.assertEqual(
                sum(x["replay"] is True for x in self.get()["last_wave"]), 2
            )
        self.assertNotIn("batch", self.get())
        self.assertIn("negative judge_2", self.claim("director_")[1])
        self.assertIsNone(app.claim())
