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

test("missions needing attention sort before healthy runs",()=>{
  const ready={repo:"a",id:"ready",state:"active",steps:[{state:"ready",role:"New"}]};
  const blocked={...ready,repo:"b",id:"blocked",state:"complete",verdict:"blocked"};
  assert.deepEqual([...requestGroups([ready,blocked],"",false,"").keys()],["b","a"]);
  assert.equal(requestStatus(blocked),"Blocked");
  assert.equal(requestStatus({...ready,steps:[{state:"queued",worker:"codex"}]}),"Retry scheduled");
});

test("mission console escapes evidence and reports measured concurrency",()=>{
  const {missionConsole}=require("./mission.js");
  const html=missionConsole({mission:true,portfolio:{a:{mechanism:"<unsafe>"}},journal:[],
    memory:[],breadth:6,waves:1,max_waves:3,deadline:1234},[],{running:2,peak:4},s=>String(s).replaceAll("<","&lt;"));
  assert.match(html,/Peak concurrent.*?<strong>4/);
  assert.ok(!html.includes("<unsafe>"));
});

test("folders isolate selected requests and All searches across folders", () => {
  const rows = [undefined, "hidden", "resolved"].map((folder,i) =>
    ({folder,id:String(i),goal:"demo",steps:[],state:"complete"}));
  const ids = folder => [...requestGroups(rows,"demo",false,"1",folder).values()].flat().map(r=>r.id);
  assert.deepEqual(ids(undefined), ["0"]);
  assert.deepEqual(ids("hidden"), ["1"]);
  assert.deepEqual(ids("resolved"), ["2"]);
  assert.deepEqual(ids("all"), ["0","1","2"]);
});
