const test = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const vm = require("node:vm");
const { missionConsole } = require("./mission.js");

function renderDashboard(html, data) {
  const elements = {};
  const noop = () => {};
  const source = html.slice(html.indexOf("function researchProgress("), html.indexOf("const narrow = matchMedia"));
  vm.runInNewContext(source + "\nrender();", {
    data, id:data.run.id, focusId:"", missionConsole, esc:String,
    $: key => elements[key] ??= {style:{}, insertAdjacentHTML:noop},
    btn: label => label, draw:noop, inspect:noop, drawCommunication:noop,
    document:{querySelector:noop}
  });
  return elements;
}

if (require.main === module && process.argv.includes("--live-state")) {
  const data = JSON.parse(fs.readFileSync(0,"utf8"));
  fetch("http://127.0.0.1:8765/").then(r=>r.text()).then(html=>{
    const view=renderDashboard(html,data);
    assert.match(view.missionView.innerHTML,/Mission control/);
    console.log("Live mission render passed",data.run.state,data.review.status);
  });
} else {
  test("dashboard initializes review before rendering mission and ordinary actions",()=>{
    const html=fs.readFileSync(__dirname+"/index.html","utf8");
    const data={run:{state:"active",created:1},tasks:[{id:"a",state:"ready"}],
      checkpoint:{interrupted:[]},events:[{at:1}],controls:{},audits:[],mailbox:[],comparisons:[],
      activity:{peak:1,running:1},review:null};
    assert.match(renderDashboard(html,data).actions.innerHTML,/Fork graph/);
    data.review={mission:true,target:"local",portfolio:{},memory:[],journal:[],checks:[]};
    const view=renderDashboard(html,data);
    assert.doesNotMatch(view.actions.innerHTML,/Fork graph/);
    assert.match(view.missionView.innerHTML,/Mission control/);
  });
}

test("handoff distinguishes queued, running, received and paused",()=>{
  const {missionHandoff}=require("./mission.js");
  const job={id:"map_5",worker:"t3",state:"ready"};
  const context={runState:"active",events:[]};
  assert.equal(missionHandoff([job],context)[0],"Swarm → T3");
  job.state="running";
  assert.equal(missionHandoff([job],context)[0],"T3 working");
  job.state="done";
  context.events.push({t:"published",k:job.id,at:1});
  const tasks=[job,{state:"running",worker:"codex",role:"Director",id:"director_6"}];
  assert.match(missionHandoff(tasks,context)[1],/received map_5.*No action needed/);
  context.runState="paused";
  assert.equal(missionHandoff(tasks,context)[0],"Paused");
});
