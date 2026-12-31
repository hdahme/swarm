# Swarm

**Give a research team a goal. Follow the evidence from the first hypothesis to the final decision.**

Swarm coordinates Claude Code, Codex, Antigravity and OpenCode on one Mac. For engineering work, it can hand reviewed experiments to an existing T3 Code thread. You choose the checkout, constraints and budget. Swarm keeps the research record, including the ideas that failed.

[Quick start](#try-it-in-a-minute) · [Research missions](#delegate-a-research-mission) · [T3 handoff](#commission-engineering-in-t3-code) · [Live graph](#agent-communication)

## How a research mission works

```mermaid
flowchart TB
    goal(["Objective · constraints · budget"]) --> director["Research director"]
    memory[("Project memory")] -. prior findings .-> director
    director --> a["Hypothesis A"]
    director --> b["Hypothesis B"]
    director --> c["Hypothesis C"]
    a --> ca{"Challenge A"}
    b --> cb{"Challenge B"}
    c --> cc{"Challenge C"}
    cb -->|revise| b
    ca -->|approved| ta["T3 · trial A"]
    cb -->|approved| tb["T3 · trial B"]
    cc -->|approved| tc["T3 · trial C"]
    ta & tb & tc --> join["Collect results and receipts"]
    join --> verify["Recalculate a metric"]
    join --> red["Look for counterexamples"]
    verify & red --> review{"Review the evidence"}
    review -->|record findings| memory
    review -->|pivot| director
    review -->|propose closure| close(["Second review · decision and limits"])
    classDef lead fill:#172554,color:#eff6ff,stroke:#60a5fa,stroke-width:2px
    classDef idea fill:#ede9fe,color:#4c1d95,stroke:#a78bfa
    classDef check fill:#fef3c7,color:#78350f,stroke:#f59e0b
    classDef work fill:#ccfbf1,color:#134e4a,stroke:#14b8a6,stroke-width:2px
    class goal,director,close lead
    class a,b,c,memory idea
    class ca,cb,cc,review,red,verify check
    class ta,tb,tc,join work
```

*Example with three experiment lanes and optional metric verification. A and C can start while B is being revised. The director waits for the wave to finish before choosing the next move.*

### Blocking research reviews

In new missions Claude Opus directs the research and writes revised designs.
Astra reviews each protocol and checks the results. Existing missions retain
their configured models. Reviewer continuity uses the pinned model and the
saved review history across calls, without requiring a persistent CLI session.

Each blocking objection gets an ID in the hypothesis portfolio. The author
must answer every open ID with a specific experiment or claim deletion.
Astra can reject individual answers. Approving a test permits execution and
keeps its objection open until Astra checks the outcome. A verified deletion
closes its objection at design review. A dropped idea retains its history and
cannot reenter testing. Independent lanes can continue while a revision waits.


### What happens at the handoff

| Who | Responsibility | Evidence you can inspect |
| --- | --- | --- |
| You | Define the objective, baseline, allowed actions and stopping conditions | Mission brief and limits |
| Swarm researchers | Propose different explanations independently | Predictions and competing hypotheses |
| Director and challengers | Choose discriminating tests and agree on what would falsify each claim | Reviewed protocols, objections and revisions |
| T3 Code | Run approved work in the specified checkout and return a receipt per trial | Commands, changed files, measurements and limitations |
| Swarm reviewers | Check the evidence, challenge interpretation and recommend a next step | Recalculation, counterexamples and reasons to revisit or close |

**For example**, suppose the goal is to improve a strategy without increasing its worst loss. A trial beats the baseline in every execution scenario. A simpler control does even better, and the two rules disagree on just six dates. The reviewer can keep the measured gain, mark the explanation inconclusive and send the director looking for a test that separates the two rules.

In the dashboard, **Waiting for T3** means the handoff is queued. **T3 working** means the request has been dispatched and Swarm is waiting for the receipt. When the receipt arrives, review returns to Swarm. The [communication graph](#agent-communication) groups agents by role and makes frequent handoffs thicker. Select an edge to read the latest exchange.

![Swarm dashboard showing parallel research tasks, a red team review and the final memo in the inspector](docs/graph.png)

*The built-in fictional demo follows seven tasks from a source packet to a decision memo. Select any task to see its inputs and output.*

## Try it in a minute

You need Python 3.11 or newer with SQLite JSON support and a browser. Swarm uses the Python standard library.

```sh
git clone https://github.com/hdahme/swarm.git
cd swarm
./run --open
```

Choose **Replay fictional demo** to see the scheduler in action without a model account. You can also work manually by copying prompts into a session and pasting the replies back into Swarm.

To use automated workers, sign in to each CLI you want to use. Stop the manual server with Control-C and run the following command.

```sh
./run --live --open
```

This opens [New run](http://127.0.0.1:8765/#new). Starting the server alone makes no model calls. Running the command again opens the existing server if its mode matches.

## Organize requests

Use the ••• menu beside a request to **Resolve** or **Hide** it. Switch from Inbox to Resolved or Hidden to reopen or unhide it. All requests searches across folders. Folder choices persist in the shared workspace and leave scheduling, reports and reviewer verdicts unchanged. Use Pause to stop new work.

Use the default server at http://127.0.0.1:8765/ for both the dashboard and CLI. A separate SWARM_HOME creates an independent history.

## Give it a goal

> Build a weekly reading digest from my saved articles. Group related ideas and flag conflicting claims.

![New run form with a reading digest objective, an editable project name and nine roles](docs/goal.png)

1. **Enter the outcome.** Add notes or UTF-8 files for the workers. Leave **Dynamic graph** and **Planner · Auto** selected.
2. **Generate graph.** In live mode this sends just the goal to one installed CLI for a potentially billable planning call. Auto prefers Codex, then Claude Code, Antigravity and OpenCode. Choose **Local rules** for an offline draft. Generating a draft starts no workers.
3. **Inspect the proposal.** Parallel tasks appear together. Click a node to read its instructions and inputs. Auto resolves each role to a model before approval, or to manual work offline. You can change a worker, edit the graph JSON or regenerate. Changing the goal invalidates a generated graph.
4. **Approve & run.** Check the resolved providers, task count and optional review settings. Each worker receives the goal, shared packet and reports from its direct predecessors. Pause stops new work. Running calls may finish and incur charges.

A short summary can use one editor. A comparison can use parallel analysts and a decision writer. A prototype is useful only for some goals. For a known workflow you can still select a template instead of generating a graph.

## Pick a model for each job

Open **Model suggestions by task** in the draft to see a recommendation, rationale and provider link for each role. Auto is selected initially. **Assign suggested models** pins the suggestions to the draft. You can override each assignment. Suggestions are a curated starting point based on the role and task text. No model is called to make them.

| Job | Suggested route | Why |
| --- | --- | --- |
| Hypotheses and scientific design | Antigravity → [Gemini 4 Carbon High](https://deepmind.google/models/model-cards/gemini-4-carbon/) | Multi-step research and hypothesis exploration |
| Challenge a proposal or inspect a solution | Codex → [GPT-6.3 Astra](https://developers.openai.com/api/docs/models/gpt-6.3-astra) | Complex code analysis and verification |
| Implement and repair | Claude Code → [Sonnet 5.6](https://platform.claude.com/docs/en/models/sonnet-5-6/overview) | Well-scoped implementation and targeted fixes |
| Extract evidence and prepare briefs | OpenCode → OpenRouter → [Sonnet 4.6](https://www.anthropic.com/news/claude-sonnet-4-6) | Document comprehension and synthesis |

Installed executables are detected locally. Check your account access before approving a route. **Default** uses the CLI’s own model choice. For a custom OpenCode route, enter `opencode:provider/model` in the worker field in graph JSON. OpenRouter is a separate service that receives the prompt for the suggested OpenCode route. Check availability with `agy models` and `opencode models --standalone`.

[Antigravity](https://antigravity.google/docs/cli/headless/) uses `agy` in sandboxed plan mode with slash commands disabled. [OpenCode](https://opencode.ai/docs/cli/commands) uses a private server in plan mode with a deny-all permission override. Both use your local login and may retain session data. Local CLI configurations and plugins can affect behavior.

## Workspace, limits and audits

Open **Workspace, call limits & recurring audits** before starting a run.

- **Git workspace** creates a new repository under `~/Projects/personal` after confirmation. Each published task gets its own directory with the bundle or a text report up to 50,000 characters. Nothing is committed or pushed automatically. You can edit those files. Workers continue to use the SQLite versions, so attach any local changes you want them to see. Existing folders are never reused.
- **Attempt limit** reserves a slot in SQLite before starting each model CLI, including retries and audits. The dashboard defaults to 20 attempts for regular runs and 60 for T3 commissions. At the limit, pending automatic tasks pause until you increase the limit and resume. A limit of zero permits no model attempts in that run. The separately confirmed planning call happens before run creation.
- **Cost** varies with the model, input and number of internal requests. One CLI invocation can make multiple requests. The optional [Claude Code threshold](https://code.claude.com/docs/en/cli-reference) uses estimated US cents per invocation. It can overshoot and does not cover other workers. Swarm cannot enforce a provider invoice ceiling.
- **Recurring audits** are off by default. Choose an auditor, interval and maximum count. While the server and run are active, the auditor checks new evidence at most once per interval. It sees the goal, sources and first 4,500 characters of each finished task. Reports appear above the graph and in the export. They cannot grant permissions or change the plan. Cancel future audits from the dashboard. Already dispatched work may finish.

## Keep the result

Swarm suggests an editable folder name from your goal. Select a completed file bundle, inspect its contents, then choose **Save as project** to create a fresh folder such as `~/Projects/personal/reading-digest`. The parent directory must exist. Swarm refuses to overwrite an existing folder. Saving writes text files only. Inspect any code before running it yourself.

You can also download a ZIP, export the run as JSON or fork its original graph into a new draft. Plain-text replies download as `response.md`. Exports include the source packet, so review them before sharing.

## Delegate a research mission

Use **Mission** in the dashboard or the `swarm mission` command. A mission persists across several decisions and experiments. A regular `swarm submit` still runs a bounded commission.

```sh
swarm mission "Identify a better alternative and challenge the current baseline" \
  --repo ~/Projects/personal/perpetual-wealth \
  --breadth 3 --waves 4 --deliveries 8 --hours 72 --limit 60 \
  --criteria "Offline only. Use matched data, specify a falsifier, and quantify uncertainty. No orders." \
  --reproduce
```

### Budget controls in development

> **Local preview.** The two options below require the pending budget implementation. The example above works with the published CLI.

Use `--spend-usd 500` or the estimated USD field for a mission-wide planning budget in place of attempt, wave and delivery counts. Deadline, review and evidence stops remain. The scheduler reserves $5 per model call, replacing it with reported dollars or an internal estimate of $10 per million input tokens and $50 per million output tokens. Missing receipts retain $5. Each T3 trial or independent T3 check consumes a $20 allowance, including each lane in a batch. Converting an existing mission includes earlier dispatches in the estimate. These allowances are planning figures. They cannot guarantee a provider billing limit. Actual spend may differ. The scheduler pauses before a reservation that would exceed the estimate.

Count-based mission budgets are fixed unless you opt in. For example, `--limit 60 --ceiling 90` adds five attempts on demand up to 90 total, including retries. This is a call count, not a spending cap. The **Set ceiling** button changes the authorized total for an open mission. Set it to the current limit to disable refills. Resume paused missions explicitly. Refills leave trial, wave and time limits unchanged.

### Launch and monitor a mission

The CLI previews locally. Add `--execute` to authorize the mission. Provide `--thread` if not in T3. End the submitting turn to free the destination. Models and engineering work may incur charges. Select only trusted projects and agents.

- **Blind spots in research.** Every new mission uses two existing first-wave proposals to investigate change over time and a mechanism outside the examples. Other slots rotate through selective attention, synchronized changes, missing activity, resource shifts, downstream responses and populations absent from the usual index. Assignments persist across retries and appear under Assigned research perspectives. Optional surveys carry their questions forward with each frontier. The director checks omissions and compares unconventional ideas by timeliness, coverage and cost per verified result. A proposal is not proof that a mechanism was tried. These prompts grant no additional access or budget.
- **Survey the landscape first.** Select this option in Mission or use `--landscape`. Before proposals, each researcher independently maps a neglected direction, a distant analogy and a blind spot. The survey uses the supplied objective, constraints and source material without project memory or live browsing. Treat its outputs as hypotheses. Swarm randomly pairs frontiers with other researchers’ analogies, except for one independent proposal per wave. Proposal workers can reject a bad analogy. The director sees the entire map and compares overlap before selecting tests. Inspect Research landscape and Hypotheses for the original seeds and pairings. This includes shuffled angles and spends one extra call per researcher from the existing budget. Allow at least twice the breadth plus one call for the first decision, plus room for trials and review.
- **Independent proposal.** One slot per wave retains the original goal, criteria, sources and applicable perspective, while withholding generated surveys, earlier proposals, project findings and director decisions. Source examples remain visible because the packet may contain constraints. The researcher supplies an alternative and a cheap way to reverse their choice. The director sees all proposals, the complete survey, and counts of completed design reviews. It distinguishes generation, selection, access and evidence failures. When it chooses another wave, the first slot investigates the named omission while the independent slot remains free to disagree. This requires no extra calls.
- **Contrasting angles.** Select Shuffle contrasting research angles or pass `--contrast` to draw different perspectives without replacement until the pool runs out. Supply your own with repeated `--angle "buyer behavior" --angle "supplier commitments"` or one per line in the form. Custom angles enable this mode automatically. Short lists get random built-in additions up to the wave size. The task records its assignment for retries. The director compares overlap, but distinct prompts cannot guarantee distinct proposals. Keep the objective open enough to allow alternatives.
- **Breadth.** Two to eight researchers per wave propose independently. They see prior waves and project findings, with sibling proposals withheld. GPT-6.3 Astra and Claude Opus 5.6 alternate perspectives. `--gemini` adds Antigravity to waves of at least three. Six slots need not mean six model families. The console shows measured task concurrency. Capacity is shared across runs.
- **Choosing a test.** For competing untested proposals, the director supplies candidate protocols with two predictions for the same observable event. Swarm ranks them by absolute percentage-point disagreement divided by estimated cost (1–5), breaking ties in favor of lower cost. The winner goes to the challenger for approval before T3 delivery. If predictions agree or no comparison is available, the director’s original choice stands. Probabilities and costs are model estimates.
- **Learning from trials.** Each mission keeps one supported result per mechanism family and cost band. Independent verification takes priority, followed by the reviewer’s 0–100 rating against the objective. Incomplete evidence and failed required checks cannot win. Later waves rotate through these examples. A rejection pairs the prediction with the reviewer’s observation and suggested revision. Researchers use these notes to propose a new explanation and falsifier. Inconclusive trials and defects call for measurement repairs.
- **Parallel experiments.** Use `--lanes 4 --inspect research/my_mission/latest.csv` with a dedicated writable research directory named in the criteria. One lane remains the default. After lead selection, open slots take designs awaiting revision before new proposals, in ID order within the remaining budget. Revision workers receive the previous design and its specific critique. Each gets its own challenge. Each approval queues immediately. Designs can share an unclaimed handoff to the existing T3 destination, which is asked to run concurrent children. Trial directories are named by run and trial. Each publishes a compact latest.csv and receipt.txt for review. Only the coordinator writes the aggregate. Isolation is by instructions and separate paths in one checkout. T3 capacity and scheduling determine actual overlap. A wave joins before the next director decision. The call budget counts Swarm dispatches, not internal child calls. Every approved lane consumes a trial slot.
- **Depth.** A director compares mechanisms, cost, controls and falsifiers. It can commission a test, reopen a question with justification, start another wave or propose closure. Design criticism precedes every implementation. A second model can veto premature closure. Scope, approval and worker destinations stay fixed. A blocked T3 result stops the mission.
- **Memory.** Prior findings in the same checkout are shared with mission models by default. Use `--no-memory` to exclude prior findings from the new mission. Source packets and selected file paths are explicit. The local SQLite journal records predictions, findings, dissent, trial IDs, evidence hashes and revisit conditions. Legacy T3 reports are labeled historical claims. Retrieval ranks recent records by word overlap and includes at most 12. Exact normalized mechanism names are checked for repeats. Semantic overlap still requires reviewer judgment.
- **Verification.** `--reproduce` explicitly permits a generated Python calculation in the existing macOS sandbox with a ten-second timeout. The independent author receives the frozen brief and a compact input packet with the reported metric value withheld. A parallel worker searches for counterexamples. Optional `--audit-thread` requests another calculation from a different T3 thread in the same checkout. Its read-only instructions rely on the thread's permissions. Each trial can generate one additional audit delivery. The two T3 threads cannot be identical. Use `--inspect` for exact review paths.
- **Evidence gate.** T3 supplies standalone `INPUTS ...` and `METRIC name value` lines in checks. The comparison uses relative tolerance 1e-6 and absolute tolerance 1e-10. Success needs a ready report, at least one independent path, all selected comparisons passing, no missing selected files, a supporting evidence review and accepted closure. This checks a specific result. It cannot certify the entire study or detect fabricated inputs. Report-only missions can conclude with qualified or negative findings.
- **Budgets and recovery.** The clock limits new starts. Already running tasks may finish. The attempt limit covers model calls, retries and T3 dispatches. It pauses scheduling until raised. There is no universal dollar cap. Transient model failures retry twice with backoff. For mission JSON, Swarm requests typed output from Codex and Claude, unwraps fenced or double-encoded objects, and preserves nested explanatory fields as JSON text. It never infers a decision or changes a verification outcome. When local normalization fails validation, Swarm rolls back the step and stores the rejected draft in the local SQLite database and backups. The same worker receives the field error and up to 20,000 characters of its own rejected draft. Validation failures allow up to four total attempts, charged to the mission budget. The event log distinguishes local formatting fixes, successful corrections and exhausted retries. This repair path excludes T3 dispatches and sandbox execution. Restarting in live mode recovers active missions, preserving manual pauses. An uncertain T3 dispatch requires reconciliation. Results from a provider that never returns an identifier are not independently attributable to a specific model.
- **Visibility.** Open Mission control for the portfolio, reflection journal, evidence, and project history. Click a hypothesis or evidence item to inspect its output. Use Export for the local run record. It can contain sensitive project material. The Projects sidebar puts requests needing intervention first.

## Watch requests in flight

Open the dashboard at its root to see the Projects sidebar. Requests appear during planning and expand into clickable tasks once the planner returns the graph. Select a task to inspect its inputs, worker and output. The dashboard refreshes every 1.3 seconds without switching away from your selected run. Search by project, goal, role, status or run ID. Hide completed requests to focus on open work.

A queued callback shows **Waiting for T3** until the thread is available. **T3 working** covers dispatch through receipt of the report. Internal T3 tool calls stay in T3. The CLI returns a direct dashboard link to the run. On narrow screens, use the menu button to open the sidebar.

## Script an existing project from T3

Run `swarm` from a T3 terminal with the live server running. Use the executable in this checkout directly or symlink it into your PATH. The CLI picks up `T3CODE_THREAD_ID` in T3. Elsewhere, pass `--thread` with a local thread ID or link. Select a Git root under `~/Projects` in the thread's project.

```sh
swarm submit 'Research and backtest TQQQ trend strategies offline' \
  --repo ~/Projects/personal/perpetual-wealth \
  --criteria 'Compare against buy-and-hold and SMA161 after costs. Use walk-forward tests and an untouched holdout. Report drawdowns and negative results. No orders or automation changes.' \
  --rounds 8
```

This previews an approximate local graph without calling models or writing to the target. Add `--execute` to authorize planning, research, T3 edits and review. The CLI returns a run ID after planning. **End the submitting turn** so the thread can accept the callback. Waiting synchronously in the same thread prevents delivery. Use a separate idle thread if you need to keep working in the caller.

- Scripted commissions request GPT-6.3 Astra at high effort for design and Claude Opus 5.6 at high effort for competing hypotheses and review. T3 inherits its thread settings. Independent branches can feed design directly. Override with `--planner`, `--worker` and `--reviewer`. Use `--planner local` to skip the planning call. Only the goal goes to the planner. Use `--source FILE` for an explicit UTF-8 packet shared with workers. Repository contents are never automatically attached.
- The server adds design review, acknowledgment, T3 delivery and report review to the proposed research graph. T3 revisions are bounded by `--rounds` (0–20, default 8). The default `--limit` is 60 model attempts, excluding planning and T3. A default commission permits up to nine T3 deliveries. Provider usage and T3 work may incur charges.
- Swarm checks project membership and the reported worktree before dispatch. The checkout path is an instruction to T3. T3 permissions govern filesystem access. Research workers receive reports, including T3's test evidence. Avoid secrets. For independent source inspection, repeat `--inspect research/results.csv` with exact paths relative to the checkout. Each delivery captures up to eight selected UTF-8 text files of at most 32 KiB each. Their content goes to the reviewer and is stored locally. Do not include secrets. Missing or unsafe files prevent acceptance. Reviewers can inspect code and recompute examples but cannot execute it. With no selection, the reviewer sees only supplied evidence.
- The dashboard shows the current work, latest T3 result, reviewer finding, next question, attempt and revision budgets, and model usage where reported. Dollar amounts are partial provider estimates. The CLI status command includes worker assignments and the stopping reason.
- A failed hypothesis can lead to a new mechanism within scope. The reviewer specifies the next discriminating test. The designer can challenge a premature pass by beginning the acknowledgment with `CONTINUE ` and a concrete unresolved question. Its revised protocol goes directly to T3. Earlier dispositions remain available to both models. Blocked work, explicit stopping criteria and exhausted budgets take precedence. A supported negative conclusion can close the run.
- Use `swarm status RUN_ID`, `swarm status RUN_ID --full`, `swarm pause RUN_ID` and `swarm resume RUN_ID`. Pausing stops new dispatches. Check the dashboard before retrying an uncertain delivery.

## Commission engineering in T3 Code

Run Swarm on the machine that hosts the checkout and T3 server. The bridge uses the local `t3` CLI. Each Swarm installation keeps its own research history.

1. In T3, open a dedicated thread in the intended project. Confirm its working directory and permissions. Copy the thread link. Use a CLI with `t3 thread show --json` and `t3 thread send --wait --json --output-schema` support.
2. Start Swarm with `./run --live --open` and choose **Research & commission engineering**. Paste the thread link or ID. Describe the repo, goal and constraints explicitly. Swarm researchers only see the supplied materials.
3. Set acceptance criteria and a repair limit. Keep acknowledgments on, leave expected files empty and choose report checks or human testing. Approve the destination and model usage. Select a manual Engineering brief worker if you want to write or inspect the brief before sending it.
4. Swarm sends the goal, criteria and reviewed brief to T3. Revisions include prior evidence and review findings. T3 edits the thread’s checkout. Swarm saves an engineering report and reviews its claims. Use human testing for independent verification. A partial report requests another evidence-based round. Swarm combines the next experiment and the response to review in one handoff to T3. A blocked report stops automatic delivery. When a feasible alternative is authorized, use `swarm continue RUN_ID --note "Specific follow-up within scope" --execute` to reopen it. This preserves the original attempt limit and remaining rounds. Fully tested negative results can pass review.
5. For Android monitoring, pair the [T3 mobile app](https://github.com/pingdotgg/t3code/blob/main/docs/user/install.md#mobile-app) with that machine’s server. The engineering thread appears in T3. Research, budgets and reviews stay in the local Swarm dashboard.

Use trusted inputs. The prompt restricts work to local changes and testing. T3 permissions determine what the agent can actually do. Avoid interacting with the destination during dispatch because checking thread state and sending are separate CLI operations. Swarm serializes T3 deliveries and rechecks busy threads every 30 seconds. Pausing stops future dispatches. Work already sent may continue in T3.

If the CLI times out after two hours, needs input or loses the reply, inspect the thread before retrying. After a restart, resume the run and select the failed task. **Import T3 result** accepts the structured result with the matching request ID. **Retry worker** explicitly authorizes another delivery and may repeat edits or charges. Bulk recovery skips T3 tasks.

## Research with a reviewer

Choose **Research & implement** to work through a question with an implementer and a reviewer. In live mode, **Mix providers** assigns Claude Code to the implementation and Codex to the rival proposal and reviews. You can change each assignment. The default is manual.

1. Two researchers propose competing approaches independently. The implementer publishes a design request with a prediction, controls, metrics and stopping rule.
2. The design reviewer replies. The implementer acknowledges the findings, explains any disagreement and records the revised protocol. A reply beginning with `BLOCKED` pauses the run after acknowledgment. Inspect the mailbox before resuming.
3. The implementer builds the files. Results review and an acknowledgment follow each candidate. Acknowledgment is required even for a pass. A failed check or requested revision sends the evidence and acknowledgment back to the implementer within the approved repair limit.

The dashboard **Mailbox** links the request, reply and acknowledgment for each round. These are the original SQLite task outputs. Publishing a reply automatically releases its dependent tasks. The mailbox survives a restart. Workers get fresh CLI sessions with the relevant handoffs in their prompts.

### Use an existing agent session

Assign the relevant tasks to **manual** and run these commands from the Swarm repository while the server is running. Replace RUN with the ID shown by `runs`. Use `check` at each handoff. A closed external session cannot receive a wake-up.

```sh
python3 mail.py runs
python3 mail.py check RUN
python3 mail.py read RUN request
python3 mail.py submit RUN request < design.md
python3 mail.py read RUN reply
python3 mail.py reply RUN reply < review.md
python3 mail.py read RUN ack
python3 mail.py ack RUN ack < disposition.md
```

Read returns the prompt for a ready manual task or the published output for a completed one. Use the task IDs shown by `check` for later rounds. Results replies use the review JSON below. An acknowledgment is a written disposition. Published messages cannot be overwritten.

### Optional Python experiment on macOS

Under **Before each review**, select **Run experiment.py locally** and approve execution separately. This authorizes one generated program per valid candidate, including revisions. The default file checks execute nothing. For sensitive or unfamiliar inputs use human testing instead.

The runner stages a fresh copy of the candidate files, starts an isolated Python interpreter without site packages, and applies a macOS sandbox profile before loading the entry point. The profile permits reading the workspace and Python library, and denies network access, child processes and filesystem writes. The default wall time is ten seconds. You can approve up to one hour per candidate. CPU time is capped at half the wall limit and captured output at 32 KiB. Select the running experiment to stop it. This is a local process with no hard memory budget or VM isolation.

Use small offline experiments. Print observations and baseline values and exit nonzero on failed checks. Missing entry points, empty output, timeouts and nonzero exits veto acceptance. Reviewers receive the log. A successful exit alone cannot establish the scientific result. Temporary files disappear after the experiment. The candidate and log remain in SQLite.

## How review and repair work

A fresh reviewer sees the candidate files, objective, evidence packet and acceptance criteria. Choose a different provider or a human for another perspective. Review is optional.

- **File checks** verify the bundle locally. For example, `{"README.md":null,"answer.txt":"42"}` requires a README and an exact answer, including whitespace. Workers can see these expectations.
- **Human tests** let you try a candidate outside Swarm. Choose **Record tests**, enter PASS or FAIL on the first line, then add observations. Remove secrets before publishing. Review and repair workers may receive the results.
- **Repairs** can include a focused investigation, a revised bundle and a fresh review. You authorize up to three rounds. Earlier versions stay available. A failed file check or human test blocks a pass.
- **Outcomes** distinguish finished work from accepted work. *Passed* means the reviewer and enabled checks accepted the files. *Unresolved* means the repair budget ran out. Review alone cannot establish that software works.
- **Single-task comparison** opens a baseline draft with matching inputs and review settings. Compare outcomes, CLI attempts and time to the last event. Timing includes human delays and excludes planning.

For a manual review, submit JSON like this.

```json
{
  "decision": "revise",
  "evidence": "The digest attributes both sides of a disagreement to the same article.",
  "investigate": "Which source supports the second claim?"
}
```

Use `pass` or `revise` and include evidence. The investigation question is optional.

## Recover after a crash

Run `./run --live --resume` to open the newest paused run (or `./run --resume` for manual mode). Run history lets you select another. Opening the dashboard starts no provider work.

- **Resume** continues the queue. Completed tasks, messages, files, approvals and spent attempts survive. Manual responses autosave after a short pause in typing. Check for **Draft saved** before closing a tab.
- **Resume & retry interrupted** also requeues interrupted tasks with attempts left. Check the earlier work first. A CLI could have used quota before the interruption. Recovered workers receive a fresh prompt using saved evidence. Swarm cannot restore a provider's unfinished generation or an experiment's process memory.
- **Checkpoint** makes an immediate database copy. Swarm commits state changes to SQLite as they happen and saves returned task results before processing them. It also checks for changes every 30 seconds and keeps two integrity-checked copies of the whole database under `SWARM_HOME/checkpoints` (default `.local/checkpoints`). They contain private inputs and drafts. They share the same disk and exclude external Git workspaces.
- If the primary database is damaged, preserve it and the checkpoint directory. Copy a known-good `latest.db` or `previous.db` to `state.db` inside a fresh directory. Point `SWARM_HOME` at that directory and start in manual mode to inspect it. An older copy can omit recent calls or approvals.

With the server running, use `python3 mail.py runs`, `python3 mail.py checkpoint RUN` and `python3 mail.py resume RUN`. Append `--retry-interrupted` only after checking interrupted tasks.

## Agent communication

The communication graph below the task graph uses recorded inbox deliveries. Choose **Expand** for a larger view. Switch between functions, individual tasks and workers, drag nodes to separate them, or select one to filter its handoffs.

- Each arrow groups recorded deliveries in one direction. Hover for a count or click for the latest handoff. The inspector retains individual messages.
- Width increases linearly with delivery count relative to the busiest route. Text length has no effect.
- Larger nodes are more central. Swarm computes weighted PageRank using the number of deliveries between each pair in both directions. Internal loops do not increase centrality. The number inside the node counts sends plus receipts. Select a node to see its centrality share.

A delivered report counts even while the recipient waits for other inputs. The graph excludes activity inside provider sessions.

## Local operation and limits

- **Storage.** One Python process serves the dashboard on IPv4 loopback. SQLite stores runs, messages, artifacts and events as unencrypted text in `.local/state.db`. Set `SWARM_HOME` to change the state directory or `PORT` to change the port. Keep the server local.
- **Model access.** Each automatic task starts a fresh CLI in a temporary directory. Claude Code gets an empty tool list and Codex uses a read-only sandbox. Only supply data you can share with the selected providers. Swarm does not autonomously browse, edit existing repositories or execute generated projects outside the explicitly approved experiment step.
- **Capacity.** Six worker slots share the queue. T3 engineering and audit deliveries run one at a time. An initial graph has up to 20 tasks and one final output. T3 commissions may expand to 100 tasks during review. Review reserves one task plus three per possible repair plus one per candidate for each enabled test and acknowledgment step. Reviewed graphs reserve IDs beginning with `swarm_`. Source packets are limited to 40,000 characters and replies to 64,000. Bundles support up to 20 text files totaling 50,000 characters.
- **Recovery and cost.** Live calls use CLI account quota. There is no dollar cap. Restarting pauses active runs and marks interrupted workers as failed. Refresh the browser after restarting. Check prior attempts before retrying. Each task allows three total attempts.

## Development

```sh
python3 -m unittest -v
```

Tests use temporary databases and simulated provider responses. No model credentials are required. The scheduler and HTTP API live in `app.py`, graph definitions in `plans.py`, adaptive review in `review.py`, file validation in `artifacts.py` and the browser UI in `index.html`.

### Trace a missed idea

Run `python3 research_audit.py RUN_ID "social media" Twitter tweets x.com` against the local workspace. The read-only report lists whole-term matches by completed mission stage, director test selections and review counts, including parallel challenges. It checks the original goal and source packet, not the separately stored criteria. Check the named outputs in the dashboard. A mention may be an exclusion, a missing term may have synonyms, and a design approval does not prove an experiment ran.
