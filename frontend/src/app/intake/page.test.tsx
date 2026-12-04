import { renderToStaticMarkup } from "react-dom/server";
import { afterEach, expect, it, vi } from "vitest";
import Intake, { Passage } from "../../components/Intake";
import { sendRequest } from "../../lib/api";

afterEach(() => vi.unstubAllGlobals());

it("offers local paste, upload, search and a way back to the workspace", () => {
  const html = renderToStaticMarkup(<Intake />);
  for (const value of ['name="title"', 'name="text"', 'name="file"', 'type="search"', 'href="/"']) {
    expect(html).toContain(value);
  }
  expect(html).toContain("Checking file upload availability");
  expect(html).toMatch(/<input(?=[^>]*type="file")(?=[^>]*disabled)/);
});

it("shows source locations and renders imported text as plain text", () => {
  const html = renderToStaticMarkup(<Passage chunk={{
    id: 1, ordinal: 0, text: "<script>example</script>", locator: { line_start: 3, line_end: 4 },
  }} />);
  expect(html).toContain("line start: 3");
  expect(html).toContain("line end: 4");
  expect(html).toContain("&lt;script&gt;example&lt;/script&gt;");
});

it("keeps multipart data intact and exposes duplicate versus created status", async () => {
  const form = new FormData();
  form.set("file", new Blob(["Sample"]), "sample.txt");
  const fetcher = vi.fn(async () => Response.json({ id: 1 }, { status: 200 }));
  vi.stubGlobal("fetch", fetcher);
  const response = await sendRequest("intake/files", "POST", form);
  expect(response.status).toBe(200);
  expect(fetcher).toHaveBeenCalledWith("/backend/api/v1/intake/files", {
    method: "POST", cache: "no-store", body: form,
  });
});
