"use client";

import Link from "next/link";
import { useCallback, useEffect, useState, type FormEvent } from "react";
import { requestApi } from "../lib/api";
import { BackendStatusCard } from "./BackendStatusCard";

type RecordBase = { id: number; title: string; description: string | null; target_date: string | null; status: string };
type Goal = RecordBase;
type Project = RecordBase & { goal_id: number | null };
type Task = { id: number; title: string; due_at: string | null; due_confirmed: boolean; priority: number; status: string; created_via: string; source_links?: Array<{ source_item_id: number; candidate_id: number | null; locator: Record<string, unknown>; evidence_text: string }> };
type Proposal = { id: number; candidate_id: number | null; kind: string; summary: string; rationale: string | null; payload: Record<string, unknown>; before_snapshot: Record<string, unknown> | null; candidate?: { id: number; source_item_id: number; evidence_text: string; locator: Record<string, unknown>; source_title: string } };
type AuditEntry = { id: number; timestamp: string; actor: string; action: string; entity_type: string; entity_id: number | null; before: unknown; after: unknown; proposal_id: number | null; source_item_id: number | null };
type Data = { goals: Goal[]; projects: Project[]; tasks: Task[]; proposals: Proposal[]; audit: AuditEntry[] };
const errorText = (error: unknown) => error instanceof Error ? error.message : "The local service could not complete the request.";
const value = (form: HTMLFormElement, key: string) => String(new FormData(form).get(key) ?? "").trim();

export default function PlanningWorkspace() {
  const [data, setData] = useState<Data | null>(null);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [busy, setBusy] = useState("");
  const refresh = useCallback(async () => {
    const [goals, projects, tasks, proposals, audit] = await Promise.all([
      requestApi<Goal[]>("goals"), requestApi<Project[]>("projects"), requestApi<Task[]>("tasks"),
      requestApi<Proposal[]>("proposals?status=pending"), requestApi<AuditEntry[]>("audit?limit=100"),
    ]);
    setData({ goals, projects, tasks, proposals, audit });
  }, []);
  useEffect(() => {
    let current = true;
    Promise.all([
      requestApi<Goal[]>("goals"), requestApi<Project[]>("projects"), requestApi<Task[]>("tasks"),
      requestApi<Proposal[]>("proposals?status=pending"), requestApi<AuditEntry[]>("audit?limit=100"),
    ]).then(([goals, projects, tasks, proposals, audit]) => {
      if (current) setData({ goals, projects, tasks, proposals, audit });
    }).catch(err => { if (current) setError(errorText(err)); });
    return () => { current = false; };
  }, []);

  async function run(message: string, action: () => Promise<void>) {
    if (busy) return;
    setBusy(message); setError(""); setNotice("");
    try {
      try { await action(); }
      catch (err) {
        setError(`The server did not confirm the action: ${errorText(err)}`);
        try { await refresh(); } catch { /* Current state remains visible for manual reconciliation. */ }
        return;
      }
      try { await refresh(); setNotice(message); }
      catch (err) { setError(`The action may have succeeded, but the view did not refresh: ${errorText(err)}`); }
    } finally { setBusy(""); }
  }
  function create(event: FormEvent<HTMLFormElement>, type: "goals" | "projects" | "tasks") {
    event.preventDefault();
    const form = event.currentTarget;
    const body: Record<string, unknown> = { title: value(form, "title"), description: value(form, "description") || null };
    if (type !== "tasks") body.target_date = value(form, "target_date") || null;
    if (type === "projects") body.goal_id = value(form, "goal_id") ? Number(value(form, "goal_id")) : null;
    if (type === "tasks") {
      body.due_at = value(form, "due_at") || null; body.due_confirmed = Boolean(body.due_at);
      body.priority = Number(value(form, "priority") || 2);
      body.project_id = value(form, "project_id") ? Number(value(form, "project_id")) : null;
    }
    void run("Saved.", async () => { await requestApi(type, "POST", body); form.reset(); });
  }

  return <main className="workspace inbox planning">
    <header className="appbar"><span className="brand">LifeOS</span><BackendStatusCard /></header>
    <nav aria-label="Workspace sections"><Link href="/">Weekly availability</Link><Link href="/intake">Intake</Link><Link href="/inbox">Inbox</Link><span aria-current="page">Planning & approvals</span></nav>
    <div className="section-title"><h1>Planning & approvals</h1></div>
    <p role="status">{busy || notice || (!data ? "Loading planning data…" : "")}</p>
    {error && <p role="alert" className="error">{error}</p>}
    <section className="panel"><h2>Pending proposals</h2>
      {data?.proposals.length === 0 && <p>No proposals need review.</p>}
      <ul>{data?.proposals.map(proposal => <li className="inbox-record" key={proposal.id}>
        <h3>{proposal.summary}</h3><p>{proposal.kind.replaceAll("_", " ")} · proposal #{proposal.id}{proposal.candidate_id ? ` · candidate #${proposal.candidate_id}` : ""}</p>
        {proposal.rationale && <p>{proposal.rationale}</p>}
        {proposal.candidate && <><p>From {proposal.candidate.source_title} · source #{proposal.candidate.source_item_id} · {Object.entries(proposal.candidate.locator).map(([key,val])=>`${key}: ${String(val)}`).join(" · ")}</p><blockquote>{proposal.candidate.evidence_text}</blockquote></>}
        <h4>Proposed changes</h4><pre>{JSON.stringify(proposal.payload, null, 2)}</pre>
        <h4>Before</h4><pre>{proposal.before_snapshot ? JSON.stringify(proposal.before_snapshot, null, 2) : "No existing record"}</pre>
        <div className="actions"><button className="primary" disabled={Boolean(busy)} onClick={() => void run("Proposal applied.", async () => { await requestApi(`proposals/${proposal.id}/approve`, "POST", {}); setData(current => current && { ...current, proposals: current.proposals.filter(row => row.id !== proposal.id) }); })}>Approve</button>
          <button disabled={Boolean(busy)} onClick={() => void run("Proposal rejected.", async () => { await requestApi(`proposals/${proposal.id}/reject`, "POST", {}); setData(current => current && { ...current, proposals: current.proposals.filter(row => row.id !== proposal.id) }); })}>Reject</button></div>
      </li>)}</ul>
    </section>
    <section className="panel"><h2>Tasks</h2>
      <form className="form-fields" onSubmit={e => create(e, "tasks")}>
        <label className="field"><span>Task title</span><input name="title" required maxLength={200}/></label>
        <label className="field"><span>Description</span><input name="description" maxLength={4000}/></label>
        <label className="field"><span>Due date</span><input name="due_at" type="date"/></label>
        <label className="field"><span>Priority</span><select name="priority" defaultValue="2">{[1,2,3,4].map(n=><option key={n}>{n}</option>)}</select></label>
        <label className="field"><span>Project</span><select name="project_id"><option value="">None</option>{data?.projects.filter(p=>p.status==="active").map(p=><option key={p.id} value={p.id}>{p.title}</option>)}</select></label>
        <button className="primary" disabled={Boolean(busy)}>Add manual task</button>
      </form>
      <ul>{data?.tasks.map(task=><li className="record" key={task.id}><div><strong>{task.title}</strong><p>{task.due_at ? `Due ${task.due_at.slice(0,10)}${task.due_confirmed?" · confirmed":" · unconfirmed"}`:"No due date"} · {task.created_via.replaceAll("_"," ")}</p>
        {task.source_links?.map(link=><div key={link.candidate_id??link.source_item_id}><small>Source #{link.source_item_id}{link.candidate_id ? ` · candidate #${link.candidate_id}` : ""} · {Object.entries(link.locator).map(([key,val])=>`${key}: ${String(val)}`).join(" · ")}</small><blockquote>{link.evidence_text}</blockquote></div>)}</div>
        <div className="actions"><label className="field"><span>Status</span><select aria-label={`Status for ${task.title}`} value={task.status} disabled={Boolean(busy)} onChange={e=>{const status=e.target.value;void run("Task updated.",async()=>{await requestApi(`tasks/${task.id}`,"PATCH",{status});setData(current=>current&&{...current,tasks:current.tasks.map(row=>row.id===task.id?{...row,status}:row)});});}}>{["todo","in_progress","blocked","done","cancelled"].map(s=><option key={s} value={s}>{s.replaceAll("_"," ")}</option>)}</select></label>
          {task.status!=="cancelled"&&<button disabled={Boolean(busy)} onClick={()=>void run("Task cancelled.",async()=>{await requestApi(`tasks/${task.id}`,"DELETE");setData(current=>current&&{...current,tasks:current.tasks.map(row=>row.id===task.id?{...row,status:"cancelled"}:row)});})}>Cancel</button>}</div></li>)}</ul>
    </section>
    <div className="form-fields planning-groups">
      <section className="panel"><h2>Goals</h2><form onSubmit={e=>create(e,"goals")}>
        <label className="field"><span>Title</span><input name="title" required maxLength={200}/></label><label className="field"><span>Description</span><textarea name="description" maxLength={4000}/></label><label className="field"><span>Target date</span><input name="target_date" type="date"/></label><button className="primary" disabled={Boolean(busy)}>Add goal</button></form>
        <ul>{data?.goals.map(g=><li className="record" key={g.id}><div><strong>{g.title}</strong><p>{g.target_date||"No target date"} · {g.status}</p></div>{g.status==="active"&&<div className="actions"><button disabled={Boolean(busy)} onClick={()=>void run("Goal completed.",async()=>{await requestApi(`goals/${g.id}`,"PATCH",{status:"completed"});setData(current=>current&&{...current,goals:current.goals.map(row=>row.id===g.id?{...row,status:"completed"}:row)});})}>Complete</button><button disabled={Boolean(busy)} onClick={()=>void run("Goal archived.",async()=>{await requestApi(`goals/${g.id}`,"DELETE");setData(current=>current&&{...current,goals:current.goals.map(row=>row.id===g.id?{...row,status:"archived"}:row)});})}>Archive</button></div>}</li>)}</ul>
      </section>
      <section className="panel"><h2>Projects</h2><form onSubmit={e=>create(e,"projects")}>
        <label className="field"><span>Title</span><input name="title" required maxLength={200}/></label><label className="field"><span>Description</span><textarea name="description" maxLength={4000}/></label><label className="field"><span>Goal</span><select name="goal_id"><option value="">None</option>{data?.goals.filter(g=>g.status==="active").map(g=><option key={g.id} value={g.id}>{g.title}</option>)}</select></label><label className="field"><span>Target date</span><input name="target_date" type="date"/></label><button className="primary" disabled={Boolean(busy)}>Add project</button></form>
        <ul>{data?.projects.map(p=><li className="record" key={p.id}><div><strong>{p.title}</strong><p>{p.target_date||"No target date"} · {p.status}</p></div>{p.status==="active"&&<div className="actions"><button disabled={Boolean(busy)} onClick={()=>void run("Project completed.",async()=>{await requestApi(`projects/${p.id}`,"PATCH",{status:"completed"});setData(current=>current&&{...current,projects:current.projects.map(row=>row.id===p.id?{...row,status:"completed"}:row)});})}>Complete</button><button disabled={Boolean(busy)} onClick={()=>void run("Project archived.",async()=>{await requestApi(`projects/${p.id}`,"DELETE");setData(current=>current&&{...current,projects:current.projects.map(row=>row.id===p.id?{...row,status:"archived"}:row)});})}>Archive</button></div>}</li>)}</ul>
      </section>
    </div>
    <section className="panel"><h2>Recent audit trail</h2>{data?.audit.length===0&&<p>No audit entries.</p>}
      <ul>{data?.audit.map(row=><li className="record" key={row.id}><div><strong>{row.action.replaceAll("_"," ")}</strong><p>{row.actor} · {row.entity_type} #{row.entity_id??"—"} · {new Date(row.timestamp).toLocaleString()}</p>{row.proposal_id&&<small>Proposal #{row.proposal_id}</small>}{row.source_item_id&&<small> · Source #{row.source_item_id}</small>}</div>
        <details><summary>Before / after</summary><p>Before: {JSON.stringify(row.before)}</p><p>After: {JSON.stringify(row.after)}</p></details></li>)}</ul>
    </section>
  </main>;
}
