"""Small, editable role graphs. A task subscribes to the outputs of its parents."""

import providers
import re, graphlib, json

TEMPLATES = {
    "Diligence": [
        (
            "intake",
            "Evidence desk",
            "Number each source and extract its claims, dates, units and gaps. Preserve provenance.",
            [],
        ),
        (
            "market",
            "Market analyst",
            "Identify buyer, alternatives, wedge and market assumptions. Separate inference from evidence.",
            ["intake"],
        ),
        (
            "metrics",
            "Metrics analyst",
            "Recompute growth, retention and concentration where possible. Flag denominator errors. Show arithmetic.",
            ["intake"],
        ),
        (
            "counter",
            "Skeptic",
            "Develop the strongest disconfirming case independently. Name a decisive falsifier.",
            ["intake"],
        ),
        (
            "thesis",
            "Thesis writer",
            "Make the strongest supported case, with source IDs, sensitivities and unknowns.",
            ["market", "metrics"],
        ),
        (
            "review",
            "Red team",
            "Challenge the thesis against the original evidence and skeptical case. Surface contradictions and unsupported numbers.",
            ["thesis", "counter", "intake"],
        ),
        (
            "memo",
            "Memo editor",
            "Write a short diligence brief with evidence IDs, countercase, unresolved questions and a next meeting agenda. Keep the decision with the user.",
            ["thesis", "review", "counter"],
        ),
    ],
    "Sourcing": [
        (
            "scope",
            "Thesis mapper",
            "Translate the goal into inclusion and exclusion rules and list all supplied companies with source IDs.",
            [],
        ),
        (
            "signal",
            "Signal scout",
            "Find companies with compelling dated evidence of traction. Cite source IDs and missing facts.",
            ["scope"],
        ),
        (
            "adjacent",
            "Adjacent scout",
            "Find overlooked companies through changes in behavior or reactions by other parties. Consider a familiar source used unconventionally. Cite supplied IDs. A snapshot cannot prove a change.",
            ["scope"],
        ),
        (
            "check",
            "Identity check",
            "Identify aliases, duplicate domains, different entities with similar names and stale claims.",
            ["scope"],
        ),
        (
            "merge",
            "Pipeline curator",
            "Combine both lists, deduplicate by company identity and retain a reason and source for each.",
            ["signal", "adjacent", "check"],
        ),
        (
            "review",
            "Contrarian",
            "Which leads only appear attractive due to missing or stale evidence? Identify one class both scouts could miss, the shared assumption, and a cheap check.",
            ["merge", "scope"],
        ),
        (
            "memo",
            "Sourcing brief",
            "Return a prioritized list, why now, source IDs, missing verification, and one next research question per lead. No outreach.",
            ["merge", "review"],
        ),
    ],
    "Research": [
        (
            "scope",
            "Question framer",
            "State a falsifiable question, primary metric, constraints and simplest baseline.",
            [],
        ),
        (
            "design",
            "Experiment lead",
            "Propose the smallest discriminating experiment, matched controls, seeds and stopping rules.",
            ["scope"],
        ),
        (
            "data",
            "Data auditor",
            "Inspect supplied data descriptions for leakage and repeated units. Define a holdout policy.",
            ["scope"],
        ),
        (
            "null",
            "Alternative hypothesis",
            "Derive an independent rival outside the supplied examples within scope. Change the observer, timing or unit of analysis. Give the cheapest discriminating test.",
            ["scope"],
        ),
        (
            "plan",
            "Protocol writer",
            "Specify a reproducible protocol including data checks, evaluation and resource limits.",
            ["design", "data"],
        ),
        (
            "review",
            "Methods reviewer",
            "Challenge shortcuts and insufficient power. Identify an assumption both explanations share, a case both miss and a cheap check. Separate missing data from negative results.",
            ["plan", "null"],
        ),
        (
            "memo",
            "Research brief",
            "Summarize the next test, disagreement, what can be learned, and human decisions. Do not claim experiments ran.",
            ["review", "plan", "null"],
        ),
    ],
}
GOALS = {
    "Diligence": "What would change our mind about a seed investment in Cinderline?",
    "Sourcing": "Find overlooked seed-stage companies building tools for industrial operators.",
    "Research": "Does text conditioning improve semantic retrieval over a deterministic baseline?",
}
SAMPLE = """Fictional demo · Cinderline, industrial maintenance software
[S1] Founder update, June: $60k MRR across 12 plants. December: $90k reported MRR across 15 plants. One customer accounts for $36k of December MRR.
[S2] December ledger: $15k of the $90k is a one-off implementation fee. No such fee in June. The account breakout is unavailable.
[S3] Two pilot managers say scheduling takes less time. No renewal data, independent interviews or time studies supplied."""
DEMO = {
    "intake": "Three fictional sources. [S1] Founder update covers plant count and reported MRR. [S2] Ledger identifies a one-off fee. [S3] Pilot feedback is qualitative. Missing: contracts, churn and account-level billing.",
    "market": "Maintenance managers are plausible users [S3]. The budget holder is unknown. Ask who replaced a spreadsheet or incumbent product, who signed and what triggered the purchase.",
    "metrics": "Reported growth: $60k → $90k, or 50% [S1]. Removing the $15k implementation fee gives $75k recurring, or 25% growth [S2]. Reported revenue per plant rises from $5k to $6k. Adjusted revenue per plant stays at $5k. Plants may share an owner.",
    "counter": "Two pilot managers report time savings [S3]. Neither supplies renewal evidence. A services-heavy rollout could look like software growth. Check a renewal and the next installation without founder support.",
    "thesis": "The strongest signal is expansion from 12 to 15 plants at steady adjusted MRR per plant [S1–S2]. A repeatable rollout could support a land-and-expand thesis. We lack independent confirmation of buyer demand [S3].",
    "review": "The $36k customer is 40% of reported December MRR [S1]. Its share of recurring revenue is unclear because we do not know who paid the $15k fee [S2]. Count distinct customers before claiming diversification.",
    "memo": "Take a follow-up meeting focused on renewal and concentration.\n\nAdjusted MRR grew 25%, half the reported rate [S1–S2]. Revenue per plant stayed flat at $5k. Plant growth could reflect one customer rolling out across locations.\n\nRequest the account-level ledger, a signed renewal and an independent buyer call. Ask which customer paid the setup fee. Two favorable pilots [S3] leave willingness to renew unresolved.",
}


def template(name, worker="manual"):
    return [
        dict(id=i, role=r, task=t, after=a, worker=worker)
        for i, r, t, a in TEMPLATES[name]
    ]


def validate(nodes, *, internal=False, branches=False):
    if not isinstance(nodes, list) or not 1 <= len(nodes) <= (100 if internal else 20):
        raise ValueError("Use 1–20 tasks.")
    g = {}
    for n in nodes:
        if not isinstance(n, dict) or set(n) != {
            "id",
            "role",
            "task",
            "after",
            "worker",
        }:
            raise ValueError("Expected id, role, task, after, worker.")
        i = n["id"]
        if (
            not isinstance(i, str)
            or not re.fullmatch("[a-z][a-z0-9_-]{0,31}", i)
            or i in g
        ):
            raise ValueError("Use unique lowercase task IDs.")
        for k, size in [("role", 60), ("task", 2500)]:
            if not isinstance(n[k], str) or not n[k].strip() or len(n[k]) > size:
                raise ValueError("Invalid " + k)
        if (
            not providers.valid(n["worker"])
            and not (internal and n["worker"] == "t3")
            and not (
                internal and n["worker"] == "experiment" and i.startswith("swarm_test_")
            )
        ):
            raise ValueError("Unknown worker.")
        a = n["after"]
        if (
            not isinstance(a, list)
            or not all(isinstance(x, str) for x in a)
            or len(set(a)) != len(a)
        ):
            raise ValueError("Invalid dependencies.")
        g[i] = a
    if any(x not in g for a in g.values() for x in a):
        raise ValueError("Missing parent task.")
    try:
        list(graphlib.TopologicalSorter(g).static_order())
    except graphlib.CycleError:
        raise ValueError("Graph contains a cycle.") from None
    if not branches and len(set(g) - {x for a in g.values() for x in a}) != 1:
        raise ValueError("Use one final synthesis task.")
    return nodes


# These workflows deliberately supply no domain-specific solution.
TEMPLATES = {
    "Discover & build": [
        (
            "brief",
            "Goal analyst",
            "Restate the goal as an observable outcome. Define constraints, baseline, available data versus data that would need to be collected, disqualifiers and criteria for comparing methods. Do not propose a solution.",
            [],
        ),
        (
            "first",
            "First principles",
            "Derive a candidate method from first principles. Explain causal mechanism, inputs, cost, smallest prototype, strongest failure case and falsifier.",
            ["brief"],
        ),
        (
            "analogy",
            "Analogy hunter",
            "Borrow a mechanism from a distant field. Design an unconventional but testable method. Specify input provenance, prototype, failure case and falsifier.",
            ["brief"],
        ),
        (
            "baseline",
            "Minimalist",
            "Create the simplest low-cost approach that might suffice. Include a manual baseline, required inputs, failure mode, and a measurable stopping rule.",
            ["brief"],
        ),
        (
            "select",
            "Method selection",
            "Compare all candidates on the original criteria. Show uncertainties, costs, and dissent. Select the smallest discriminating prototype and define acceptance tests. If inputs are missing, specify an illustrative synthetic fixture and distinguish it from evidence.",
            ["brief", "first", "analogy", "baseline"],
        ),
        (
            "challenge",
            "Adversarial review",
            "Try to disprove the selected method. Specify counterexamples, deceptive shortcuts, source and privacy risks and concrete acceptance tests.",
            ["select", "brief"],
        ),
        (
            "build",
            "Prototype author",
            "Build a self-contained working deliverable implementing the selected method. For software include runnable source and usage. For non-code work supply complete usable files in suitable text formats. Respect the critique. No external actions or embedded secrets.",
            ["select", "challenge"],
        ),
        (
            "verify",
            "Artifact reviewer",
            "Read the deliverable as a skeptical user. Trace a sample, check internal consistency, challenge assumptions, and specify exact fixes and tests. Never claim to have executed it.",
            ["build", "challenge", "select"],
        ),
        (
            "deliver",
            "Final assembly",
            "Publish the full corrected project, including all files, README with rationale, assumptions, competing approaches, usage, limitations and a validation recipe. For code include a small offline self-test with synthetic input. Avoid hidden external writes. Report untested claims honestly.",
            ["build", "verify", "select"],
        ),
    ],
    "Hypotheses": [
        (
            "frame",
            "Question framer",
            "Define the phenomenon, what is observed, what is unknown, and a prediction target. Leave explanations open.",
            [],
        ),
        (
            "mechanism",
            "Mechanism search",
            "Generate a causal explanation from first principles. Predict what should change, under what conditions and why.",
            ["frame"],
        ),
        (
            "rival",
            "Rival hypothesis",
            "Propose a counterintuitive competing hypothesis and a falsifiable prediction.",
            ["frame"],
        ),
        (
            "null",
            "Null model",
            "Explain the observations through sampling, measurement or chance. Specify a cheap negative control.",
            ["frame"],
        ),
        (
            "compare",
            "Experiment design",
            "Find the smallest test on which the explanations predict different outcomes. Write a prediction table, stop criteria and evidence requirements.",
            ["mechanism", "rival", "null"],
        ),
        (
            "deliver",
            "Research editor",
            "Deliver a hypothesis ledger and an experimental protocol in Markdown. Make disagreements and unknowns explicit.",
            ["frame", "compare", "mechanism", "rival", "null"],
        ),
    ],
    "Single task": [
        (
            "deliver",
            "Generalist",
            "Produce the requested deliverable. State assumptions concisely and include a way to verify the work.",
            [],
        )
    ],
    **TEMPLATES,
}
GOALS = {"Discover & build": "", "Hypotheses": "", "Single task": "", **GOALS}

RESEARCH = "Research & implement"
TEMPLATES[RESEARCH] = [
    (
        "hypothesis",
        "Researcher",
        "Frame a falsifiable hypothesis, baseline, measurable prediction and minimum experiment. Identify missing data and confounders.",
        [],
    ),
    (
        "alternative",
        "Rival researcher",
        "Independently propose a competing mechanism and low-cost control. Identify evidence that would distinguish them.",
        [],
    ),
    (
        "request",
        "Design request",
        "Select a method and preregister the design. Record prediction, matched baseline, controls, sampling and leakage checks, seed, metrics, limitations and stop rule. Request independent review.",
        ["hypothesis", "alternative"],
    ),
    (
        "reply",
        "Design reviewer",
        "Begin with BLOCKED on its own line if implementation needs human intervention. Otherwise begin with REVISE or ADVISE. Audit the design independently. Identify each material issue, severity and required evidence. Give concrete counterexamples. Treat unavailable evidence as missing.",
        ["request"],
    ),
    (
        "ack",
        "Design acknowledgment",
        "For each finding accept, dispute with evidence, or defer with a reason. Freeze the corrected protocol and list unresolved blockers. Where blocked restrict work to a diagnostic using labeled synthetic inputs.",
        ["request", "reply"],
    ),
    (
        "deliver",
        "Implementer",
        "Implement the acknowledged protocol as complete usable files. Include a reproducible baseline comparison, fixtures, and a lesson.md explaining predictions, assumptions, limitations and next test. Do not invent results.",
        ["request", "reply", "ack"],
    ),
]
GOALS[RESEARCH] = ""
COMMISSION = "Research & commission engineering"
TEMPLATES[COMMISSION] = TEMPLATES[RESEARCH][:4] + [
    (
        "ack",
        "Engineering brief",
        "Acknowledge the review. Write a self-contained brief with scope, constraints, "
        "baseline, acceptance tests and unresolved risks. Include necessary facts only. "
        "Do not implement. This brief goes to T3.",
        ["request", "reply"],
    ),
]
GOALS[COMMISSION] = ""


def planning_prompt(goal):
    return """As the Swarm planner, design the smallest useful dependency graph for this objective.
Start from the requested outcome. Invent specific roles and instructions only where each contributes a necessary decision or output. A direct answer, rewrite or summary usually needs just one task. For comparisons use relevant alternatives and a decision. Research may need rival explanations or evidence checks. Only include implementation, prototypes, code or tests when the requested outcome calls for them. Do not add generic stages by default.
Use parallel branches only for genuinely independent work. Pass all required evidence via direct parent IDs. End with one sink producing the requested result as one or more text files (a single answer.md is fine). Everyone receives the goal and shared source packet at execution time. You cannot see the packet now. No tools, external actions, browsing or invented evidence.
Return ONLY a JSON array of 1–12 objects. Each has exactly id (unique lowercase slug starting with a letter, max 32 characters, no swarm_ prefix), role (max 60 characters), task (max 2500 characters), after (array of parent IDs), worker (always "auto"). Do not assign providers.
Objective: """ + json.dumps(goal, ensure_ascii=False)


def draft(nodes, *, branches=False):
    if (
        not isinstance(nodes, list)
        or len(nodes) > 12
        or not all(isinstance(n, dict) for n in nodes)
    ):
        raise ValueError("Expected a graph of 1–12 tasks")
    clean = validate([dict(n, worker="manual") for n in nodes], branches=branches)
    if any(n["id"].startswith("swarm_") for n in clean):
        raise ValueError("Reserved task ID in proposal")
    return [dict(n, worker="auto") for n in clean]


def local_plan(goal):
    """Offline drafting without sending the objective anywhere."""

    def node(key, role, task, *parents):
        return dict(id=key, role=role, task=task, after=list(parents))

    if re.search(
        r"\b(summariz\w*|summaris\w*|rewrite|translate|extract|proofread)\b", goal, re.I
    ):
        nodes = [
            node(
                "answer",
                "Document editor",
                "Produce the requested text from the supplied material. Preserve meaning, qualifications and source references.",
            )
        ]
    elif re.search(r"\b(compare|choose|versus|vs|evaluate|decide)\b", goal, re.I):
        nodes = [
            node(
                "options",
                "Alternatives analyst",
                "Identify the alternatives, constraints and evidence for each.",
            ),
            node(
                "risks",
                "Independent skeptic",
                "Identify failure modes, confounders and missing information independently.",
            ),
            node(
                "decision",
                "Decision writer",
                "Compare the alternatives against the objective. Explain tradeoffs, uncertainties and the decision.",
                "options",
                "risks",
            ),
        ]
    elif re.search(
        r"\b(build|implement|program|prototype|code)\b", goal, re.I
    ) and not re.search(r"\b(no|avoid|without|not|never)\b", goal, re.I):
        nodes = [
            node(
                "criteria",
                "Requirements analyst",
                "Identify constraints, inputs and concrete acceptance checks.",
            ),
            node(
                "solution",
                "Implementer",
                "Create the requested working deliverable with usage and verification instructions.",
                "criteria",
            ),
        ]
    elif re.search(r"\b(research|investigate|hypotheses|explain why)\b", goal, re.I):
        nodes = [
            node(
                "evidence",
                "Evidence analyst",
                "Develop a supported explanation and identify what remains unknown.",
            ),
            node(
                "rival",
                "Rival analyst",
                "Find an independent competing explanation and a discriminating observation.",
            ),
            node(
                "findings",
                "Research editor",
                "Answer the objective with sources, alternatives and limitations.",
                "evidence",
                "rival",
            ),
        ]
    else:
        nodes = [
            node(
                "answer",
                "Generalist",
                "Respond directly to the requested objective. State any important assumptions.",
            )
        ]
    return draft(nodes)


def commission(proposal, worker, reviewer):
    """Keep generated research upstream of the fixed design and review gates."""
    research = draft(proposal, branches=True)
    ids = {n["id"]: f"research_{i}" for i, n in enumerate(research)}
    parents = {p for n in research for p in n["after"]}
    sinks = [ids[n["id"]] for n in research if n["id"] not in parents]
    roots = [n["id"] for n in research if not n["after"]]
    nodes = []
    for n in research:
        role = n["role"].lower()
        assigned = worker
        if n["id"] in roots and roots.index(n["id"]) % 2:
            assigned = reviewer
        if any(word in role for word in ("critic", "skeptic", "challeng", "red team", "rival")):
            assigned = reviewer
        for agent in (worker, reviewer):
            if re.search(r"\b" + re.escape(agent.partition(":")[0]) + r"\b", role):
                assigned = agent
        nodes.append(dict(n, id=ids[n["id"]], after=[ids[p] for p in n["after"]], worker=assigned))
    request, reply, ack = template(COMMISSION, worker)[-3:]
    request["after"] = sinks
    reply["worker"] = reviewer
    return validate([*nodes, request, reply, ack])
