function requestStatus(r) {
  if (!r.steps.length) return r.state === "planning" ? "Planning" :
    r.state === "failed" ? "Planning failed" : "Interrupted";
  if (r.steps.some(t => t.state === "failed")) return "Needs attention";
  if (r.state === "paused") return "Paused";
  if (r.state === "complete") return ({
    unresolved:"Unresolved", blocked:"Blocked", exhausted:"Exhausted", success:"Verified",
    invalid:"Invalid premise", budget:"Budget reached"
  })[r.verdict] || "Complete";
  if (r.steps.some(t => t.state === "queued" && t.worker==="t3")) return "Waiting for T3";
  if (r.steps.some(t => t.state === "queued")) return "Retry scheduled";
  if (r.steps.some(t => t.worker === "t3" && t.state === "running")) return "T3 working";
  if (r.steps.some(t => t.state === "ready" && t.worker === "manual")) return "Needs input";
  if (r.steps.some(t => t.k?.startsWith("swarm_") && ["ready","running"].includes(t.state))) return "Review";
  return r.steps.some(t => t.state === "running") ? "Running" : "Ready";
}

function requestGroups(rows, query, liveOnly, selected, folder="inbox") {
  const groups = new Map();
  const priority = r => ["Blocked","Paused","Needs attention","Needs input","Planning failed","Interrupted","Unresolved","Budget reached"].includes(requestStatus(r)) ? 0 : 1;
  for (const r of [...rows].sort((a,b)=>priority(a)-priority(b))) {
    if (folder !== "all" && (r.folder || "inbox") !== folder) continue;
    const key = r.repo || r.project || (r.mode === "demo" ? "Demos" : "Local runs");
    if (liveOnly && r.state === "complete" && r.id !== selected) continue;
    if (![key, r.goal, r.id, requestStatus(r), ...r.steps.map(t=>t.role)]
      .join(" ").toLowerCase().includes(query.toLowerCase().trim())) continue;
    if (!groups.has(key)) groups.set(key, []);
    groups.get(key).push(r);
  }
  return groups;
}

function requestPanel(select) {
  const panel = $("requests"), closed = new Set();
  let rows = [], selected = "", lastKey = "";
  function paint() {
    const groups = requestGroups(rows, $("findRequest").value, $("openOnly").checked, selected, $("requestFolder").value);
    const active = rows.filter(r => ["active","planning"].includes(r.state)).length;
    $("activeRequests").textContent = active + " active";
    const key = JSON.stringify([selected, [...groups], [...closed]]);
    if (key === lastKey) return;
    lastKey = key;
    const focus = panel.contains(document.activeElement) ? document.activeElement.dataset.key : null;
    const scroll = panel.scrollTop;
    panel.replaceChildren();
    if (!groups.size) panel.textContent = rows.length ? "No matching requests" : "No requests yet";
    for (const [path, requests] of groups) {
      const group = document.createElement("section");
      const folder = document.createElement("button");
      folder.className = "projectRow";
      folder.title = path;
      folder.dataset.key = "folder:" + path;
      folder.setAttribute("aria-expanded", String(!closed.has(path)));
      folder.innerHTML = '<span>' + (closed.has(path) ? "▸" : "▾") + '</span><b>' +
        esc(path.split("/").pop()) + '</b><small>' + requests.length + '</small>';
      folder.onclick = () => { closed.has(path) ? closed.delete(path) : closed.add(path); paint(); };
      group.append(folder);
      panel.append(group);
      if (closed.has(path)) continue;
      for (const r of requests) {
        const row = document.createElement("button");
        row.className = "requestRow";
        row.dataset.key = r.id;
        row.setAttribute("aria-current", String(selected === r.id));
        row.title = r.goal + " · " + new Date(r.created * 1000).toLocaleString();
        const status = requestStatus(r), done = r.steps.filter(t => t.state === "done").length;
        const color = ["Needs attention","Planning failed","Interrupted","Unresolved","Blocked","Budget reached"].includes(status)
          ? "#b23d32" : status === "Complete" ? "#16735b" :
          ["Paused","Needs input","Waiting for T3"].includes(status) ? "#975900" : "#6843b6";
        row.innerHTML = '<span class="requestTitle">' + esc(r.goal) + '</span>' +
          '<small style="color:' + color + '">● ' + status + '</small><small>' +
          (r.commissioned && r.rounds != null ? "R" + r.iteration + "/" + r.rounds + " · " : "") + (r.steps.length ? done + "/" + r.steps.length : esc(r.planner)) + '</small>';
        row.onclick = () => select(r);
        const line = document.createElement("div");
        line.className = "requestLine";
        const menu = document.createElement("select");
        menu.setAttribute("aria-label", "Organize " + r.goal);
        menu.title = "Organize request · work continues in every folder";
        menu.add(new Option("•••", ""));
        for (const [value, label] of [["inbox", r.folder === "resolved" ? "Reopen" : "Unhide"],
                                       ["resolved", "Resolve"], ["hidden", "Hide"]]) {
          if (value !== (r.folder || "inbox")) menu.add(new Option(label, value));
        }
        if (r.folder) row.querySelector("small").append(" · " + r.folder);
        menu.onchange = async () => {
          const folder = menu.value;
          if (!folder) return;
          menu.disabled = true;
          try {
            await api("organize", {r:r.id, folder});
            if (selected === r.id && $("requestFolder").value !== "all") {
              select({id:""});
            } else await refresh();
          } catch (error) {
            $("alerts").textContent = error.message;
          } finally {
            menu.value = "";
            menu.disabled = false;
          }
        };
        line.append(row, menu);
        group.append(line);
        if (r.id !== selected) continue;
        for (const t of r.steps) {
          const step = document.createElement("button");
          step.className = "requestStep";
          step.dataset.key = r.id + "/" + t.k;
          step.title = t.role + " · " + t.worker + " · " + t.state;
          step.setAttribute("aria-label", step.title);
          step.dataset.state = t.state;
          step.innerHTML = '<span>' + ({done:"✓",running:"●",failed:"!",ready:"◉",queued:"◷"}[t.state] || "○") +
            '</span><span>' + esc(t.role) + '<br><small>' + esc(t.worker) + '</small></span><small>' + esc(t.state) + '</small>';
          step.onclick = () => select(r, t.k);
          group.append(step);
        }
      }
    }
    if (focus) [...panel.querySelectorAll("button")].find(b=>b.dataset.key === focus)?.focus({preventScroll:true});
    panel.scrollTop = scroll;
  }
  $("requestFolder").onchange = () => {
    $("openOnly").checked = false;
    paint();
  };
  $("findRequest").oninput = $("openOnly").onchange = paint;
  return (items, current) => { rows = items; selected = current; paint(); };
}
if (typeof module !== "undefined") module.exports = { requestStatus, requestGroups };
