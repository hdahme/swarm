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

function messageWeight(characters, count) {
  return Math.min(6,1.2+.65*Math.log2(count)+.66*Math.log2(1+characters/300));
}

// Force-directed layout of recorded inbox deliveries. No planned edges.
function communicationPanel() {
  const svg = $("network"), list = $("deliveries"), group = $("groupBy");
  const colors = {codex:"#6450bd",claude:"#b65a30",manual:"#14796b",
    antigravity:"#2866bb",opencode:"#a13d79",experiment:"#7a6a26",demo:"#187968"};
  let run, selected, vertices=[], links=[], deliveries=[], drag, frame, ticks;
  const width=900, height=520;
  const score=n=>(100*n.rank).toFixed(1)+"% centrality";
  const name = t => data.run.mode==="demo" ? "demo" : t.worker.split(":")[0];
  const short = s => s.length>22?s.slice(0,21)+"…":s;
  const identity = t => group.value==="worker" ? t.worker : t.id;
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
    for(const e of deliveries) e.el.setAttribute("d",messageCurve(e));
  }
  function highlight(seq) {
    for(const e of deliveries) {
      const active=seq ? seq===e.seq : !selected||selected===e.from||selected===e.to;
      e.el.style.opacity=active?(seq?1:.78):.09;
      e.el.setAttribute("stroke",seq===e.seq?"#34188e":"#8877ba");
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
      n.vx+=(width/2-n.x)*.006;
      n.vy+=(height/2-n.y)*.011;
    }
    for (let i=0;i<vertices.length;i++) for (let j=0;j<i;j++) {
      const a=vertices[i],b=vertices[j],x=b.x-a.x||.01,y=b.y-a.y||.01;
      const d=Math.max(1,Math.hypot(x,y));
      const f=Math.min(15,26000/(d*d)+Math.max(0,105-d)*.12)/d;
      a.vx-=x*f; a.vy-=y*f; b.vx+=x*f; b.vy+=y*f;
      if(Math.abs(x)<174 && Math.abs(y)<100) {
        const dy=Math.sign(y)*(100-Math.abs(y))*.15;
        a.vy-=dy; b.vy+=dy;
      }
    }
    for(const {from:a,to:b,count} of links) {
      if(a===b) continue;
      const x=b.x-a.x,y=b.y-a.y,d=Math.hypot(x,y)||1;
      const f=(d-220)*.019*Math.min(2,Math.sqrt(count))/d;
      a.vx+=x*f; a.vy+=y*f; b.vx-=x*f; b.vy-=y*f;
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
    ticks=135;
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
        Object.assign(n,{sent:0,got:0,loops:0,provider:name(t),label:group.value==="worker" ? (name(t)==="demo"?"Demo":k) : t.role});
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
    svg.innerHTML='<defs><marker id="tip" markerWidth="10" markerHeight="10" refX="10" refY="5" orient="auto" markerUnits="userSpaceOnUse"><path d="M0,0 L10,5 L0,10 Z" fill="#625098"/></marker></defs>'+
      deliveries.map(e=>'<path data-edge="'+e.seq+'" fill="none" stroke-width="'+messageWeight(e.source.output.length,e.route.count)+'" marker-end="url(#tip)"><title>'+
      esc(e.source.role+' → '+e.target.role+' · '+e.source.output.length.toLocaleString()+' characters · '+e.route.count+' on this route · '+new Date(e.at*1000).toLocaleTimeString())+'</title></path>').join("")+
      vertices.map((n,i)=>{
        return '<g tabindex="0" role="button" data-v="'+i+'" aria-label="'+esc(n.label)+'"><title>'+esc(n.label+' · '+n.provider+' · '+score(n)+' · '+n.sent+' sent / '+n.got+' received')+
          '</title><circle r="'+n.r+'" fill="'+colors[n.provider]+'" stroke-width="3"/><text y="5" fill="white">'+(n.sent+n.got)+'</text><text y="'+(n.r+18)+'" class="roleLabel">'+esc(short(n.label))+'</text></g>';
      }).join("") + (vertices.length?"":'<text x="450" y="260" fill="#63736e">Waiting for the first delivery</text>');
    const edges=svg.querySelectorAll("path[marker-end]");
    deliveries.forEach((e,i)=>{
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
      drag.node.x=p.x;drag.node.y=p.y;constrain(drag.node);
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
