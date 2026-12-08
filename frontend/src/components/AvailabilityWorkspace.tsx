"use client";

import { useEffect, useState, type FormEvent, type ReactNode } from "react";
import { BackendStatusCard } from "./BackendStatusCard";
import Link from "next/link";
import {
  type Area, type Exception, type Profile, type Rule, type Section, type SlotPreview, type Workspace,
  formPayload, loadWorkspace, requestApi, routes, weekdays,
} from "../lib/availability";

const titles = { rules: "Weekly availability", exceptions: "Exceptions", areas: "Areas", profile: "Profile" };
const singular = { rules: "window", exceptions: "exception", areas: "area", profile: "profile" };
type Collection = Exclude<Section, "profile">;
type Editor = { section: Section; id?: number };
const formatTime = (time: string) => time.slice(0, 5);
const problemText = (error: unknown) => error instanceof Error ? error.message : "The local service could not complete the request.";

function Field({ label, children }: { label: string; children: ReactNode }) {
  return <label className="field"><span>{label}</span>{children}</label>;
}

function ProfileFields({ profile }: { profile: Profile | null }) {
  return <>
    <Field label="Name"><input name="name" required maxLength={100} defaultValue={profile?.name} autoComplete="name" /></Field>
    <Field label="Time zone"><input name="timezone" required defaultValue={profile?.timezone ?? Intl.DateTimeFormat().resolvedOptions().timeZone} placeholder="Asia/Kolkata" /></Field>
    <Field label="Locale"><input name="locale" required maxLength={35} defaultValue={profile?.locale ?? navigator.language} placeholder="en-IN" /></Field>
    <Field label="Maximum daily study hours (optional)"><input name="max_daily_study_hours" type="number" min="0.01" max="24" step="any" defaultValue={profile?.max_daily_study_hours ?? ""} /></Field>
    <Field label="Buffer minutes (optional)"><input name="buffer_minutes" type="number" min="0" max="1440" defaultValue={profile?.buffer_minutes ?? ""} /></Field>
  </>;
}

function AreaFields({ area }: { area?: Area }) {
  return <>
    <Field label="Name"><input name="name" required maxLength={100} defaultValue={area?.name} /></Field>
    <Field label="Type"><select name="type" defaultValue={area?.type ?? "academic"}>
      <option value="academic">Academic</option><option value="professional">Professional</option><option value="personal">Personal</option>
    </select></Field>
    <Field label="Color"><input name="color" type="color" defaultValue={area?.color ?? "#26765d"} /></Field>
    <label className="check"><input type="checkbox" name="active" defaultChecked={area?.active ?? true} /> Active area</label>
  </>;
}

function RuleFields({ rule, areas }: { rule?: Rule; areas: Area[] }) {
  return <>
    <Field label="Weekday"><select name="weekday" defaultValue={rule?.weekday ?? 0}>{weekdays.map((day, i) => <option value={i} key={day}>{day}</option>)}</select></Field>
    <Field label="Availability"><select name="kind" defaultValue={rule?.kind ?? "available"}><option value="available">Available</option><option value="busy_fixed">Fixed commitment</option></select></Field>
    <Field label="Start time"><input type="time" name="start_time" required defaultValue={rule && formatTime(rule.start_time)} /></Field>
    <Field label="End time (00:01–24:00)"><input name="end_time" required placeholder="17:30" pattern="([01][0-9]|2[0-3]):[0-5][0-9]|24:00" defaultValue={rule && formatTime(rule.end_time)} /></Field>
    <Field label="Area (optional)"><select name="area_id" defaultValue={rule?.area_id ?? ""}><option value="">Any area</option>{areas.filter(a => (!a.deleted_at && a.active) || a.id === rule?.area_id).map(a => <option key={a.id} value={a.id}>{a.name}</option>)}</select></Field>
    <Field label="Valid from (optional)"><input name="valid_from" type="date" defaultValue={rule?.valid_from ?? ""} /></Field>
    <Field label="Valid through (optional)"><input name="valid_to" type="date" defaultValue={rule?.valid_to ?? ""} /></Field>
  </>;
}

function ExceptionFields({ item }: { item?: Exception }) {
  return <>
    <Field label="First date"><input name="start_date" type="date" required defaultValue={item?.start_date} /></Field>
    <Field label="Last date (inclusive)"><input name="end_date" type="date" required defaultValue={item?.end_date} /></Field>
    <Field label="Availability"><select name="kind" defaultValue={item?.kind ?? "unavailable"}><option value="unavailable">Unavailable</option><option value="extra_available">Extra availability</option></select></Field>
    <Field label="Reason (optional)"><input name="reason" maxLength={500} defaultValue={item?.reason ?? ""} /></Field>
  </>;
}

function DayPreview({ revision, timezone }: { revision: number; timezone?: string }) {
  const [date, setDate] = useState("");
  const [result, setResult] = useState<SlotPreview | null>(null);
  const [error, setError] = useState("");
  useEffect(() => {
    if (!date) return;
    let current = true;
    requestApi<SlotPreview>(`availability/free-slots?date=${encodeURIComponent(date)}`)
      .then(data => { if (current) { setResult(data); setError(""); } })
      .catch(err => { if (current) { setResult(null); setError(problemText(err)); } });
    return () => { current = false; };
  }, [date, revision]);
  return <aside className="preview panel"><h2>Free time on a date</h2>
    <p>Weekly windows with exceptions applied{timezone ? ` in ${timezone}` : ""}.</p>
    <Field label="Preview date"><input type="date" value={date} onChange={e => { setDate(e.target.value); setError(""); setResult(null); }} /></Field>
    <div aria-live="polite">{error ? <p role="alert">{error}</p> : result ? result.slots.length ?
      <ul>{result.slots.map(slot => <li key={slot.start_time}>{formatTime(slot.start_time)}–{formatTime(slot.end_time)}</li>)}</ul> : <p>No free windows.</p> : date ? <p>Checking free time…</p> : null}</div>
  </aside>;
}

export function AvailabilityWorkspace() {
  const [section, setSection] = useState<Section>("rules");
  const [workspace, setWorkspace] = useState<Workspace | null>(null);
  const [revision, setRevision] = useState(0);
  const [editor, setEditor] = useState<Editor | null>(null);
  const [pending, setPending] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [retry, setRetry] = useState(0);
  useEffect(() => {
    let current = true;
    loadWorkspace().then(data => { if (current) setWorkspace(data); })
      .catch(err => { if (current) setError(problemText(err)); });
    return () => { current = false; };
  }, [retry]);

  async function change(path: string, method: string, message: string, body?: unknown) {
    setPending(true); setError(""); setNotice("");
    try {
      await requestApi(path, method, body);
      setEditor(null); setNotice(message);
      // A successful write must never be resubmitted just because the refresh failed.
      try {
        setWorkspace(await loadWorkspace());
        setRevision(r => r + 1);
      } catch (err) { setWorkspace(null); setError(problemText(err)); }
    } catch (err) { setError(problemText(err)); }
    finally { setPending(false); }
  }

  function save(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!editor || pending) return;
    const path = routes[section] + (editor.id === undefined ? "" : `/${editor.id}`);
    const method = section === "profile" || editor.id !== undefined ? "PUT" : "POST";
    void change(path, method, "Changes saved.", formPayload(section, new FormData(event.currentTarget)));
  }
  function open(id?: number) {
    setError(""); setNotice(""); setEditor({ section, id });
  }

  function row(group: Collection, item: Area | Rule | Exception, title: string, detail: string) {
    return <li className="record" key={item.id}><div><strong>{title}</strong><p>{detail}</p></div>
      <div className="actions">{item.deleted_at ?
        <button type="button" onClick={() => void change(`${routes[group]}/${item.id}/restore`, "POST", "Item restored.")}>Restore</button>
        : <><button type="button" onClick={() => open(item.id)}>Edit</button>
          <button type="button" onClick={() => void change(`${routes[group]}/${item.id}`, "DELETE", "Item removed. You can restore it below.")}>Remove</button></>}</div></li>;
  }

  function records(data: Workspace, removed: boolean) {
    switch (section) {
      case "rules": return data.rules.filter(r => Boolean(r.deleted_at) === removed)
        .sort((a, b) => a.weekday - b.weekday || a.start_time.localeCompare(b.start_time) || a.id - b.id)
        .map(r => row(section, r, `${weekdays[r.weekday]} · ${formatTime(r.start_time)}–${formatTime(r.end_time)}`,
          [r.kind === "available" ? "Available" : "Fixed commitment", data.areas.find(a => a.id === r.area_id)?.name,
            r.valid_from && `From ${r.valid_from}`, r.valid_to && `Through ${r.valid_to}`].filter(Boolean).join(" · ")));
      case "areas": return data.areas.filter(a => Boolean(a.deleted_at) === removed).map(a =>
        row(section, a, a.name, `${a.type} · ${a.active ? "Active" : "Inactive"} · ${a.color}`));
      case "exceptions": return data.exceptions.filter(e => Boolean(e.deleted_at) === removed)
        .sort((a, b) => a.start_date.localeCompare(b.start_date) || a.id - b.id)
        .map(e => row(section, e, e.start_date === e.end_date ? e.start_date : `${e.start_date} – ${e.end_date}`,
          [e.kind === "unavailable" ? "Unavailable" : "Extra availability", e.reason].filter(Boolean).join(" · ")));
      default: return [];
    }
  }
  const visible = workspace ? records(workspace, false) : [];
  const removed = workspace ? records(workspace, true) : [];
  const profile = workspace?.profile;
  return <main className="workspace">
    <header className="appbar"><span className="brand">LifeOS</span><BackendStatusCard /></header>
    <nav aria-label="Workspace sections">{(Object.keys(titles) as Section[]).map(key =>
      <button key={key} type="button" disabled={pending} aria-current={key === section ? "page" : undefined} onClick={() => {
        setSection(key); setEditor(null); setNotice(""); if (workspace) setError("");
      }}>{titles[key]}</button>)}<Link href="/intake">Intake</Link><Link href="/inbox">Inbox</Link><Link href="/planning">Planning & approvals</Link></nav>
    <div className="section-title"><h1>{titles[section]}</h1>
      {workspace && !editor && <button className="primary" type="button" onClick={() => open()} disabled={pending}>
        {section === "profile" ? (profile ? "Edit profile" : "Set up profile") : `Add ${singular[section]}`}
      </button>}</div>
    {notice && <p role="status" className="notice">{notice}</p>}
    {error && <div role="alert" className="error">{error}{!workspace && <button onClick={() => { setError(""); setRetry(r => r + 1); }}>Retry</button>}</div>}
    {!workspace && !error && <p role="status">Loading workspace…</p>}
    {workspace && <div className="columns"><section className="panel">
      {editor ? <form onSubmit={save}><fieldset disabled={pending}>
        <legend>{editor.id !== undefined || section === "profile" ? "Edit" : "Add"} {singular[section]}</legend>
        <div className="form-fields">
          {section === "profile" && <ProfileFields profile={workspace.profile} />}
          {section === "areas" && <AreaFields area={workspace.areas.find(a => a.id === editor.id)} />}
          {section === "rules" && <RuleFields rule={workspace.rules.find(r => r.id === editor.id)} areas={workspace.areas} />}
          {section === "exceptions" && <ExceptionFields item={workspace.exceptions.find(e => e.id === editor.id)} />}
        </div>
        <div className="actions form-actions"><button type="submit" className="primary">{pending ? "Saving…" : "Save"}</button>
          <button type="button" onClick={() => { setEditor(null); setError(""); }}>Cancel</button></div>
      </fieldset></form> : section === "profile" ? profile ? <dl>
        <dt>Name</dt><dd>{profile.name}</dd><dt>Time zone</dt><dd>{profile.timezone}</dd><dt>Locale</dt><dd>{profile.locale}</dd>
        <dt>Maximum daily study hours</dt><dd>{profile.max_daily_study_hours ?? "Unspecified"}</dd>
        <dt>Buffer minutes</dt><dd>{profile.buffer_minutes ?? "Unspecified"}</dd>
      </dl> : <p>Add your name, time zone, locale, and planning preferences.</p> :
      <fieldset disabled={pending}><legend className="sr-only">{titles[section]}</legend>
        {visible.length ? <ul>{visible}</ul> : <p>{section === "rules" ? "Add a weekly window for available time or a fixed commitment." :
          section === "areas" ? "Add an area for a course, work, or personal activity." : "Add an exception for dates when your usual availability changes."}</p>}
        {removed.length > 0 && <details><summary>Removed items ({removed.length})</summary><ul>{removed}</ul></details>}
      </fieldset>}
    </section>{(section === "rules" || section === "exceptions") && <DayPreview revision={revision} timezone={profile?.timezone} />}</div>}
  </main>;
}
