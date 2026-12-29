"""Read-only retrospective. Mentions locate evidence for review, never prove coverage."""
import argparse
import json
import os
from pathlib import Path
import re
import sqlite3

from missions import design_history


def audit(db, run, terms):
    row = db.execute("select goal,src from runs where id=?", (run,)).fetchone()
    if not row:
        raise ValueError("Unknown run")
    patterns = [re.compile(r"(?<!\w)" + re.escape(t) + r"(?!\w)", re.I) for t in terms]
    stages = {k: {"completed": 0, "matches": []} for k in
              ("brief", "survey", "idea", "director", "challenge", "trial", "judge")}
    def record(stage, key, body):
        item = stages[stage]
        item["completed"] += 1
        if any(p.search(body) for p in patterns):
            item["matches"].append(key)
    record("brief", "goal and source packet", "\n".join(x or "" for x in row))
    selected = []
    for key, output in db.execute(
            "select k,output from tasks where r=? and state='done' order by rowid", (run,)):
        stage = key.partition("_")[0]
        if stage in stages:
            record(stage, key, output)
        if stage == "director":
            try:
                decision = json.loads(output)
                if decision["action"] == "test":
                    selected.append(decision["idea"])
            except (KeyError, ValueError, TypeError):
                continue
    return dict(stages=stages, director_test_choices=selected, design_reviews=design_history(db,run))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run")
    parser.add_argument("terms", nargs="+")
    args = parser.parse_args()
    path = Path(os.environ.get("SWARM_HOME", Path(__file__).parent/".local"))/"state.db"
    with sqlite3.connect(path.resolve().as_uri()+"?mode=ro",uri=True) as db:
        print(json.dumps(audit(db,args.run,args.terms),indent=2))
