import { renderToStaticMarkup } from "react-dom/server";
import { afterEach, expect, it, vi } from "vitest";
import SourceAIConsent, { saveSourceAIConsent } from "./SourceAIConsent";

afterEach(() => vi.unstubAllGlobals());

it("explains the per-source Gemini consent and rules-only default", () => {
  const html = renderToStaticMarkup(
    <SourceAIConsent sourceId={9} allowExternalAI={false} onSaved={() => {}} />,
  );
  expect(html).toContain("Allow this source’s text to be sent to Gemini");
  expect(html).toContain("only when global external AI mode is enabled");
  expect(html).toContain("Rules-only remains the default");
  expect(html).toContain('type="checkbox"');
});

it("saves consent to the source permission endpoint", async () => {
  const fetch = vi.fn().mockResolvedValue(new Response("{}", { status: 200 }));
  vi.stubGlobal("fetch", fetch);
  const onSaved = vi.fn();

  await saveSourceAIConsent(23, true, onSaved);

  expect(fetch).toHaveBeenCalledWith(
    "/backend/api/v1/settings/ai/sources/23/permission",
    expect.objectContaining({
      method: "PUT",
      body: JSON.stringify({ allow_external_ai: true }),
    }),
  );
  expect(onSaved).toHaveBeenCalledWith(true);
});
