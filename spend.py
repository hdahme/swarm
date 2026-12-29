"""Mission estimates, in cents. Rates are planning allowances, not billing data."""

import json
import math

MODEL = 500
TRIAL = 2000


def charge(receipt):
    if type(receipt.get("usd")) in (int, float) and 0 <= receipt["usd"] < 1e6:
        return "reported", math.ceil(receipt["usd"] * 100)
    a, b = receipt.get("input_tokens"), receipt.get("output_tokens")
    if all(type(n) is int and n >= 0 for n in (a, b)) and a + b:
        # Internal $10/$50 per million, without cache discounts.
        return "tokens", math.ceil((a + 5 * b) / 1000)
    return "unknown", MODEL


def enable(c, r, cfg, cap, event):
    if type(cap) is not int or not 1 <= cap <= 100000000:
        raise ValueError("Set a positive estimated budget in whole cents")
    if "spend" in cfg:
        raise ValueError("Mission already has a spending budget")
    if c.execute("select 1 from tasks where r=? and state='running'", (r,)).fetchone():
        raise ValueError(
            "Wait for active reservations to settle before switching budgets"
        )
    ledger = dict(cap=cap, reported=0, tokens=0, trials=0, unknown=0)
    # Each historical dispatch was already counted as one attempt, even for maps.
    accounted = 0
    for k, t, detail in c.execute(
        "select k,t,detail from events where r=? and t in ('model usage','dispatching')",
        (r,),
    ):
        if t == "dispatching":
            spec = json.loads(
                c.execute(
                    "select spec from tasks where r=? and k=?", (r, k)
                ).fetchone()[0]
            )
            ledger["trials"] += TRIAL * (
                max(1, len(spec["after"])) if k.startswith("map_") else 1
            )
        else:
            kind, cents = charge(json.loads(detail))
            ledger[kind] += cents
        accounted += 1
    ledger["unknown"] += max(0, cfg["used"] - accounted) * MODEL
    cfg["spend"] = ledger
    event(c, r, "", "estimated spend authorized", json.dumps(ledger))


def total(ledger):
    return sum(ledger[k] for k in ("reported", "tokens", "trials", "unknown"))


def reserve(c, r, k, cfg, event, units):
    ledger = cfg["spend"]
    cost = TRIAL * units if units else MODEL
    if total(ledger) + cost > ledger["cap"]:
        # Wait for pending model receipts to release their reservations first.
        if not c.execute(
            """select 1 from tasks where r=? and state='running'
        and json_extract(spec,'$.worker') not in ('experiment','t3')""",
            (r,),
        ).fetchone():
            c.execute("update runs set state='paused' where id=?", (r,))
            event(
                c,
                r,
                k,
                "estimated spend limit reached",
                f"{total(ledger)} + {cost} > {ledger['cap']} cents",
            )
        return False
    ledger["trials" if units else "unknown"] += cost
    cfg["used"] += 1
    event(c, r, k, "estimated spend reserved", str(cost))
    return True
