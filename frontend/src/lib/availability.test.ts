import { afterEach, describe, expect, it, vi } from "vitest";
import { formPayload, loadWorkspace, requestApi } from "./availability";

function form(fields: Record<string, string>) {
  const data = new FormData();
  Object.entries(fields).forEach(([field, value]) => data.set(field, value));
  return data;
}

afterEach(() => vi.unstubAllGlobals());

describe("availability forms", () => {
  it("preserves unknown preferences and distinguishes zero buffer from blank", () => {
    const values = { name: "  Student ", timezone: "Asia/Kolkata", locale: "en-IN" };
    expect(formPayload("profile", form(values))).toEqual({
      ...values, name: "Student", max_daily_study_hours: null, buffer_minutes: null,
    });
    expect(formPayload("profile", form({ ...values, buffer_minutes: "0", max_daily_study_hours: "2.5" })))
      .toMatchObject({ buffer_minutes: 0, max_daily_study_hours: 2.5 });
  });
  it("preserves Monday, midnight end, area id and optional validity bounds", () => {
    const values = { weekday: "0", start_time: "23:45", end_time: "24:00", kind: "available", area_id: "7" };
    expect(formPayload("rules", form(values))).toEqual({
      ...values, weekday: 0, area_id: 7, valid_from: null, valid_to: null,
    });
    expect(formPayload("rules", form({ ...values, area_id: "" }))).toMatchObject({ area_id: null });
  });
  it("preserves inactive areas and includes the last exception date", () => {
    const values = { name: "Studio", type: "personal", color: "#008866" };
    expect(formPayload("areas", form(values))).toEqual({ ...values, active: false });
    expect(formPayload("areas", form({ ...values, active: "on" }))).toEqual({ ...values, active: true });
    const dates = { start_date: "2026-06-01", end_date: "2026-06-03", kind: "unavailable", reason: "" };
    expect(formPayload("exceptions", form(dates))).toEqual(dates);
  });
});

describe("workspace API", () => {
  it("loads archived records so removal can be undone after a reload", async () => {
    const fetchMock = vi.fn(async (url: string) => Response.json(url.endsWith("/profile") ? null : []));
    vi.stubGlobal("fetch", fetchMock);
    expect(await loadWorkspace()).toEqual({ profile: null, areas: [], rules: [], exceptions: [] });
    expect(fetchMock.mock.calls.map(([path]) => path)).toEqual([
      "/backend/api/v1/profile", "/backend/api/v1/areas?include_deleted=true",
      "/backend/api/v1/availability/rules?include_deleted=true", "/backend/api/v1/availability/exceptions?include_deleted=true",
    ]);
  });
  it("sends JSON and parses an empty soft-delete response", async () => {
    const fetchMock = vi.fn(async () => new Response(null, { status: 204 }));
    vi.stubGlobal("fetch", fetchMock);
    await requestApi("profile", "PUT", { name: "Student" });
    expect(fetchMock).toHaveBeenCalledWith("/backend/api/v1/profile", {
      method: "PUT", cache: "no-store", headers: { "Content-Type": "application/json" }, body: '{"name":"Student"}',
    });
    await expect(requestApi("areas/7", "DELETE")).resolves.toBeUndefined();
    await expect(requestApi("profile")).rejects.toThrow("returned no data");
  });
  it("surfaces actionable service errors", async () => {
    vi.stubGlobal("fetch", async () => Response.json({ error: { message: "Overlapping exception." } }, { status: 409 }));
    await expect(requestApi("availability/exceptions", "POST", {})).rejects.toThrow("Overlapping exception.");
  });
});
