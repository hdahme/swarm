import tempfile, unittest, concurrent.futures
from pathlib import Path
import app
from plans import template, validate


class SwarmTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.old = app.ROOT
        self.addCleanup(setattr, app, "ROOT", self.old)
        app.ROOT = Path(temp.name)
        app.init()

    def test_organize_preserves_execution(self):
        r = app.create("Example", "", template("Single task"))
        before = app.state(r)["run"]
        for folder in ("resolved", "hidden", "inbox"):
            app.api(dict(op="organize", r=r, folder=folder))
            state = app.state(r, sidebar=True)
            self.assertEqual(state["requests"][0].get("folder", "inbox"), folder)
            self.assertEqual(state["run"], before)
        for key, folder in [(r, "delete"), ("missing", "resolved")]:
            with self.assertRaises(ValueError):
                app.api(dict(op="organize", r=key, folder=folder))

    def test_validation(self):
        for name in app.GOALS:
            validate(template(name))
        for deps in [["memo"], ["missing"], ["intake", "intake"]]:
            nodes = template("Diligence")
            nodes[0]["after"] = deps
            with self.assertRaises(ValueError):
                validate(nodes)

    def test_local_default(self):
        with self.assertRaises(ValueError):
            app.create("test", "data", template("Research", "codex"))

    def test_project_save(self):
        with patch.object(app, "PROJECTS", app.ROOT):
            r = app.create(
                "Document", "", template("Single task"), project="launch-guide"
            )
            self.assertEqual(app.state(r)["run"]["project"], "launch-guide")
            app.api(
                dict(
                    op="submit",
                    r=r,
                    k="deliver",
                    text=json.dumps(
                        dict(summary="Doc", files={"docs/README.md": "Launch"})
                    ),
                )
            )
            req = dict(op="save_project", r=r, k="deliver", project="launch-guide")
            with self.assertRaises(ValueError):
                app.api(req)
            req["confirmed"] = True
            path = Path(app.api(req))
            self.assertEqual((path / "docs/README.md").read_text(), "Launch")
            for name in ("launch-guide", "../escape", "/tmp", ".git", "a/b"):
                with self.assertRaises(ValueError):
                    app.api(dict(req, project=name))
            self.assertEqual(app.state(r)["events"][0]["t"], "project saved")

    def test_parallel(self):
        r = app.create("", "", [], "demo")

        def race():
            with concurrent.futures.ThreadPoolExecutor(6) as ex:
                return [x for x in ex.map(lambda _: app.claim(), range(6)) if x]

        first = race()
        self.assertEqual(len(first), 1)
        with app.db() as c:
            app.finish(c, r, "intake", "verified")
        self.assertEqual({x[1] for x in race()}, {"market", "metrics", "counter"})
        app.init()
        s = app.state(r)
        self.assertEqual(s["run"]["state"], "paused")
        self.assertEqual(sum(x["state"] == "failed" for x in s["tasks"]), 3)

    def test_manual(self):
        r = app.create("test", "S1", template("Diligence"))

        def send(k):
            app.api(dict(op="submit", r=r, k=k, text=k + " result"))

        send("intake")
        with self.assertRaises(ValueError):
            send("intake")
        send("market")
        with self.assertRaises(ValueError):
            send("thesis")
        send("metrics")
        self.assertIn("metrics result", app.state(r)["tasks"][4]["prompt"])
        for k in ["thesis", "counter", "review", "memo"]:
            send(k)
        self.assertEqual(app.state(r)["run"]["state"], "complete")
        self.assertEqual(sum(e["t"] == "received" for e in app.state(r)["events"]), 11)


from unittest.mock import patch
import json, zipfile, io, os


class ProviderTests(unittest.TestCase):
    def test_end_to_end(self):
        with (
            tempfile.TemporaryDirectory() as tmp,
            patch.object(app, "ROOT", Path(tmp)),
            patch.object(app, "LIVE", True),
        ):
            app.init()
            for worker in ("claude", "codex"):
                stub = Path(tmp) / worker
                stub.write_text("""#!/usr/bin/env python3
import sys,json,pathlib
s=sys.stdin.read()
if 'As the Swarm planner' in s:
 out=json.dumps([dict(id='first',role='First',task='think',after=[],worker='manual'),dict(id='deliver',role='Last',task='build',after=['first'],worker='manual')])
elif 'Role: First' in s:out='unique-evidence-123'
else:
 assert 'unique-evidence-123' in s
 out=json.dumps(dict(summary='test',files={'src/example.py':'print(42)','README.md':'Read me'}))
if '-o' in sys.argv:pathlib.Path(sys.argv[sys.argv.index('-o')+1]).write_text(out)
else:print(out)
""")
                stub.chmod(0o700)
            with patch.dict(os.environ, {"PATH": tmp + ":" + os.environ["PATH"]}):
                plan = app.api(dict(op="plan", goal="unusual problem"))
                plan[0]["worker"] = "codex"
                plan[1]["worker"] = "claude"
                with self.assertRaises(ValueError):
                    app.api(dict(op="start", goal="build", src="", nodes=plan))
                run = app.api(
                    dict(op="start", goal="build", src="", nodes=plan, confirmed=True)
                )
                for i in range(2):
                    r, k, m, w, q = app.claim()
                    answer = app.invoke(w, q)
                    with app.db() as c:
                        app.finish(c, r, k, answer)
                self.assertEqual(app.state(run)["run"]["state"], "complete")
                file = app.api(dict(op="download", r=run, k="deliver"))
                with zipfile.ZipFile(io.BytesIO(file)) as zip_:
                    self.assertEqual(zip_.read("src/example.py"), b"print(42)")

    def test_no_traversal(self):
        for name in ("../secret", "/tmp/x", "a/../b", ".env", "c:\\bad"):
            self.assertIsNone(
                app.parse(json.dumps(dict(summary="s", files={name: "hi"})))
            )


class ReviewTests(unittest.TestCase):
    setUp = SwarmTest.setUp

    def start(self, **kwargs):
        config = dict(
            worker="manual",
            rounds=1,
            criteria="Include the launch instructions",
            files={"README.md": "Run ./run"},
        )
        config.update(kwargs)
        return app.api(
            dict(
                op="start",
                goal="Document Swarm",
                src="",
                nodes=template("Single task"),
                review=config,
            )
        )

    def send(self, k, text):
        app.api(dict(op="submit", r=self.r, k=k, text=text))
        return app.state(self.r)

    def test_documentation_repair(self):
        self.r = self.start()
        draft = json.dumps(dict(summary="Draft", files={"README.md": "Run python"}))
        s = self.send("deliver", draft)
        self.assertIn("content mismatch", s["tasks"][-1]["prompt"])
        with self.assertRaises(ValueError):
            self.send("swarm_review_0", "looks good")
        s = self.send(
            "swarm_review_0",
            json.dumps(
                dict(
                    decision="revise",
                    evidence="Missing launcher",
                    investigate="Which launcher is required?",
                )
            ),
        )
        self.assertEqual([t["state"] for t in s["tasks"][-2:]], ["ready", "waiting"])
        app.init()
        app.api(dict(op="resume", r=self.r))
        s = self.send("swarm_probe_1", "Use ./run")
        self.assertIn("Use ./run", s["tasks"][-1]["prompt"])
        self.assertIn("Deliverable instructions", s["tasks"][-1]["prompt"])
        self.send(
            "swarm_revision_1",
            json.dumps(dict(summary="Fixed", files={"README.md": "Run ./run"})),
        )
        s = self.send(
            "swarm_review_1",
            json.dumps(dict(decision="pass", evidence="Launcher matches")),
        )
        self.assertEqual(s["review"]["status"], "passed")
        self.assertEqual(s["tasks"][0]["output"], draft)
        self.assertEqual(s["run"]["state"], "complete")
        self.assertEqual(s["comparisons"][0]["initial"], 1)
        self.start(criteria="Different")
        self.start()
        self.assertEqual(len(app.state(self.r)["comparisons"]), 2)

    def test_check_veto_and_stop(self):
        self.r = self.start()
        for i, k in enumerate(["deliver", "swarm_revision_1"]):
            self.send(k, "no files")
            s = self.send(
                f"swarm_review_{i}", '{"decision":"pass","evidence":"claimed"}'
            )
        self.assertEqual(s["review"]["status"], "unresolved")
        self.assertEqual(len(s["tasks"]), 4)
        self.assertEqual(s["run"]["state"], "complete")

    def test_limits(self):
        for options in [
            dict(rounds=4),
            dict(files={"../bad": None}),
            dict(worker="claude"),
        ]:
            with self.assertRaises(ValueError):
                self.start(**options)
        self.r = self.start(rounds=0)
        self.send("deliver", "missing")
        s = self.send("swarm_review_0", '{"decision":"revise","evidence":"missing"}')
        self.assertEqual(len(s["tasks"]), 2)

    def test_human_gate(self):
        self.r = self.start(testing=True)
        candidate = json.dumps(dict(summary="Doc", files={"README.md": "Run ./run"}))
        s = self.send("deliver", candidate)
        self.assertEqual(s["review"]["status"], "awaiting tests")
        with self.assertRaises(ValueError):
            self.send("swarm_test_0", "PASS")
        s = self.send("swarm_test_0", "FAIL\nCould not launch")
        self.assertIn("Could not launch", s["tasks"][-1]["prompt"])
        s = self.send("swarm_review_0", '{"decision":"pass","evidence":"looks fine"}')
        self.assertIn("Could not launch", s["tasks"][-1]["prompt"])
        self.send("swarm_revision_1", candidate)
        self.send("swarm_test_1", "PASS\nServer started")
        s = self.send(
            "swarm_review_1", '{"decision":"pass","evidence":"Server started"}'
        )
        self.assertEqual(s["review"]["status"], "passed")

    def test_design_handoff(self):
        self.r = app.create("Study", "", template("Research & implement"))
        for key in ["hypothesis", "alternative", "request"]:
            s = self.send(key, key + " report")
        self.assertEqual(s["mailbox"][0]["status"], "pending reply")
        with self.assertRaises(ValueError):
            self.send("ack", "premature")
        s = self.send("reply", "BLOCKED\nNeed evidence")
        self.assertEqual(s["mailbox"][0]["status"], "pending acknowledgment")
        app.init()
        app.api(dict(op="resume", r=self.r))
        s = self.send("ack", "Defer until available")
        self.assertEqual(s["mailbox"][0]["status"], "acknowledged")
        self.assertEqual(s["run"]["state"], "paused")
        with self.assertRaises(ValueError):
            self.send("deliver", "ignored")
        app.api(dict(op="resume", r=self.r))
        with self.assertRaises(ValueError):
            self.send("reply", "overwrite")
        self.assertIn("Defer until available", app.state(self.r)["tasks"][-1]["prompt"])

    @unittest.skipUnless(app.experiment.available(), "macOS only")
    def test_experiment_repair(self):
        req = dict(
            op="start",
            goal="Sum",
            src="",
            nodes=template("Single task"),
            review=dict(
                worker="manual",
                criteria="Sum correctly",
                files={},
                rounds=1,
                execute=True,
                handoff=True,
            ),
        )
        with self.assertRaises(ValueError):
            app.api(req)
        with self.assertRaises(ValueError):
            validate(template("Single task", "experiment"))
        self.r = app.api(dict(req, approve_execution=True))
        for i, code in enumerate(
            ["assert False", "from calc import add;print(add(1,2))"]
        ):
            key = "deliver" if not i else "swarm_revision_1"
            self.send(
                key,
                json.dumps(
                    dict(
                        summary="sum",
                        files={
                            "experiment.py": code,
                            "calc.py": "def add(a,b): return a+b",
                        },
                    )
                ),
            )
            run, k, _, w, q = app.claim()
            self.assertEqual(w, "experiment")
            outcome = app.experiment.run(q)
            self.assertTrue(outcome.startswith("PASS" if i else "FAIL"), outcome)
            with app.db() as c:
                app.finish(c, run, k, outcome)
            s = self.send(
                f"swarm_review_{i}",
                '{"decision":"pass","evidence":"claimed","investigate":"Check sum"}',
            )
            self.assertEqual(s["mailbox"][-1]["status"], "pending acknowledgment")
            self.assertIn("Python exit", s["tasks"][-1]["prompt"])
            s = self.send(f"swarm_ack_{i}", "Disposition with evidence")
            if not i:
                self.assertEqual(s["review"]["status"], "revising")
                s = self.send("swarm_probe_1", "Confirmed")
                self.assertIn("Disposition with evidence", s["tasks"][-1]["prompt"])
        self.assertEqual(s["review"]["status"], "passed")
        self.assertEqual(s["run"]["state"], "complete")
        self.assertEqual(s["comparisons"][0]["calls"], 0)
        self.assertEqual([t["status"] for t in s["mailbox"]], ["acknowledged"] * 2)

    @unittest.skipUnless(app.experiment.available(), "macOS only")
    def test_experiment_limits(self):
        for code in [
            "open('/etc/hosts').read()",
            "open('output','w')",
            "import subprocess; subprocess.run(['/bin/true'])",
            "import socket;socket.socket().bind(('127.0.0.1',0))",
        ]:
            output = app.experiment.run(
                json.dumps(
                    dict(
                        summary="test",
                        files={"experiment.py": code + ";print('allowed')"},
                    )
                )
            )
            self.assertIn("PermissionError", output)

    def test_automatic_handoff(self):
        with patch.object(app, "LIVE", True):
            config = dict(
                worker="claude",
                rounds=1,
                criteria="Include README",
                files={"README.md": None},
            )
            args = dict(
                op="start",
                goal="Document",
                src="",
                nodes=template("Single task"),
                review=config,
            )
            with self.assertRaises(ValueError):
                app.api(args)
            args["nodes"][0]["worker"] = "codex"
            r = app.api(dict(args, confirmed=True))
            for worker, response in [
                ("codex", "missing"),
                ("claude", '{"decision":"revise","evidence":"missing README"}'),
                ("codex", '{"summary":"Docs","files":{"README.md":"Run ./run"}}'),
                ("claude", '{"decision":"pass","evidence":"README includes launcher"}'),
            ]:
                run, key, _, provider, prompt = app.claim()
                self.assertEqual((run, provider), (r, worker))
                self.assertEqual(
                    "Deliverable instructions" in prompt, worker == "codex"
                )
                with app.db() as c:
                    app.finish(c, r, key, response)
            self.assertIsNone(app.claim())
            self.assertEqual(app.state(r)["review"]["status"], "passed")
            self.assertEqual(app.state(r)["comparisons"][0]["calls"], 4)


if __name__ == "__main__":
    unittest.main()
