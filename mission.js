function missionConsole(p, tasks, activity, esc) {
  if (!p?.mission) return "";
  const paragraph = (title,value) => value ? '<p class="copy"><b>'+esc(title)+'</b> · '+esc(value)+'</p>' : "";
  const link = (id,label) => '<button class="tiny" data-node="'+esc(id)+'">'+esc(label)+'</button>';
  const head = (label,number) => '<div><small>'+esc(label)+'</small><br><strong>'+esc(number)+'</strong></div>';
  const idea = ([key,x]) => '<div class="missionItem"><div class="row spread">'+link(key,x.mechanism)+
    '<small>'+esc(x.state)+'</small></div>'+paragraph("Prediction",x.prediction)+
    paragraph("Control",x.control)+paragraph("Stop",x.stop)+paragraph("Value",x.value)+paragraph("Prior work",x.prior||x.duplicate)+
    paragraph("Evidence",x.finding)+paragraph("Next",x.next)+'</div>';
  const entry = d => '<div class="missionItem">'+link(d.task,d.action+" · "+(d.idea||"mission"))+
    paragraph("Decision",d.reason)+paragraph("Reflection",d.reflection)+paragraph("Challenge",d.challenge)+
    paragraph("Finding",d.finding?.evidence)+paragraph("Next",d.finding?.next)+paragraph("Protocol",d.protocol)+'</div>';
  const evidence = tasks.filter(t=>/^(trial|independent|adversary|audit|replay|judge)_/.test(t.id));
  const selected = p.portfolio[p.selected];
  const last = p.journal.at(-1);
  const waiting = tasks.filter(t=>t.state==="failed");
  const deadline = new Date(p.deadline*1000).toLocaleString();
  const memory = p.memory.map(x=>'<div class="missionItem"><button class="tiny" data-run="'+esc(x.run)+'">'+
    esc(x.task+" · "+x.decision)+'</button>'+paragraph("Mechanism",x.mechanism)+
    paragraph("Evidence",x.evidence)+paragraph("Revisit",x.revisit)+'</div>').join("");
  return '<section class="panel mission"><div class="row spread"><strong>Mission control · '+esc(p.status)+
    '</strong><small>Deadline · '+esc(deadline)+'</small></div><div class="missionStats">'+
    head("Active slots",activity.running)+head("Peak concurrent",activity.peak)+head("Wave size",p.width||p.breadth)+
    head("Waves",p.waves+" / "+p.max_waves)+head("T3 trials",p.iteration+" / "+p.rounds)+'</div>'+
    (waiting.length?'<p>Needs attention · '+waiting.map(t=>link(t.id,t.role)).join(" ")+'</p>':"")+
    paragraph("Current hypothesis",selected?.mechanism)+paragraph("Why",p.reason)+
    paragraph("Latest reflection",last?.reflection)+
    paragraph("Conclusion",["success","exhausted","invalid"].includes(p.status)?last?.protocol:"")+
    (p.audit_target ? paragraph("T3 audit",p.audit_match==null?"Pending":p.audit_match?"Matched":"Unconfirmed"):"")+
    paragraph("Sandbox check",p.replay===true?"Metric matched":p.replay===false?"Mismatch or failed reproduction":p.reproduce?"No completed comparison yet":"Not authorized")+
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
    for(const k of ["hours","waves","deliveries","breadth","limit"]) request[k]=Number(fields.get(k));
    for(const k of ["memory","reproduce","gemini"]) request[k]=fields.has(k);
    request.inspect=fields.get("inspect").split(/\r?\n/).map(x=>x.trim()).filter(Boolean);
    request.approve_execution=request.reproduce;
    if (!confirm("Allow up to "+request.limit+" attempts including up to "+request.deliveries+" T3 deliveries in "+request.repo+"?\n"+
      "Models may incur charges. T3 can edit this checkout. "+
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
if (typeof module!=="undefined") module.exports={missionConsole};
