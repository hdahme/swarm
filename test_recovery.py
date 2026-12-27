import os
from pathlib import Path
import sqlite3
import subprocess
import sys
import tempfile
import time
import unittest
from unittest.mock import patch

import app
import checkpoints
from plans import template


class RecoveryTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        change = patch.object(app, "ROOT", self.root)
        change.start()
        self.addCleanup(change.stop)
        app.init()

    def test_crash_and_resume(self):
        proc = subprocess.Popen(
            [sys.executable, "app.py"],
            cwd=app.BASE,
            env=dict(os.environ, SWARM_HOME=str(self.root), PORT="0"),
            stdout=subprocess.PIPE,
        )
        try:
            self.assertTrue(proc.stdout.readline())
            proc.stdout.close()
            run = app.create("", "", [], "demo")
            deadline = time.monotonic() + 10
            while time.monotonic() < deadline:
                s = app.state(run)
                if sum(t["state"] == "running" for t in s["tasks"]) == 3:
                    break
                time.sleep(0.05)
            else:
                self.fail("parallel claims missing")
        finally:
            proc.kill()
            proc.wait()
        app.init()
        app.init()
        s = app.state(run)
        self.assertEqual(s["run"]["state"], "paused")
        self.assertEqual(
            s["checkpoint"]["interrupted"], ["counter", "market", "metrics"]
        )
        self.assertIsNone(app.claim())
        app.api(dict(op="resume", r=run, retry_interrupted=True))
        while job := app.claim():
            r, k, *_ = job
            with app.db() as c:
                app.finish(c, r, k, app.DEMO[k])
        s = app.state(run)
        self.assertEqual(s["run"]["state"], "complete")
        self.assertEqual(s["tasks"][0]["attempt"], 1)
        self.assertEqual(len([e for e in s["events"] if e["t"] == "received"]), 11)
        self.assertEqual(s["checkpoint"]["interrupted"], [])

    def test_saved_response(self):
        r = app.create("", "", [], "demo")
        app.claim()
        with app.db() as c:
            c.execute(
                "insert into pending_results values(?,?,?)",
                (r, "intake", "already paid for"),
            )
        app.init()
        app.init()
        s = app.state(r)
        self.assertEqual(s["tasks"][0]["output"], "already paid for")
        self.assertEqual(s["checkpoint"]["interrupted"], [])
        self.assertEqual(sum(t["state"] == "ready" for t in s["tasks"]), 3)
        self.assertEqual(sum(e["t"] == "received" for e in s["events"]), 4)

    def test_manual_draft_and_copy(self):
        r = app.create("g", "", template("Single task"))
        app.api(dict(op="draft", r=r, k="deliver", text="in progress"))
        app.api(dict(op="checkpoint", r=r))
        app.init()
        self.assertEqual(app.state(r)["tasks"][0]["draft"], "in progress")
        app.api(dict(op="resume", r=r))
        app.api(dict(op="submit", r=r, k="deliver", text="finished"))
        checkpoints.backup(self.root)
        for name, expected in [("latest", 0), ("previous", 1)]:
            with sqlite3.connect(self.root / "checkpoints" / (name + ".db")) as c:
                self.assertEqual(
                    c.execute("pragma integrity_check").fetchone()[0], "ok"
                )
                self.assertEqual(
                    c.execute("select count(*) from drafts").fetchone()[0], expected
                )
