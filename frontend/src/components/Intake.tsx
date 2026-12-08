"use client";

import Link from "next/link";
import { useEffect, useState, type FormEvent } from "react";
import { requestApi, sendRequest } from "../lib/api";
import { BackendStatusCard } from "./BackendStatusCard";
import SourceAIConsent from "./SourceAIConsent";

type Item = {
  id: number;
  source_id: number;
  allow_external_ai: boolean;
  title: string;
  status: string;
  source_type: string;
  received_at: string;
  document_id: number | null;
};
type Chunk = {
  id: number;
  ordinal: number;
  text: string;
  locator: Record<string, unknown>;
};
type Match = Chunk & { source_item_id: number; title: string };
type DocumentInfo = { summary: string | null; page_count: number | null };
type Selection = { item: Item; document?: DocumentInfo; chunks: Chunk[] };

export function Passage({ chunk }: { chunk: Chunk }) {
  const location = Object.entries(chunk.locator)
    .map(([key, value]) => `${key.replaceAll("_", " ")}: ${typeof value === "object" ? JSON.stringify(value) : value}`)
    .join(" · ");
  return <>
    <small>{location}</small>
    <p className="passage">{chunk.text}</p>
  </>;
}

async function readItem(id: number): Promise<Selection> {
  const item = await requestApi<Item>(`intake/items/${id}`);
  if (item.document_id === null || item.status !== "processed") return { item, chunks: [] };
  const path = `documents/${item.document_id}`;
  const [document, chunks] = await Promise.all([
    requestApi<DocumentInfo>(path), requestApi<Chunk[]>(path + "/chunks"),
  ]);
  return { item, document, chunks: chunks.sort((a, b) => a.ordinal - b.ordinal) };
}

const message = (error: unknown) => error instanceof Error ? error.message : "The local request failed.";
const focusDetails = (node: HTMLElement | null) => { node?.focus(); };
const statusLabel = (status: string) => status === "needs_ocr" ? "Needs OCR" : status.replaceAll("_", " ");

export default function Intake() {
  const [items, setItems] = useState<Item[]>([]);
  const [upload, setUpload] = useState<boolean | null>(null);
  const [selection, setSelection] = useState<Selection | null>(null);
  const [matches, setMatches] = useState<Match[] | null>(null);
  const [pending, setPending] = useState("Loading sources…");
  const [notice, setNotice] = useState("");
  const [error, setError] = useState("");

  useEffect(() => {
    let current = true;
    requestApi<{ file_upload: boolean }>("intake/capabilities")
      .then(data => { if (current) setUpload(data.file_upload === true); })
      .catch(() => { if (current) setUpload(false); });
    requestApi<Item[]>("intake/items")
      .then(rows => { if (current) setItems(rows); })
      .catch(err => { if (current) setError(message(err)); })
      .finally(() => { if (current) setPending(""); });
    return () => { current = false; };
  }, []);

  async function run(label: string, action: () => Promise<void>) {
    if (pending) return;
    setPending(label);
    setError("");
    setNotice("");
    try {
      await action();
    } catch (err) {
      setError(message(err));
    } finally {
      setPending("");
    }
  }

  function open(id: number) {
    void run("Opening source…", async () => {
      setSelection(null);
      setSelection(await readItem(id));
    });
  }

  async function refresh(id?: number) {
    setMatches(null);
    setSelection(null);
    setItems(await requestApi<Item[]>("intake/items"));
    if (id !== undefined) setSelection(await readItem(id));
  }

  function add(event: FormEvent<HTMLFormElement>, file: boolean) {
    event.preventDefault();
    const form = event.currentTarget;
    const data = new FormData(form);
    void run("Importing locally…", async () => {
      const response = file
        ? await sendRequest("intake/files", "POST", data)
        : await sendRequest("intake/text", "POST", { title: data.get("title"), text: data.get("text") });
      const item: Item = await response.json();
      form.reset();
      setNotice(response.status === 201 ? "Source saved." : "Already imported. Showing the existing source.");
      await refresh(item.id);
    });
  }

  function update(id: number, action: "ignore" | "reprocess") {
    void run("Updating source…", async () => {
      await sendRequest(`intake/items/${id}/${action}`, "POST");
      setNotice(action === "ignore" ? "Source excluded from search." : "Reprocessing finished.");
      await refresh(id);
    });
  }

  function search(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const query = String(new FormData(event.currentTarget).get("query")).trim();
    void run("Searching locally…", async () => {
      setMatches(null);
      setSelection(null);
      if (query) setMatches(await requestApi<Match[]>(`search?q=${encodeURIComponent(query)}`));
    });
  }

  return <main className="workspace intake">
    <header className="appbar"><span className="brand">LifeOS</span><BackendStatusCard /></header>
    <nav aria-label="Workspace sections"><Link href="/">Weekly availability</Link><span aria-current="page">Intake</span><Link href="/inbox">Inbox</Link><Link href="/planning">Planning & approvals</Link></nav>
    <div className="section-title"><h1>Intake</h1></div>
    <p role="status">{pending || notice}</p>
    {error && <p role="alert" className="error">{error}</p>}
    <fieldset disabled={Boolean(pending)}>
      <legend className="sr-only">Local intake</legend>
      <div className="intake-grid">
        <section className="panel">
          <h2>Add a source</h2>
          <form method="post" onSubmit={event => add(event, false)}>
            <label className="field">Title<input name="title" required maxLength={200} pattern=".*\S.*" /></label>
            <label className="field">Paste text<textarea name="text" required rows={5} /></label>
            <small>Up to 1 MiB including the title and JSON formatting.</small>
            <button className="primary">Save text</button>
          </form>
          <form method="post" onSubmit={event => add(event, true)}>
            <label className="field">Upload a file<input name="file" type="file" required disabled={!upload} accept=".txt,.md,.docx,.xlsx" /></label>
            <small>{upload === null ? "Checking file upload availability…" : upload
              ? "TXT, Markdown, PDF, DOCX or XLSX up to 8 MiB."
              : "File uploads are unavailable. You can paste text above."}</small>
            <button disabled={!upload}>Import file</button>
          </form>
        </section>
        <section className="panel">
          <h2>Local sources</h2>
          <form role="search" method="post" onSubmit={search}>
            <label className="field">Search document text<input type="search" name="query" maxLength={200} /></label>
            <div className="actions">
              <button className="primary">Search</button>
              <button type="reset" onClick={() => void run("Loading sources…", () => refresh())}>Recent sources</button>
            </div>
          </form>
          {matches === null ? <>
            {!items.length && !pending && !error && <p>No sources yet.</p>}
            {items.length === 200 && <p>Showing the 200 most recent sources.</p>}
            <ul>{items.map(item => <li className="record" key={item.id}>
              <button onClick={() => open(item.id)}>{item.title}</button>
              <span>{statusLabel(item.status)}</span>
            </li>)}</ul>
          </> : <>
            <p>{matches.length ? "Matching passages (up to 30)" : "No matching passages."}</p>
            <ul>{matches.map(match => <li key={match.id}>
              <button onClick={() => open(match.source_item_id)}>{match.title}</button>
              <Passage chunk={match} />
            </li>)}</ul>
          </>}
        </section>
      </div>
      {selection && <section className="panel source-detail" aria-label="Source details" tabIndex={-1} ref={focusDetails}>
        <h2>{selection.item.title}</h2>
        <p>Source #{selection.item.id} · {selection.item.source_type} · {new Date(selection.item.received_at).toLocaleString()}</p>
        <p>Status · {statusLabel(selection.item.status)}</p>
        {selection.item.status === "needs_ocr" && <p>This document needs optical character recognition before its text can be searched.</p>}
        {selection.item.status === "failed" && <p>Extraction failed. Check the original file or try reprocessing.</p>}
        {selection.item.status === "ignored" && <p>Reprocess this source to include it in search again.</p>}
        <div className="actions">
          <button onClick={() => update(selection.item.id, "reprocess")}>Reprocess</button>
          {selection.item.status !== "ignored" && <button onClick={() => update(selection.item.id, "ignore")}>Ignore in search</button>}
        </div>
        {selection.document?.page_count != null && <p>Pages · {selection.document.page_count}</p>}
        {selection.document?.summary && <p>{selection.document.summary}</p>}
        <ol>{selection.chunks.map(chunk => <li key={chunk.id}><Passage chunk={chunk} /></li>)}</ol>
        <SourceAIConsent
          key={selection.item.source_id}
          sourceId={selection.item.source_id}
          allowExternalAI={selection.item.allow_external_ai}
          onSaved={allow_external_ai => setSelection(current => current && ({
            ...current,
            item: { ...current.item, allow_external_ai },
          }))}
        />
      </section>}
    </fieldset>
  </main>;
}
