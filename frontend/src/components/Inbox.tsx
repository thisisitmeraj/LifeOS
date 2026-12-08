"use client";

import Link from "next/link";
import { useCallback, useEffect, useState } from "react";
import { requestApi, sendRequest } from "../lib/api";
import { BackendStatusCard } from "./BackendStatusCard";

type Candidate = {
  id: number;
  type: string;
  payload: { title: string; due_at: string | null; flags: string[]; extracted_by?: string };
  evidence_text: string;
  locator: Record<string, unknown>;
  confidence: number;
  status: string;
  source_item_id: number;
  source_title: string;
};

type Conflict = {
  id: number;
  type: string;
  involved_candidate_ids: number[];
  involved_candidates: Array<{
    id: number;
    payload: { title: string; due_at: string | null };
    evidence_text: string;
    locator: Record<string, unknown>;
    source_item_id: number;
    source_title: string;
  }>;
  description: string;
  status: string;
  resolution_note: string | null;
};

const locatorText = (locator: Record<string, unknown>) => Object.entries(locator)
  .map(([key, value]) => `${key.replaceAll("_", " ")}: ${String(value)}`).join(" · ");

export default function Inbox() {
  const [candidates, setCandidates] = useState<Candidate[]>([]);
  const [conflicts, setConflicts] = useState<Conflict[]>([]);
  const [proposedIds, setProposedIds] = useState<Set<number>>(new Set());
  const [pending, setPending] = useState("Loading candidates…");
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");

  const refresh = useCallback(async () => {
    const [nextCandidates, nextConflicts, proposals] = await Promise.all([
      requestApi<Candidate[]>("candidates?status=pending"),
      requestApi<Conflict[]>("conflicts?status=open"),
      requestApi<Array<{ candidate_id: number | null }>>("proposals?status=pending"),
    ]);
    setCandidates(nextCandidates);
    setConflicts(nextConflicts);
    setProposedIds(new Set(proposals.flatMap(p => p.candidate_id === null ? [] : [p.candidate_id])));
  }, []);

  useEffect(() => {
    let current = true;
    Promise.all([
      requestApi<Candidate[]>("candidates?status=pending"),
      requestApi<Conflict[]>("conflicts?status=open"),
      requestApi<Array<{ candidate_id: number | null }>>("proposals?status=pending"),
    ]).then(([nextCandidates, nextConflicts, proposals]) => {
      if (current) {
        setCandidates(nextCandidates);
        setConflicts(nextConflicts);
        setProposedIds(new Set(proposals.flatMap(p => p.candidate_id === null ? [] : [p.candidate_id])));
      }
    }).catch(err => {
      if (current) setError(err instanceof Error ? err.message : "The local request failed.");
    }).finally(() => {
      if (current) setPending("");
    });
    return () => { current = false; };
  }, [refresh]);

  async function run(label: string, action: () => Promise<void>) {
    if (pending) return;
    setPending(label);
    setError("");
    setNotice("");
    try {
      await action();
    } catch (err) {
      setError(err instanceof Error ? err.message : "The local request failed.");
      try { await refresh(); } catch { /* Reloading state is safe; never repeat the write automatically. */ }
    } finally {
      setPending("");
    }
  }

  function reject(id: number) {
    void run("Updating candidate…", async () => {
      await sendRequest(`candidates/${id}/reject`, "POST");
      setNotice("Candidate rejected.");
      await refresh();
    });
  }

  function propose(id: number) {
    void run("Creating proposal…", async () => {
      await sendRequest(`candidates/${id}/propose`, "POST", {});
      setProposedIds(ids => new Set(ids).add(id));
      setNotice("Task proposal created for owner review.");
      await refresh();
    });
  }

  function resolve(id: number, note: string) {
    void run("Recording your decision…", async () => {
      await sendRequest(`conflicts/${id}/resolve`, "POST", { resolution_note: note });
      setNotice("Your conflict decision was recorded.");
      await refresh();
    });
  }

  return <main className="workspace inbox">
    <header className="appbar"><span className="brand">LifeOS</span><BackendStatusCard /></header>
    <nav aria-label="Workspace sections">
      <Link href="/">Weekly availability</Link>
      <Link href="/intake">Intake</Link>
      <span aria-current="page">Inbox</span>
      <Link href="/planning">Planning & approvals</Link>
    </nav>
    <div className="section-title"><h1>Extraction inbox</h1></div>
    <p role="status">{pending || notice}</p>
    {error && <p role="alert" className="error">{error}</p>}
    <section className="panel" aria-labelledby="candidate-heading">
      <h2 id="candidate-heading">Pending candidates</h2>
      {!pending && !error && candidates.length === 0 && <p>No pending candidates.</p>}
      <ul>{candidates.map(candidate => <li className="inbox-record" key={candidate.id}>
        <h3>{candidate.payload.title}</h3>
        <p>From {candidate.source_title} · source #{candidate.source_item_id} · {locatorText(candidate.locator)}</p>
        {candidate.payload.due_at && <p>Proposed date · {candidate.payload.due_at}</p>}
        {!!candidate.payload.flags.length && <p>Review flags · {candidate.payload.flags.join(", ")}</p>}
        <blockquote>{candidate.evidence_text}</blockquote>
        <small>{candidate.payload.extracted_by === "rule" ? "Rules-only extraction" : candidate.payload.extracted_by ? "AI-assisted extraction" : "Extraction"} · confidence {Math.round(candidate.confidence * 100)}%</small>
        {proposedIds.has(candidate.id) ? <p role="status">Proposal pending owner review.</p> : <button className="primary" disabled={Boolean(pending)} onClick={() => propose(candidate.id)}>Review as task proposal</button>}
        <button disabled={Boolean(pending)} onClick={() => reject(candidate.id)}>Reject candidate</button>
      </li>)}</ul>
    </section>
    <section className="panel" aria-labelledby="conflict-heading">
      <h2 id="conflict-heading">Open conflicts</h2>
      {!pending && !error && conflicts.length === 0 && <p>No open conflicts.</p>}
      <ul>{conflicts.map(conflict => <li className="inbox-record" key={conflict.id}>
        <h3>{conflict.type.replaceAll("_", " ")}</h3>
        <p>{conflict.description}</p>
        <ul>{conflict.involved_candidates.map(candidate => <li key={candidate.id}>
          <strong>{candidate.payload.title}</strong>
          {candidate.payload.due_at && <p>Proposed date · {candidate.payload.due_at}</p>}
          <p>From {candidate.source_title} · source #{candidate.source_item_id} · {locatorText(candidate.locator)}</p>
          <blockquote>{candidate.evidence_text}</blockquote>
        </li>)}</ul>
        <form onSubmit={event => {
          event.preventDefault();
          const note = String(new FormData(event.currentTarget).get("resolution_note")).trim();
          if (note) resolve(conflict.id, note);
        }}>
          <label className="field">Your decision note<input name="resolution_note" required maxLength={500} /></label>
          <button disabled={Boolean(pending)}>Record my decision</button>
        </form>
      </li>)}</ul>
    </section>
  </main>;
}
