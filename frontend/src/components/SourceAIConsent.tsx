"use client";

import { useState } from "react";
import { sendRequest } from "../lib/api";

type Props = {
  sourceId: number;
  allowExternalAI: boolean;
  onSaved: (allowed: boolean) => void;
};

export async function saveSourceAIConsent(
  sourceId: number,
  allowed: boolean,
  onSaved: (allowed: boolean) => void,
) {
  await sendRequest(`settings/ai/sources/${sourceId}/permission`, "PUT", {
    allow_external_ai: allowed,
  });
  onSaved(allowed);
}

export default function SourceAIConsent({ sourceId, allowExternalAI, onSaved }: Props) {
  const [allowed, setAllowed] = useState(allowExternalAI);
  const [status, setStatus] = useState("");
  const [error, setError] = useState("");
  const [saving, setSaving] = useState(false);

  async function save() {
    setSaving(true);
    setStatus("");
    setError("");
    try {
      await saveSourceAIConsent(sourceId, allowed, onSaved);
      setStatus("Source AI permission saved.");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not save source AI permission.");
    } finally {
      setSaving(false);
    }
  }

  return <section className="panel" aria-labelledby={`source-ai-heading-${sourceId}`}>
    <h2 id={`source-ai-heading-${sourceId}`}>AI permission for this source</h2>
    <p>Rules-only remains the default. Source text may be sent to Gemini only when global external AI mode is enabled.</p>
    <label htmlFor={`source-ai-${sourceId}`}>
      <input
        id={`source-ai-${sourceId}`}
        type="checkbox"
        checked={allowed}
        disabled={saving}
        onChange={event => setAllowed(event.target.checked)}
      />
      {" Allow this source’s text to be sent to Gemini"}
    </label>
    <button type="button" disabled={saving} onClick={() => void save()}>
      {saving ? "Saving permission…" : "Save permission"}
    </button>
    <p role="status">{status || (saving ? "Saving permission…" : "")}</p>
    {error && <p role="alert" className="error">{error}</p>}
  </section>;
}
