# Swarm

Swarm is a local web app for coordinating Claude Code and Codex on one Mac. Give it a goal, choose who does the work, and watch the agents explore different approaches, challenge each other’s findings, and assemble a project you can inspect.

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

To use automated workers, sign in to the Claude Code or Codex CLI you want to use. Stop the manual server with Control-C and run the following command.

```sh
./run --live --open
```

This opens [New run](http://127.0.0.1:8765/#new). Starting the server alone makes no model calls. Running the command again opens the existing server if its mode matches.

## Give it a goal

> Build a weekly reading digest from my saved articles. Group related ideas and flag conflicting claims.

![New run form with a reading digest objective, an editable project name and nine roles](docs/goal.png)

1. **Choose a starting point.** Try **Discover & build** for competing approaches, **Hypotheses** for an experiment plan, or **Single task** for a baseline. **Plan with Codex** sends just the goal in one paid-account call and replaces the draft with a proposed graph.
2. **Supply the material.** Paste notes or attach UTF-8 text files. For the digest, include a few saved articles. Every assigned worker receives the same packet and the reports of its direct predecessors.
3. **Assign workers.** Expand the roles to inspect instructions. Pick Claude Code, Codex or manual work for each task. You can also mix providers or edit the graph JSON before approval.
4. **Decide what success means.** For the digest, you might require each claim to cite a supplied article and each disagreement to quote both sides. Enable independent review if you want Swarm to check the result and request repairs.
5. **Approve and follow the run.** The graph shows which tasks can proceed in parallel. The event log records handoffs, failures and decisions. Pause stops new work. Already running calls may finish and incur charges.

## Keep the result

Swarm suggests an editable folder name from your goal. Select a completed file bundle, inspect its contents, then choose **Save as project** to create a fresh folder such as `~/Projects/personal/reading-digest`. The parent directory must exist. Swarm refuses to overwrite an existing folder. Saving writes text files only. Inspect any code before running it yourself.

You can also download a ZIP, export the run as JSON or fork its original graph into a new draft. Plain-text replies download as `response.md`. Exports include the source packet, so review them before sharing.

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

## Local operation and limits

- **Storage.** One Python process serves the dashboard on IPv4 loopback. SQLite stores runs, messages, artifacts and events as unencrypted text in `.local/state.db`. Set `SWARM_HOME` to change the state directory or `PORT` to change the port. Keep the server local.
- **Model access.** Each automatic task starts a fresh CLI in a temporary directory. Claude Code gets an empty tool list and Codex uses a read-only sandbox. Only supply data you can share with the selected providers. Swarm does not autonomously browse, edit existing repositories or execute generated projects.
- **Capacity.** Three workers share the queue. A graph has up to 20 tasks and one final output. Review reserves one task plus three per possible repair and one per candidate for human tests when enabled. Reviewed graphs reserve IDs beginning with `swarm_`. Source packets are limited to 40,000 characters and replies to 64,000. Bundles support up to 20 text files totaling 50,000 characters.
- **Recovery and cost.** Live calls use CLI account quota. There is no dollar cap. Restarting pauses active runs and marks interrupted workers as failed. Refresh the browser after restarting. Check prior attempts before retrying. Each task allows three total attempts.

## Development

```sh
python3 -m unittest -v
```

Tests use temporary databases and simulated provider responses. No model credentials are required. The scheduler and HTTP API live in `app.py`, graph definitions in `plans.py`, adaptive review in `review.py`, file validation in `artifacts.py` and the browser UI in `index.html`.
