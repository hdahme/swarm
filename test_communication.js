// Run with node --test test_communication.js
const test = require("node:test");
const assert = require("node:assert/strict");
const vm = require("node:vm");
const fs = require("node:fs");
const graph = vm.createContext({});
vm.runInContext(fs.readFileSync(__dirname+"/communication.js","utf8"),graph);
const {rankAgents,messageCurve,messageWeight}=graph;

test("centrality rewards strong connections and ignores self deliveries",()=>{
  const nodes=[{},{},{}], [a,b,c]=nodes;
  const routes=[{from:a,to:b,count:5},{from:b,to:c,count:1}];
  rankAgents(nodes,routes);
  assert.ok(b.r>a.r && a.r>c.r);
  const ranks=nodes.map(n=>n.rank);
  assert.ok(Math.abs(ranks.reduce((x,y)=>x+y)-1)<1e-8);
  rankAgents(nodes,[...routes,{from:c,to:c,count:100}]);
  assert.deepEqual(nodes.map(n=>n.rank),ranks);
});

test("repeated messages and self deliveries have distinct curved lanes",()=>{
  const a={x:100,y:200,r:20}, b={x:400,y:200,r:25};
  for(const to of [a,b]){
    const paths=Array.from({length:11},(_,lane)=>messageCurve({from:a,to,lane,route:{count:11}}));
    assert.equal(new Set(paths).size,11);
    for(const p of paths) assert.match(p,/ [CQ] /);
  }
  const bend=(from,to)=>Number(messageCurve({from,to,lane:0,route:{count:1}}).split(" Q ")[1].split(" ")[1]);
  assert.ok(bend(a,b)>200 && bend(b,a)<200);
});

test("route width scales linearly with frequency regardless of text length",()=>{
  assert.equal(messageWeight(500,1),messageWeight(100,1));
  assert.ok(Math.abs(messageWeight(0,3,5)-5.2)<1e-10);
  assert.ok(messageWeight(64000,100)<=9);
});
test("stable functional columns and enough space for long histories",()=>{
  const nodes=["judge_4","director_1","idea_1","trial_2",...Array.from({length:21},(_,i)=>"audit_"+i)].map(key=>({key,group:graph.functionGroup({id:key})}));
  const {height}=graph.anchors(nodes);
  assert.ok(height>2000);
  assert.ok(nodes[2].ax<nodes[1].ax && nodes[1].ax<nodes[3].ax && nodes[3].ax<nodes[0].ax);
  const pos=nodes.map(n=>n.ay);
  graph.anchors([...nodes].reverse());
  assert.deepEqual(nodes.map(n=>n.ay),pos);
});
