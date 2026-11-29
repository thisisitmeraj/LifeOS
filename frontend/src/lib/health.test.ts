import { describe, expect, it } from "vitest";

import { checkBackendHealth } from "./health";

function jsonResponse(body: unknown, ok = true, status = 200): Response {
  return {
    ok,
    status,
    json: async () => body,
  } as Response;
}

describe("checkBackendHealth", () => {
  it("returns true when /backend/health reports ok", async () => {
    const fetchFn = async () => jsonResponse({ status: "ok" });
    await expect(checkBackendHealth(fetchFn)).resolves.toBe(true);
  });

  it("returns false when the server is unreachable", async () => {
    const fetchFn = async () => {
      throw new Error("network");
    };
    await expect(checkBackendHealth(fetchFn)).resolves.toBe(false);
  });
});
