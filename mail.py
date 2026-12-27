"""Read handoffs and publish manual task responses through the running local server."""

import argparse
import http.client
import json
import os
import re
import sys


def api(op, **args):
    client = http.client.HTTPConnection(
        "127.0.0.1", int(os.getenv("PORT", "8765")), timeout=10
    )
    try:
        client.request("GET", "/")
        page = client.getresponse().read().decode()
        token = re.search(r'"X-Swarm": "([0-9a-f]+)"', page)
        if not token:
            raise ValueError("Swarm dashboard unavailable")
        client.request(
            "POST",
            "/api",
            json.dumps(dict(op=op, **args), ensure_ascii=False).encode(),
            {"X-Swarm": token[1], "Content-Type": "application/json"},
        )
        response = client.getresponse()
        value = json.load(response)
        if response.status != 200:
            raise ValueError(value["error"])
        return value
    finally:
        client.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "action",
        choices=[
            "runs",
            "check",
            "read",
            "submit",
            "reply",
            "ack",
            "checkpoint",
            "resume",
        ],
    )
    parser.add_argument("run", nargs="?")
    parser.add_argument("task", nargs="?")
    parser.add_argument(
        "--retry-interrupted",
        action="store_true",
        help="On resume, retry interrupted tasks. This may repeat charges or rerun experiments.",
    )
    a = parser.parse_args()
    if a.action == "runs":
        for r in api("state")["runs"]:
            print(r["id"], r["state"], r["goal"])
        return
    if not a.run:
        parser.error("Specify a run ID")
    if a.action == "checkpoint":
        print("Database copied", api("checkpoint", r=a.run))
        return
    if a.action == "resume":
        api("resume", r=a.run, retry_interrupted=a.retry_interrupted)
        print("Resumed", a.run)
        return
    data = api("state", r=a.run)
    if a.action == "check":
        print(data["run"]["state"])
        for thread in data["mailbox"]:
            print(
                thread["subject"],
                thread["status"],
                *(v for v in (thread["request"], thread["reply"], thread["ack"]) if v),
            )
        for t in data["tasks"]:
            if t["state"] in ("ready", "running", "failed"):
                print(t["id"], t["worker"], t["state"])
        return
    task = next((t for t in data["tasks"] if t["id"] == a.task), None)
    if not task:
        parser.error("Specify a task ID from check")
    if a.action == "read":
        print(task.get("prompt") or task["output"] or task["state"])
        return
    if not task.get("prompt"):
        parser.error("Only ready manual tasks accept submissions")
    if a.action == "ack" and not (a.task == "ack" or a.task.startswith("swarm_ack_")):
        parser.error("Expected an acknowledgment task")
    if a.action == "reply" and not (
        a.task == "reply" or a.task.startswith("swarm_review_")
    ):
        parser.error("Expected a review task")
    api("submit", r=a.run, k=a.task, text=sys.stdin.read(64001))
    print("Published", a.task)


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError) as error:
        sys.exit(str(error))
