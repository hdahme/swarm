// Weighted PageRank over the interaction network. Each delivery strengthens
// both endpoints. Internal handoffs remain visible but cannot inflate ranking.
function rankAgents(vertices, routes) {
  const size=vertices.length;
  if(!size) return;
  const connections=routes.filter(e=>e.from!==e.to);
  for(const v of vertices) {v.degree=0;v.rank=1/size}
  for(const {from,to,count} of connections) {
    from.degree+=count;
    to.degree+=count;
  }
  for(let i=0;i<100;i++) {
    const idle=vertices.reduce((s,v)=>s+(v.degree?0:v.rank),0);
    for(const v of vertices) v.next=(.15+.85*idle)/size;
    for(const {from,to,count} of connections) {
      from.next+=.85*count*to.rank/to.degree;
      to.next+=.85*count*from.rank/from.degree;
    }
    let delta=0;
    for(const v of vertices) {delta+=Math.abs(v.next-v.rank);v.rank=v.next}
    if(delta<1e-9) break;
  }
  const peak=Math.max(...vertices.map(v=>v.rank));
  for(const v of vertices) v.r=Math.sqrt(12**2+((size>12?29:35)**2-12**2)*v.rank/peak);
}

// Clip each curve along its endpoint tangents so arrowheads meet the circles.
function messageCurve({from:a,to:b,lane,route}) {
  const point=(n,angle,r)=>[n.x+r*Math.cos(angle),n.y+r*Math.sin(angle)].join(" ");
  if(a===b) {
    const angle=-Math.PI/2+(lane-(route.count-1)/2)*Math.min(.68,4.7/route.count);
    const reach=Math.min(170,108+route.count*4);
    return "M "+point(a,angle-.21,a.r+1)+" C "+point(a,angle-.48,reach)+" "+
      point(a,angle+.48,reach)+" "+point(a,angle+.21,a.r+3);
  }
  const dx=b.x-a.x,dy=b.y-a.y,d=Math.hypot(dx,dy)||1;
  const bend=Math.min(60,d*.23)+lane*Math.min(32,185/route.count);
  const x=(a.x+b.x)/2-dy/d*bend,y=(a.y+b.y)/2+dx/d*bend;
  return "M "+point(a,Math.atan2(y-a.y,x-a.x),a.r+1)+" Q "+x+" "+y+" "+
    point(b,Math.atan2(y-b.y,x-b.x),b.r+3);
}

function messageWeight(characters,count,peak=12) {
  // A common scale within this run. Text length stays in the inspector.
  return 1.4+7.6*(count-1)/Math.max(1,peak-1,count-1);
}

function functionGroup(t) {
  const id=t.id.split("_")[0];
  if(["idea","research","sources"].includes(id))return "Discover";
  if(["director","design","plan","challenge","closure"].includes(id))return "Decide";
  if(["map","trial","deliver","build"].includes(id)||t.worker==="t3")return "Execute";
  if(["audit","judge","replay","adversary","independent"].includes(id))return "Verify";
  if(/review|audit|test|critic|verify/i.test(t.role))return "Verify";
  if(/plan|design|lead|director/i.test(t.role))return "Decide";
  return /research|source|idea/i.test(t.role)?"Discover":"Execute";
}

function anchors(nodes) {
  const groups=["Discover","Decide","Execute","Verify","Models"].map(label=>({
    label,items:nodes.filter(n=>n.group===label).sort((a,b)=>a.key.localeCompare(b.key,undefined,{numeric:true}))
  })).filter(g=>g.items.length);
  const height=Math.max(520,...groups.map(g=>120*g.items.length+100));
  groups.forEach((g,i)=>{
    g.x=900*(i+.5)/groups.length;
    g.items.forEach((n,j)=>{
      n.ax=g.x+(j%2?1:-1)*(g.items.length>1?17:0);
      n.ay=48+(height-62)*(j+.5)/g.items.length;
      if(!n.placed){n.x=n.ax;n.y=n.ay;n.placed=true}
    });
  });
  return {groups,height};
}

function communicationPanel() {
  const svg = $("network"), list = $("deliveries"), group = $("groupBy");
  const colors = {codex:"#6450bd",claude:"#b65a30",manual:"#14796b",
    t3:"#087a75",antigravity:"#2866bb",opencode:"#a13d79",experiment:"#7a6a26",demo:"#187968"};
  let run, selected, vertices=[], links=[], deliveries=[], drag, frame, ticks;
  const width=900; let height=520;
  const score=n=>(100*n.rank).toFixed(1)+"% centrality";
  const name = t => data.run.mode==="demo" ? "demo" : t.worker.split(":")[0];
  const short = s => s.length>22?s.slice(0,21)+"…":s;
  const role=t=>t.role.split(" · ")[0];
  const identity = t => group.value==="worker" ? t.worker : group.value==="function" ? functionGroup(t)+"/"+role(t) : t.id;
  function renderList() {
    const rows=deliveries.filter(e=>!selected || e.from===selected || e.to===selected);
    $("linkCount").textContent=deliveries.length+" deliveries · "+links.length+" routes";
    $("networkTitle").textContent=selected ? selected.label+" · "+score(selected)+" · "+selected.sent+" sent / "+selected.got+" received" : "Latest handoffs";
    list.innerHTML=rows.map(e=>'<button data-message="'+e.seq+'" data-node="'+esc(e.source.id)+'"><small>'+
      new Date(e.at*1000).toLocaleTimeString()+' · '+e.source.output.length.toLocaleString()+
      ' characters</small><br>'+esc(e.source.role)+' → '+esc(e.target.role)+'</button>').join("") ||
      '<p class="muted">Handoffs appear when a task publishes to another task.</p>';
  }
  function paint() {
    for(const n of vertices) {
      n.el.setAttribute("transform","translate("+n.x+","+n.y+")");
      n.el.querySelector("circle").setAttribute("stroke",n===selected?"#251c47":"#fff");
    }
    for(const e of links) e.el.setAttribute("d",messageCurve(e));
  }
  function highlight(seq) {
    const focus=seq && deliveries.find(e=>e.seq===seq)?.route;
    for(const e of links) {
      const active=focus ? focus===e : !selected||selected===e.from||selected===e.to;
      e.el.style.opacity=active?(focus?1:.66):.07;
      e.el.setAttribute("stroke",focus===e?"#34188e":"#8877ba");
      e.el.style.cursor="pointer";
    }
    for(const b of list.children) b.classList.toggle("lit",!!seq&&b.dataset.message===seq);
  }
  function constrain(n) {
    const pad=n.loops ? 142 : 0;
    n.x=Math.max(pad||90,Math.min(width-(pad||90),n.x));
    n.y=Math.max(pad||50,Math.min(height-(pad||68),n.y));
  }
  function step() {
    for (const n of vertices) {
      n.vx+=(n.ax-n.x)*.15;
      n.vy+=(n.ay-n.y)*.15;
    }
    for(const n of vertices) {
      n.vx*=.74; n.vy*=.74;
      if(drag?.node!==n) {
        n.x+=n.vx;n.y+=n.vy;constrain(n);
      }
    }
  }
  function animate() {
    step();paint();
    if(--ticks>0) frame=requestAnimationFrame(animate);
  }
  function settle() {
    cancelAnimationFrame(frame);
    ticks=36;
    if(matchMedia("(prefers-reduced-motion: reduce)").matches) {
      while(ticks-->0) step();
      paint();
    } else animate();
  }
  function select(n) {
    selected=selected===n?null:n;
    paint();renderList();highlight(null);
  }
  function update(reset=false) {
    const key=data.run.id+"/"+group.value;
    if(run!==key || reset) {selected=null;vertices=[];run=key;}
    const byId=new Map(data.tasks.map(t=>[t.id,t]));
    const map=new Map(), pairs=new Map();
    function vertex(t) {
      const k=identity(t);
      if(!map.has(k)) {
        const a=map.size*2.4;
        const n=vertices.find(v=>v.key===k)||{key:k,x:450+290*Math.cos(a),y:260+165*Math.sin(a),vx:0,vy:0};
        Object.assign(n,{sent:0,got:0,loops:0,group:group.value==="worker"?"Models":functionGroup(t),provider:name(t),label:group.value==="function"?role(t):group.value==="worker" ? (name(t)==="demo"?"Demo":k) : t.role});
        map.set(k,n);
      }
      return map.get(k);
    }
    deliveries=[];
    for (const ev of data.events) {
      if(ev.t!=="received") continue;
      const source=byId.get(ev.detail),target=byId.get(ev.k);
      if(!source||!target)continue;
      const from=vertex(source),to=vertex(target);
      from.sent++;to.got++;
      if(from===to) from.loops++;
      const k=from.key+"|"+to.key;
      if(!pairs.has(k))pairs.set(k,{from,to,count:0});
      const route=pairs.get(k);
      deliveries.push({from,to,source,target,at:ev.at,seq:String(ev.seq),route,lane:route.count++});
    }
    vertices=[...map.values()];links=[...pairs.values()];
    rankAgents(vertices,links);
    const layout=anchors(vertices);
    height=layout.height;
    svg.setAttribute("viewBox","0 0 900 "+height);
    svg.style.minHeight=(height*.76)+"px";
    const peak=Math.max(1,...links.map(e=>e.count));
    for(const route of links){
      const e=deliveries.find(e=>e.route===route);
      Object.assign(route,{seq:e.seq,lane:0,route:{count:1}});
    }
    svg.innerHTML='<defs><marker id="tip" markerWidth="10" markerHeight="10" refX="10" refY="5" orient="auto" markerUnits="userSpaceOnUse"><path d="M0,0 L10,5 L0,10 Z" fill="#625098"/></marker></defs>'+
      layout.groups.map(g=>'<rect x="'+(g.x-450/layout.groups.length+4)+'" y="4" width="'+(900/layout.groups.length-8)+'" height="'+(height-8)+'" rx="16" fill="#e6edf0" opacity=".36"/><text x="'+g.x+'" y="30" style="font-size:12px;letter-spacing:2px;fill:#5b706c">'+g.label.toUpperCase()+'</text>').join("")+
      links.map(e=>'<path data-edge="'+e.seq+'" fill="none" stroke-width="'+messageWeight(0,e.count,peak)+'" marker-end="url(#tip)"><title>'+
      esc(e.from.label+' → '+e.to.label+' · '+e.count+' deliveries')+'</title></path>').join("")+
      vertices.map((n,i)=>{
        return '<g tabindex="0" role="button" data-v="'+i+'" aria-label="'+esc(n.label)+'"><title>'+esc(n.label+' · '+n.provider+' · '+score(n)+' · '+n.sent+' sent / '+n.got+' received')+
          '</title><circle r="'+n.r+'" fill="'+colors[n.provider]+'" stroke-width="3"/><text y="5" fill="white">'+(n.sent+n.got)+'</text><text y="'+(n.r+18)+'" class="roleLabel">'+esc(short(n.label))+'</text></g>';
      }).join("") + (vertices.length?"":'<text x="450" y="260" fill="#63736e">Waiting for the first delivery</text>');
    const edges=svg.querySelectorAll("path[marker-end]");
    links.forEach((e,i)=>{
      e.el=edges[i];
      e.el.onpointerenter=()=>highlight(e.seq);
      e.el.onpointerleave=()=>highlight(null);
      e.el.onclick=()=>{
        if(selected && selected!==e.from && selected!==e.to)select(selected);
        const row=list.querySelector('[data-message="'+e.seq+'"]');
        row?.scrollIntoView({block:"nearest"});
        row?.focus({preventScroll:true});
      };
    });
    vertices.forEach((n,i)=>n.el=svg.querySelector('[data-v="'+i+'"]'));
    drag=null;
    renderList();highlight(null);settle();
  }
  svg.onpointerdown=e=>{
    const g=e.target.closest("[data-v]");
    if(!g)return;
    drag={node:vertices[g.dataset.v],x:e.clientX,y:e.clientY,moved:false};
    svg.setPointerCapture(e.pointerId);
  };
  svg.onpointermove=e=>{
    if(!drag)return;
    const p=new DOMPoint(e.clientX,e.clientY).matrixTransform(svg.getScreenCTM().inverse());
    if(Math.hypot(e.clientX-drag.x,e.clientY-drag.y)>4)drag.moved=true;
    if(drag.moved) {
      drag.node.x=p.x;drag.node.y=p.y;constrain(drag.node);drag.node.ax=drag.node.x;drag.node.ay=drag.node.y;
      settle();
    }
  };
  svg.onpointerup=()=>{if(drag&&!drag.moved)select(drag.node);drag=null};
  svg.onpointercancel=()=>drag=null;
  svg.onkeydown=e=>{
    if(["Enter"," "].includes(e.key)&&e.target.hasAttribute("data-v")){
      e.preventDefault();select(vertices[e.target.dataset.v]);
    }
  };
  list.onpointerover=list.onfocusin=e=>{
    const b=e.target.closest("[data-message]");
    if(b)highlight(b.dataset.message);
  };
  list.onpointerleave=list.onfocusout=()=>highlight(null);
  $("netExpand").onclick=()=>{
    const expanded=$("communication").classList.toggle("expanded");
    $("netExpand").textContent=expanded?"Collapse":"Expand";
    $("netExpand").setAttribute("aria-expanded",String(expanded));
  };
  document.addEventListener("keydown",e=>{
    if(e.key==="Escape" && $("communication").classList.contains("expanded")) $("netExpand").click();
  });
  group.onchange=()=>update(true);
  $("netReset").onclick=()=>update(true);
  return update;
}
