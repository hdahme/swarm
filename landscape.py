"""Evidence and experiment selection within a mission's persisted policy."""

import json


def select(portfolio, tests):
    """Choose the cheapest falsifier, breaking ties by pairwise separation."""
    if not isinstance(tests, list) or len(tests) > 8:
        raise ValueError("Supply up to eight comparisons")
    best = None
    for test in tests:
        if not isinstance(test, dict):
            raise ValueError("Expected comparison object")
        a, b, cost, protocol, yes, left, right = (
            test.get(k) for k in ("idea", "rival", "cost", "protocol", "event", "p", "q")
        )
        if not (
            all(isinstance(s, str) and s.strip() for s in (a, b, protocol, yes))
            and len(protocol) <= 8500 and len(yes) <= 500
            and a != b
            and all(portfolio.get(i, {}).get("state") == "proposed" for i in (a, b))
            and type(cost) is int and 1 <= cost <= 5
            and all(type(v) is int and 0 <= v <= 100 for v in (left, right))
        ):
            raise ValueError("Invalid comparison, use two distinct untested proposals")
        gap = abs(left - right)
        purpose = test.get("purpose")
        if purpose not in ("falsify", "support", "reviewer"):
            raise ValueError("Classify each comparison as falsify, support or reviewer")
        if purpose != "falsify":
            continue
        rank = (-cost, gap)
        if gap and (best is None or rank > best[0]):
            best = rank, test
    if best:
        return best[1]
    if tests:
        raise ValueError("Supply a discriminating falsifier or explore another question")


def retire(policy, idea):
    """A reopened elite can lose its place after a later review."""
    archive = policy.get("archive", {})
    for cell, elite in list(archive.items()):
        if elite["idea"] == idea:
            del archive[cell]
    policy["portfolio"][idea].pop("revision", None)


def learn(policy, record):
    item = policy["portfolio"][record["idea"]]
    if record["decision"] in ("kill", "narrower"):
        retire(policy, record["idea"])
        return
    if record["decision"] != "supported":
        label = "Contradicted prediction" if record["decision"] == "rejected" else "Unresolved prediction"
        note = (f'{label} — {item["prediction"][:240]}\n'
                f'Observation — {record["evidence"][:320]}\nRevision — {record["next"][:320]}')
        record["revision"] = item["revision"] = note
        return

    if (policy.get("reproduce") or policy.get("audit_target")) and not record["verified"]:
        return
    if policy["checks"] or policy["report_status"] != "ready":
        return
    family = item.get("family") or item["mechanism"]
    cell = json.dumps([" ".join(family.casefold().split()), item.get("cost", "unknown")])
    archive = policy.setdefault("archive", {})
    prior = archive.get(cell)
    elite = {key: record[key] for key in ("idea", "trial", "verified", "quality")}
    elite.update(mechanism=item["mechanism"][:200], evidence=record["evidence"][:400],
                 prediction=item["prediction"][:240], metric=policy.get("metric"))
    if not prior or (elite["verified"], elite["quality"]) > (prior["verified"], prior["quality"]):
        archive[cell] = elite


def seed(policy, slot):
    archive = policy.get("archive", {})
    if archive:
        cells = sorted(archive)
        return archive[cells[((policy["waves"] - 2) * policy["width"] + slot) % len(cells)]]
