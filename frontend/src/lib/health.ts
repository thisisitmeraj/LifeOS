export async function checkBackendHealth(
  fetchFn: typeof fetch = fetch,
): Promise<boolean> {
  try {
    const response = await fetchFn("/backend/health", { cache: "no-store" });
    if (!response.ok) {
      return false;
    }
    const data: unknown = await response.json();
    return (
      typeof data === "object" &&
      data !== null &&
      "status" in data &&
      (data as { status: unknown }).status === "ok"
    );
  } catch {
    return false;
  }
}
