import concurrent.futures
import json
from pathlib import Path
import tempfile
import time
import unittest
from unittest.mock import patch

import app
import controls
import experiment
import providers
from plans import template, validate


class ControlsTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name)
        for name, val in [("ROOT", self.path), ("PROJECTS", self.path), ("LIVE", True)]:
            obj = patch.object(app, name, val)
            obj.start()
            self.addCleanup(obj.stop)
        app.init()

    def test_dynamic_draft(self):
        with patch.object(
            app, "invoke", return_value=json.dumps(template("Single task", "claude"))
        ) as invoke:
            nodes = app.api(
                dict(
                    op="plan",
                    planner="antigravity",
                    goal="Summarize",
                    src="private notes",
                )
            )
            self.assertEqual(invoke.call_args.args[0], "antigravity")
            self.assertNotIn("private notes", invoke.call_args.args[1])
            self.assertEqual(nodes[0]["worker"], "auto")
            self.assertEqual(app.state(None)["runs"], [])
        with patch.object(app, "LIVE", False):
            for goal, count in [
                ("Summarize this", 1),
                ("Compare two options", 3),
                ("Build a calculator", 2),
            ]:
                nodes = app.api(dict(op="plan", goal=goal))
                self.assertEqual(len(nodes), count)
                self.assertTrue(all(n["worker"] == "auto" for n in nodes))
        with patch.object(app, "invoke", return_value='[{"id":"bad"}]'):
            with self.assertRaises(ValueError):
                app.api(dict(op="plan", goal="x"))

    def test_budget(self):
        r = app.create(
            "goal",
            "",
            template("Research & implement", "claude"),
            settings={"limit": 1},
        )
        with concurrent.futures.ThreadPoolExecutor(4) as pool:
            jobs = [j for j in pool.map(lambda _: app.claim(), range(4)) if j]
        self.assertEqual(len(jobs), 1)
        self.assertEqual(app.state(r)["run"]["state"], "paused")
        self.assertEqual(app.state(r)["controls"]["used"], 1)
        with self.assertRaises(ValueError):
            app.api(dict(op="raise_limit", limit=2, r=r))
        app.init()
        app.api(dict(op="raise_limit", limit=2, r=r, confirmed=True))
        app.api(dict(op="resume", r=r))
        self.assertIsNotNone(app.claim())
        self.assertEqual(app.state(r)["controls"]["used"], 2)

    def test_audit(self):
        r = app.create(
            "goal",
            "",
            template("Research"),
            settings={"limit": 2, "audit": "antigravity", "interval": 1, "count": 2},
        )

        def publish(k):
            app.api(dict(op="submit", r=r, k=k, text=k + " observation"))

        publish("scope")
        self.assertIsNone(app.claim())
        with patch("controls.time.time", return_value=time.time() + 100):
            job = app.claim()
            self.assertEqual(job[2:4], ("audit", "antigravity"))
            self.assertIn("scope observation", job[-1])
            self.assertIsNone(app.claim())
            with app.db() as c:
                app.audit_result(c, r, job[1], "findings", "done")
        with patch("controls.time.time", return_value=time.time() + 200):
            self.assertIsNone(app.claim())
            publish("null")
            self.assertEqual(app.claim()[1], 2)
            app.init()
            self.assertEqual(app.state(r)["audits"][0]["state"], "interrupted")
            self.assertEqual(app.state(r)["controls"]["used"], 2)

    def test_workspace(self):
        d = dict(
            op="start",
            goal="g",
            src="",
            nodes=template("Single task"),
            project="test-repo",
            controls={"workspace": True},
        )
        with self.assertRaises(ValueError):
            app.api(d)
        r = app.api(dict(d, approve_workspace=True))
        root = self.path / "test-repo"
        self.assertTrue((root / ".git").is_dir())
        app.api(
            dict(
                op="submit",
                r=r,
                k="deliver",
                text=json.dumps(dict(summary="s", files={"a/b": "ok"})),
            )
        )
        self.assertEqual((root / "deliver/a/b").read_text(), "ok")
        with self.assertRaises(ValueError):
            app.api(dict(d, approve_workspace=True))
        self.assertEqual((root / "deliver/a/b").read_text(), "ok")

    def test_providers(self):
        for card in providers.CARDS.values():
            w = card["worker"]
            validate(template("Single task", w))
            env = {}
            args, msg = providers.prepare(w, "binary", "reply", "hello", env, 25)
            self.assertIn(w.split(":", 1)[1], args)
            if w.startswith("antigravity"):
                self.assertIn("--sandbox", args)
                self.assertEqual(json.loads(msg)["message"]["content"], "hello")
                self.assertEqual(
                    providers.decode(
                        w,
                        None,
                        '{"event":"result","result":{"status":"SUCCESS","response":"yes"}}',
                    ),
                    "yes",
                )
            if w.startswith("opencode"):
                self.assertEqual(
                    json.loads(env["OPENCODE_CONFIG_CONTENT"])["permission"]["*"],
                    "deny",
                )
                self.assertEqual(
                    providers.decode(w, None, '{"type":"text","part":{"text":"hi"}}'),
                    "hi",
                )
            if w.startswith("claude"):
                self.assertIn("0.25", args)
        self.assertFalse(providers.valid("opencode:--server"))
        with self.assertRaises(ValueError):
            providers.decode(
                "antigravity", None, '{"event":"result","result":{"status":"ERROR"}}'
            )

    @unittest.skipUnless(experiment.available(), "macOS only")
    def test_stop(self):
        key = ("r", "k")
        with concurrent.futures.ThreadPoolExecutor() as pool:
            f = pool.submit(
                experiment.run,
                json.dumps(
                    dict(summary="loop", files={"experiment.py": "while True: pass"})
                ),
                30,
                key,
            )
            for _ in range(100):
                if key in experiment.running:
                    break
                time.sleep(0.01)
            experiment.stop(key)
            self.assertTrue(f.result(timeout=2).startswith("FAIL"))
            self.assertNotIn(key, experiment.running)
