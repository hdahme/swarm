# Can Swarm reproduce a generator study's stopping decision?

Run the offline comparison with a preserved pre-gate result.

```sh
SWARM_PREGATE=/absolute/path/to/pregate_nce.json python3 -m unittest -v test_research_gates
```

Without the variable the test uses a synthetic example. No model calls, training,
holdout access or external data downloads are required.

The candidate improved context discrimination. The preregistration also required
the lower confidence bound on alignment change to exceed −0.02 and at least 89
distinct retrieved rows. Both failed. The experiment should stop before blind
judging even though the first metric improved.

The test reconstructs the three checks from saved statistics and checks agreement
with the recorded flags. It gives Swarm two hypothetical proposals with illustrative
costs and probabilities. The scheduler chooses the cheaper gate even when judging
has a larger probability gap per cost. A simulated reviewer then drops the failed
candidate. Swarm excludes it from the archive and revision queue.

This demonstrates decision handling given the proposals and verdict. It cannot
establish that an autonomous run would invent the controls, choose these thresholds,
or generate a better model. For a prospective run, freeze all gate conditions in
the protocol and independently recompute a single all-pass indicator from the raw
observations. Keep individual measurements in the report. Matching a single proxy
does not establish the combined result.
