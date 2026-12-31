"""Per-hypothesis review obligations persisted in the mission portfolio."""

AUTHOR = """
For test, include responses for the actual selected idea's pending objections.
Each object has id, action (experiment or deletion), and detail specifying the new
test and stop rule or exactly what you removed. Implement every response in the
protocol. Use [] when none apply or when leaving this idea. You cannot sign off.
"""
REVIEW = """
List new blocking objections individually in objections (array of strings).
For each pending_objection supply a signoffs object with id, verdict (accept or
reject), and evidence citing the actual change or result. Independently verify
each response. Never accept an acknowledgement. At design time accept an experiment
only to authorize its execution. At judgment verify the observed outcome against
the promised test before accepting. Reject unresolved items and withhold approval
or support. Use empty arrays when applicable. Kill or narrower abandons the idea.
"""


def pending(item):
    return {key: row for key, row in item.get("objections", {}).items()
            if row["status"] in ("open", "testing")}


def indexed(rows, expected, field, choices, detail):
    if not isinstance(rows, list) or len(rows) != len(expected):
        raise ValueError("Answer every pending objection exactly once")
    result = {}
    for row in rows:
        if not isinstance(row, dict):
            raise ValueError("Expected objection response object")
        key = row.get("id")
        if (not isinstance(key, str) or key not in expected or key in result
                or row.get(field) not in choices or not isinstance(row.get(detail), str)
                or not 0 < len(row[detail].strip()) <= 2000):
            raise ValueError("Invalid objection ID, action or evidence")
        result[key] = {field: row[field], detail: row[detail].strip()}
    return result


def respond(item, raw, task):
    active = pending(item)
    answers = indexed(raw.get("responses", []), active, "action",
                      ("experiment", "deletion"), "detail")
    for key, answer in answers.items():
        active[key]["response"] = dict(answer, task=task)
        active[key]["history"].append(active[key]["response"])


def review(item, raw, task, worker):
    active = pending(item)
    decision = raw["decision"]
    if any(row["reviewer"] != worker for row in active.values()):
        raise ValueError("Original reviewer required")
    if decision in ("kill", "narrower"):
        for row in active.values():
            row.update(status="abandoned", closed_by=task)
        return
    issues = raw.get("objections", [])
    if (not isinstance(issues, list) or len(issues) > 12
            or any(not isinstance(s, str) or not 0 < len(s.strip()) <= 2000 for s in issues)):
        raise ValueError("Supply up to twelve individual objections")
    checks = indexed(raw.get("signoffs", []), active, "verdict", ("accept", "reject"), "evidence")
    passing = decision in ("approve", "supported")
    if passing and (issues or any(x["verdict"] != "accept" for x in checks.values())):
        raise ValueError("Unresolved objections block approval")
    if not passing and not issues and all(x["verdict"] == "accept" for x in checks.values()):
        raise ValueError("Identify each blocking objection")
    if any("response" not in row for row in active.values()):
        raise ValueError("The author must respond before sign-off")
    for key, row in active.items():
        check = checks[key]
        row["history"].append(dict(check, task=task, reviewer=worker))
        if check["verdict"] == "reject":
            row["status"] = "open"
        elif task.startswith("challenge_") and row["response"]["action"] == "experiment":
            row["status"] = "testing" if passing else "open"
        else:
            row.update(status="closed", closed_by=task)
    for i, issue in enumerate(issues, 1):
        item.setdefault("objections", {})[f"{task}.{i}"] = dict(
            issue=issue.strip(), reviewer=worker, status="open", history=[])
