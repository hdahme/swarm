function missionHandoff(tasks, activity) {
  const {runState,events=[],steps=[],verdict}=activity;
  const pending=tasks.filter(t=>["ready","running"].includes(t.state));
  const active=pending.filter(t=>t.state==="running");
  const last=events.find(e=>e.t==="published" && tasks.some(t=>t.id===e.k && t.worker==="t3"));
  const receipt=last?"Swarm received "+last.k+" from T3 at "+new Date(last.at*1000).toLocaleTimeString()+". ":"";
  if(tasks.some(t=>t.state==="failed"))return ["Needs attention","Inspect the failed step before retrying."];
  if(runState==="paused" && events.find(e=>["pause","resume","estimated spend limit reached"].includes(e.t))?.t==="estimated spend limit reached")return ["Budget reached","The next reservation exceeds the remaining estimated budget."];
  if(runState==="paused")return ["Paused","Resume the mission to dispatch more work."];
  if(runState==="complete")return ["Mission closed",receipt+"Outcome · "+verdict];
  if(pending.some(t=>t.worker==="manual"))return ["Your input needed","Open the waiting task to continue."];
  const working=active.some(t=>t.worker==="t3");
  const queued=pending.some(t=>t.worker==="t3" && t.state==="ready");
  const swarm=active.filter(t=>t.worker!=="t3");
  const roles=[...new Set(swarm.map(t=>t.role))].join(", ");
  if(working)return [swarm.length?"T3 and Swarm working":"T3 working","Swarm will review the returned evidence automatically."+(roles?" Also running · "+roles:"")];
  if(queued)return ["Swarm → T3",receipt+"Queued for the next available T3 slot. Swarm handles dispatch automatically."+(roles?" Also running · "+roles:"")];
  const next=swarm.length?swarm:pending;
  if(!next.length)return ["Checking status",receipt+"No active or queued task is visible."];
  const phase=next[0].id.split("_")[0];
  const action=({survey:"Independent maps will be combined into research seeds.",idea:"The director will compare proposals.",director:"The director is deciding what to test, revise or close.",challenge:"Approved designs go straight to the T3 queue.",design:"Independent design review comes next.",judge:"The director will use the verdict to plan the next step.",closure:"An independent reviewer is checking whether to close the mission."})[phase]||"Swarm will collect the checks for review.";
  const retry=steps.some(t=>t.state==="queued");
  return ["Swarm has the next step",receipt+(retry?"Automatic retry scheduled. ":"")+(roles||"Queued · "+next[0].role)+". "+action+" No action needed."];
}

function missionConsole(p, tasks, activity, esc) {
  if (!p?.mission) return "";
  const paragraph = (title,value) => value ? '<p class="copy"><b>'+esc(title)+'</b> · '+esc(value)+'</p>' : "";
  const link = (id,label) => '<button class="tiny" data-node="'+esc(id)+'">'+esc(label)+'</button>';
  const head = (label,number) => '<div><small>'+esc(label)+'</small><br><strong>'+esc(number)+'</strong></div>';
  const idea = ([key,x]) => '<div class="missionItem"><div class="row spread">'+link(key,x.mechanism)+
    '<small>'+esc(x.state)+'</small></div>'+paragraph("Prediction",x.prediction)+
    (p.pairings?.[key]?paragraph("Seed",p.pairings[key].map(id=>p.survey_roles[Number(id.split("_")[1])]).join(" × ")):"")+
    paragraph("Control",x.control)+paragraph("Stop",x.stop)+paragraph("Value",x.value)+paragraph("Prior work",x.prior||x.duplicate)+
    paragraph("Evidence",x.finding)+paragraph("Next",x.next)+'</div>';
  const entry = d => '<div class="missionItem">'+link(d.task,d.action+" · "+(d.idea||"mission"))+
    paragraph("Decision",d.reason)+paragraph("Reflection",d.reflection)+paragraph("Challenge",d.challenge)+
    paragraph("Finding",d.finding?.evidence)+paragraph("Next",d.finding?.next)+paragraph("Protocol",d.protocol)+'</div>';
  const evidence = tasks.filter(t=>/^(trial|independent|adversary|audit|replay|judge)_/.test(t.id));
  function laneCard(x) {
    const ids=[x.parent,x.challenge,x.latest,...(x.iteration?["audit","replay","independent","adversary","judge"].map(k=>k+"_"+x.iteration):[])];
    const jobs=tasks.filter(t=>ids.includes(t.id));
    const current=jobs.filter(t=>["running","ready","failed"].includes(t.state));
    const receipts=(activity.receipts||[]).filter(e=>ids.includes(e.key));
    const priced=receipts.filter(e=>Number.isFinite(e.usd));
    const spend=priced.length?" · $"+priced.reduce((s,e)=>s+e.usd,0).toFixed(2)+" reported":"";
    return '<article class="missionItem"><small>'+esc(x.selected+" · "+x.status+spend)+'</small><br><strong>'+
      esc(p.portfolio[x.selected].mechanism.slice(0,115))+'</strong><div class="row">'+
      (current.length?current:jobs.slice(-1)).map(t=>link(t.id,t.role+" · "+t.state)).join("")+
      '</div><small>'+esc([...new Set(jobs.map(t=>t.worker).filter(w=>w!=="manual"))].join(" / "))+'</small></article>';
  }
  const [owner,handoff]=missionHandoff(tasks,activity);
  const selected = p.portfolio[p.selected];
  const last = p.journal.at(-1);
  const waiting = tasks.filter(t=>t.state==="failed");
  const deadline = new Date(p.deadline*1000).toLocaleString();
  const memory = p.memory.map(x=>'<div class="missionItem"><button class="tiny" data-run="'+esc(x.run)+'">'+
    esc(x.task+" · "+x.decision)+'</button>'+paragraph("Mechanism",x.mechanism)+
    paragraph("Evidence",x.evidence)+paragraph("Revisit",x.revisit)+'</div>').join("");
  return '<section class="panel mission"><div class="row spread"><strong>Mission control · '+esc(p.status)+
    '</strong><small>Deadline · '+esc(deadline)+'</small></div><div class="handoff"><strong>'+esc(owner)+'</strong> · '+esc(handoff)+'</div><div class="missionStats">'+
    head("Active slots",activity.running)+head("Peak concurrent",activity.peak)+head("Wave size",p.width||p.breadth)+
    head("Waves",p.spend_mode?p.waves:p.waves+" / "+p.max_waves)+head("T3 trials",p.spend_mode?p.iteration:p.iteration+" / "+p.rounds)+'</div>'+
    (p.balanced?paragraph("Provider calls · estimated USD",Object.entries(activity.providers||{}).map(([name,x])=>name+" "+x.calls+" ($"+(x.cents/100).toFixed(2)+")").join(" · ")):"")+
    (waiting.length?'<p>Needs attention · '+waiting.map(t=>link(t.id,t.role)).join(" ")+'</p>':"")+
    (p.batch?'<div class="laneCards">'+Object.values(p.batch).map(laneCard).join("")+'</div>' :paragraph("Current hypothesis",selected?.mechanism))+paragraph("Why",p.reason)+
    paragraph("Latest reflection",last?.reflection)+
    paragraph("Conclusion",["success","exhausted","invalid"].includes(p.status)?last?.protocol:"")+
    (p.audit_target ? paragraph("T3 audit",p.audit_match==null?"Pending":p.audit_match?"Matched":"Unconfirmed"):"")+
    paragraph("Sandbox check",p.replay===true?"Metric matched":p.replay===false?"Mismatch or failed reproduction":p.reproduce?"No completed comparison yet":"Not authorized")+
    (p.lenses && p.status!=="surveying"?'<details><summary>Assigned research perspectives</summary>'+
      Object.entries(p.lenses).map(([id,x])=>'<div class="missionItem">'+link(id,x.name+((p.independent||[]).includes(id)?" · Independent proposal":""))+
        paragraph("Question",x.question)+'</div>').join("")+'</details>':"")+
    (p.landscape?'<details><summary>Research landscape · '+Object.keys(p.landscape).length+' / '+p.breadth+'</summary>'+
      Object.entries(p.landscape).map(([id,x])=>'<div class="missionItem">'+link(id,p.survey_roles[Number(id.split("_")[1])])+
        paragraph("Frontier",x.frontier)+paragraph("Distant analogy",x.analogy)+paragraph("Blind spot",x.blindspot)+'</div>').join("")+'</details>':"")+
    '<details><summary>Hypotheses · '+Object.keys(p.portfolio).length+'</summary>'+
    Object.entries(p.portfolio).map(idea).join("")+'</details>'+
    '<details><summary>Decision journal · '+p.journal.length+'</summary>'+[...p.journal].reverse().map(entry).join("")+'</details>'+
    '<details><summary>Evidence · '+evidence.length+'</summary>'+evidence.map(t=>link(t.id,t.role+" "+t.id.split("_")[1]+" · "+t.state)).join(" ")+'</details>'+
    '<details><summary>Project memory · '+p.memory.length+'</summary>'+memory+'</details></section>';
}

function missionForm() {
  const form=$("missionForm"), dialog=$("missionDialog");
  $("newMission").onclick=()=>dialog.showModal();
  $("cancelMission").onclick=()=>dialog.close();
  form.onsubmit=async event=>{
    event.preventDefault();
    const fields=new FormData(form);
    const request={confirmed:true,approve_t3:true};
    for(const k of ["goal","repo","target","audit_target","criteria","src"]) request[k]=fields.get(k).trim();
    for(const k of ["hours","waves","deliveries","breadth","lanes","limit"]) request[k]=Number(fields.get(k));
    for(const k of ["memory","reproduce","gemini","balanced","contrast","landscape"]) request[k]=fields.has(k);
    if(fields.get("ceiling")) request.ceiling=Number(fields.get("ceiling"));
    if(fields.get("spend")) request.spend_cents=100*Number(fields.get("spend"));
    request.angles=fields.get("angles").split(/\r?\n/).map(x=>x.trim()).filter(Boolean);
    request.inspect=fields.get("inspect").split(/\r?\n/).map(x=>x.trim()).filter(Boolean);
    request.approve_execution=request.reproduce;
    if (!confirm((request.spend_cents?"Use an estimated $"+request.spend_cents/100+" budget instead of attempt, wave and trial limits. Actual charges may exceed estimates in ":"Allow up to "+(request.ceiling||request.limit)+" attempts including up to "+request.deliveries+" T3 deliveries in ")+request.repo+"?\n"+
      "Up to "+request.lanes+" simultaneous trials. Parallel workers may write separate trial directories and share their receipt.txt and latest.csv for review. Models may incur charges. T3 can edit this checkout. "+
      (request.memory?"Project findings will be shared with mission workers. ":"")+
      (request.inspect.length?"Review files shared with audit workers: "+request.inspect.join(", ")+". ":"")+
      (request.audit_target?"Authorize a separate T3 audit per trial using "+request.audit_target+" under its thread permissions. ":"")+
      (request.reproduce?"Allow independent generated Python in the offline sandbox.":"No sandbox reproduction."))) return;
    $("launchMission").disabled=true;
    try {
      const run=await api("mission",request);
      dialog.close();
      selectRequest({id:run});
    } catch(e) { $("missionError").textContent=e.message; }
    finally { $("launchMission").disabled=false; }
  };
}
if (typeof module!=="undefined") module.exports={missionConsole,missionHandoff};
