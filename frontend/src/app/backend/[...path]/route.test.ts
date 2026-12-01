import { afterEach, describe, expect, it, vi } from "vitest";

import { GET, POST } from "./route";

function localRequest(search = "", init: RequestInit = {}) {
  return new Request("http://127.0.0.1:3000/backend/health" + search, {
    headers: { host: "127.0.0.1:3000" },
    ...init,
  });
}

describe("/backend/[...path] proxy route", () => {
  const originalToken = process.env.LIFEOS_LOCAL_API_TOKEN;
  const originalPort = process.env.LIFEOS_BACKEND_PORT;

  afterEach(() => {
    vi.unstubAllGlobals();
    vi.unstubAllEnvs();
    if (originalToken === undefined) {
      delete process.env.LIFEOS_LOCAL_API_TOKEN;
    } else {
      process.env.LIFEOS_LOCAL_API_TOKEN = originalToken;
    }
    if (originalPort === undefined) {
      delete process.env.LIFEOS_BACKEND_PORT;
    } else {
      process.env.LIFEOS_BACKEND_PORT = originalPort;
    }
  });

  it.each([
    [{ host: "other.invalid:3000" }, 400],
    [{ host: "localhost:3001" }, 400],
    [{ host: "localhost:3000", origin: "http://other.invalid" }, 403],
    [{ host: "localhost:3000", origin: "null" }, 403],
    [{ host: "localhost:3000" }, 403],
    [{ host: "localhost:3000", origin: "http://localhost:3000", "sec-fetch-site": "cross-site" }, 403],
  ] as [Record<string, string>, number][])("rejects untrusted writes before forwarding", async (headers, status) => {
    const upstream = vi.fn();
    vi.stubGlobal("fetch", upstream);
    const response = await POST(localRequest("", { method: "POST", headers }), {
      params: Promise.resolve({ path: ["health"] }),
    });
    expect(response.status).toBe(status);
    expect(upstream).not.toHaveBeenCalled();
  });

  it("accepts same-origin writes on the configured frontend port", async () => {
    vi.stubEnv("LIFEOS_FRONTEND_PORT", "3100");
    vi.stubEnv("LIFEOS_LOCAL_API_TOKEN", "test-token");
    const upstream = vi.fn(async () => new Response(null, { status: 204 }));
    vi.stubGlobal("fetch", upstream);
    const response = await POST(localRequest("", {
      method: "POST", headers: { host: "localhost:3100", origin: "http://localhost:3100" },
    }), { params: Promise.resolve({ path: ["health"] }) });
    expect(response.status).toBe(204);
    expect(upstream).toHaveBeenCalledTimes(1);
  });

  it("fails closed with 503 when local API token is missing", async () => {
    delete process.env.LIFEOS_LOCAL_API_TOKEN;

    const response = await GET(localRequest(), {
      params: Promise.resolve({ path: ["health"] }),
    });

    expect(response.status).toBe(503);
  });

  it("fails closed with 503 when backend port is invalid", async () => {
    process.env.LIFEOS_LOCAL_API_TOKEN = "secret-proxy-token";
    process.env.LIFEOS_BACKEND_PORT = "70000";

    const response = await GET(localRequest(), {
      params: Promise.resolve({ path: ["health"] }),
    });

    expect(response.status).toBe(503);
  });

  it("injects X-LifeOS-Token server-side and forwards to 127.0.0.1 without leaking token", async () => {
    const token = "secret-proxy-token-123";
    process.env.LIFEOS_LOCAL_API_TOKEN = token;
    process.env.LIFEOS_BACKEND_PORT = "8123";

    const fetchMock = vi.fn<typeof fetch>(async () => {
      return new Response(JSON.stringify({ status: "ok" }), {
        status: 200,
        headers: { "content-type": "application/json" },
      });
    });
    vi.stubGlobal("fetch", fetchMock);

    const response = await GET(
      localRequest("?check=1"),
      {
        params: Promise.resolve({ path: ["health"] }),
      },
    );

    expect(response.status).toBe(200);
    expect(fetchMock).toHaveBeenCalledTimes(1);

    const [upstreamUrl, init] = fetchMock.mock.calls[0];
    expect(upstreamUrl).toBe("http://127.0.0.1:8123/health?check=1");
    const sentHeaders = new Headers(init?.headers);
    expect(sentHeaders.get("X-LifeOS-Token")).toBe(token);

    expect(response.headers.get("cache-control")).toBe("no-store");
    const bodyText = await response.text();
    expect(bodyText).toBe(JSON.stringify({ status: "ok" }));
    expect(bodyText).not.toContain(token);
    expect(response.headers.get("X-LifeOS-Token")).toBeNull();
  });

  it("returns 502 without leaking token when upstream backend is unreachable", async () => {
    const token = "secret-proxy-token-xyz";
    process.env.LIFEOS_LOCAL_API_TOKEN = token;
    process.env.LIFEOS_BACKEND_PORT = "8000";

    vi.stubGlobal(
      "fetch",
      vi.fn(async () => {
        throw new Error(`connect failed using ${token}`);
      }),
    );

    const response = await GET(localRequest(), {
      params: Promise.resolve({ path: ["health"] }),
    });

    expect(response.status).toBe(502);
    const bodyText = await response.text();
    expect(bodyText).not.toContain(token);
  });
});
