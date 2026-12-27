const test = require("node:test");
const assert = require("node:assert/strict");
const { requestStatus, requestGroups } = require("./sidebar.js");

test("planning, callback and review phases have distinct labels", () => {
  const r = {state:"planning", steps:[]};
  assert.equal(requestStatus(r), "Planning");
  r.state = "active";
  r.steps.push({k:"deliver", worker:"t3", state:"queued"});
  assert.equal(requestStatus(r), "Waiting for T3");
  r.steps[0].state = "running";
  assert.equal(requestStatus(r), "T3 working");
  r.steps[0].state = "done";
  r.steps.push({k:"swarm_review_0", worker:"claude", state:"ready"});
  assert.equal(requestStatus(r), "Review");
  r.state = "complete";
  r.verdict = "unresolved";
  assert.equal(requestStatus(r), "Unresolved");
});

test("group by full checkout and search roles while preserving selected history", () => {
  const a = {repo:"/a/demo", goal:"test", id:"a", state:"complete", steps:[]};
  const b = {...a, repo:"/b/demo", id:"b", state:"active", steps:[
    {k:"research_0", role:"Design critic", state:"running"}]};
  assert.equal(requestGroups([a,b], "", false).size, 2);
  assert.equal(requestGroups([a,b], "", true).size, 1);
  assert.equal(requestGroups([a,b], "", true, "a").size, 2);
  assert.deepEqual([...requestGroups([a,b], "CRITIC", false).keys()], [b.repo]);
});
