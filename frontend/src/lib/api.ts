export async function sendRequest(path: string, method = "GET", data?: unknown) {
  const init: RequestInit = { method, cache: "no-store" };
  if (data instanceof FormData) {
    init.body = data;
  } else if (data !== undefined) {
    init.headers = { "Content-Type": "application/json" };
    init.body = JSON.stringify(data);
  }
  const response = await fetch(`/backend/api/v1/${path}`, init);
  if (!response.ok) {
    const problem = await response.json().catch(() => null);
    const detail = problem?.error?.message ?? problem?.detail;
    throw new Error(typeof detail === "string" ? detail : `Request failed (HTTP ${response.status}).`);
  }
  return response;
}

export function requestApi<T>(path: string): Promise<T>;
export function requestApi(path: string, method: string, data?: unknown): Promise<unknown>;
export async function requestApi(path: string, method = "GET", data?: unknown): Promise<unknown> {
  const response = await sendRequest(path, method, data);
  if (response.status === 204) {
    if (method === "GET") throw new Error("The local service returned no data.");
    return;
  }
  return response.json();
}
