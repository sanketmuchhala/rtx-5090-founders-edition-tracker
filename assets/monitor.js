(() => {
  "use strict";
  const API = "https://rtx-5090-founders-edition-tracker-production.up.railway.app";
  const GH = "https://api.github.com/repos/sanketmuchhala/rtx-5090-founders-edition-tracker/actions/workflows/check-stock.yml/runs?per_page=12";
  let githubFetchedAt = 0;
  const fmt = (value) => value ? new Date(value).toLocaleString(undefined, {dateStyle:"medium",timeStyle:"medium",timeZone:"UTC"}) + " UTC" : "—";
  const esc = (value) => String(value ?? "").replace(/[&<>"']/g, (c) => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
  const age = (value) => { if (!value) return "No check recorded"; const m = Math.max(0, Math.floor((Date.now()-Date.parse(value))/60000)); return m < 1 ? "less than a minute ago" : `${m} minute${m===1?"":"s"} ago`; };
  async function loadRailway() {
    const utcDate=new Date().toISOString().slice(0,10);
    document.getElementById("today-dataset").href=`https://raw.githubusercontent.com/sanketmuchhala/rtx-5090-founders-edition-tracker/main/data/check-history/${utcDate}.csv`;
    const [ops, status] = await Promise.all([fetch(`${API}/api/ops/status`,{cache:"no-store"}),fetch(`${API}/api/status`,{cache:"no-store"})]);
    if (!ops.ok || !status.ok) throw new Error("Railway API returned an error");
    const data=await ops.json(), latest=await status.json();
    const counts=data.checks_by_source||{}, requests=data.requests_by_source||{};
    const total=Object.values(counts).reduce((a,b)=>a+b,0);
    document.getElementById("railway-count").textContent=total;
    document.getElementById("check-breakdown").textContent=`Railway: ${counts["railway-scheduler"]||0} · GitHub-triggered: ${counts["github-actions"]||0} · Website: ${counts.website||0}`;
    document.getElementById("railway-start").textContent=`Process started ${fmt(data.started_at)}`;
    document.getElementById("railway-last").textContent=fmt(data.checked_at||latest.last_checked);
    document.getElementById("railway-age").textContent=age(data.checked_at||latest.last_checked);
    document.getElementById("github-reused").textContent=(data.reused_by_source||{})["github-actions"]||0;
    document.getElementById("dataset-count").textContent=data.dataset_commits||0;
    const datasetConfig=document.getElementById("dataset-config");
    datasetConfig.textContent=data.dataset_logging_enabled
      ? `${data.dataset_commit_errors||0} commit errors since process start`
      : "Railway TRACKER_GITHUB_TOKEN is not configured";
    datasetConfig.classList.toggle("monitor-error",!data.dataset_logging_enabled);
    document.getElementById("dataset-last").textContent=data.dataset_last_commit
      ? `Most recent: ${fmt(data.dataset_last_commit.at)}`
      : "Most recent commit: —";
    document.getElementById("api-health").textContent="Railway: connected";
    document.getElementById("monitor-sub").classList.remove("monitor-error");
    document.getElementById("monitor-title").textContent="Checker activity is available";
    document.getElementById("monitor-sub").textContent=`Railway check interval is ${Math.round(data.check_interval_seconds/60)} minutes. GitHub calls reuse a recent result when available.`;
    const events=(data.events||[]).slice(0,30);
    document.getElementById("railway-events").innerHTML=events.length?events.map(e=>{
      const statuses=e.statuses?Object.entries(e.statuses).map(([k,v])=>`${k}: ${v}`).join(" · "):e.detail||"—";
      const action=e.action==="reused_recent_check"?"Reused recent result":e.action==="check_error"?"Check error":e.action==="dataset_commit"?"Committed check dataset":e.action==="dataset_commit_error"?"Dataset commit failed":"Retailer check";
      return `<tr><td>${esc(fmt(e.at))}</td><td>${esc(e.source)}</td><td>${esc(action)}</td><td>${esc(statuses)}</td></tr>`;
    }).join(""):`<tr><td colspan="4">No runtime events recorded yet. The scheduler checks once when Railway starts.</td></tr>`;
    document.getElementById("updated-at").textContent=fmt(new Date().toISOString());
  }
  async function loadGitHub() {
    githubFetchedAt=Date.now();
    const response=await fetch(GH,{headers:{Accept:"application/vnd.github+json"},cache:"no-store"});
    if(!response.ok) throw new Error(`GitHub API ${response.status}`);
    const payload=await response.json(), runs=payload.workflow_runs||[];
    document.getElementById("github-runs").innerHTML=runs.length?runs.map(run=>{
      const start=run.run_started_at||run.created_at, end=run.updated_at;
      const mins=start&&end?Math.max(0,Math.round((Date.parse(end)-Date.parse(start))/60000)):null;
      const state=run.conclusion||run.status||"unknown";
      return `<tr><td>${esc(fmt(start))}</td><td>${esc(run.display_title||run.name||"Stock check")}</td><td><span class="run-badge ${esc(state)}">${esc(state.replaceAll("_"," "))}</span></td><td>${mins===null?"Running":`${mins} min`}</td><td><a href="${esc(run.html_url)}" target="_blank" rel="noopener noreferrer">Run summary ↗</a></td></tr>`;
    }).join(""):`<tr><td colspan="5">No workflow runs returned.</td></tr>`;
  }
  async function refresh(forceGithub=false) {
    const button=document.getElementById("refresh-monitor"); button.disabled=true;
    const railwayTask=loadRailway().catch(error=>{
      document.getElementById("api-health").textContent="Railway: unavailable";
      document.getElementById("monitor-title").textContent="Some checker activity is unavailable";
      document.getElementById("monitor-sub").textContent=String(error);
      document.getElementById("monitor-sub").classList.add("monitor-error");
      document.getElementById("railway-events").innerHTML='<tr><td colspan="4">Railway runtime telemetry could not be loaded. GitHub Actions history may still be available.</td></tr>';
    });
    const githubTask=(forceGithub || Date.now()-githubFetchedAt>=300000)
      ? loadGitHub().catch(()=>{document.getElementById("github-note").textContent="Could not load GitHub Actions history right now. Try again in a few minutes.";})
      : Promise.resolve();
    try { await Promise.all([railwayTask,githubTask]); }
    finally { button.disabled=false; }
  }
  document.addEventListener("DOMContentLoaded",()=>{document.getElementById("refresh-monitor").addEventListener("click",()=>refresh(true));refresh();setInterval(()=>refresh(false),60000);});
})();
