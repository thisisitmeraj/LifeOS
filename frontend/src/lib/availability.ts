export type Profile = {
  name: string;
  timezone: string;
  locale: string;
  max_daily_study_hours: number | null;
  buffer_minutes: number | null;
};

export type Area = {
  id: number;
  deleted_at: string | null;
  name: string;
  type: "academic" | "professional" | "personal";
  color: string;
  active: boolean;
};

export type Rule = {
  id: number;
  deleted_at: string | null;
  weekday: number;
  start_time: string;
  end_time: string;
  kind: "available" | "busy_fixed";
  area_id: number | null;
  valid_from: string | null;
  valid_to: string | null;
};

export type Exception = {
  id: number;
  deleted_at: string | null;
  start_date: string;
  end_date: string;
  kind: "unavailable" | "extra_available";
  reason: string | null;
};

export type SlotPreview = {
  date: string;
  slots: { start_time: string; end_time: string }[];
};

export const weekdays = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"];

export function requestApi<T>(path: string): Promise<T>;
export function requestApi(path: string, method: string, data?: unknown): Promise<unknown>;
export async function requestApi(path: string, method = "GET", data?: unknown): Promise<unknown> {
  const response = await fetch(`/backend/api/v1/${path}`, {
    method, cache: "no-store",
    ...(data === undefined ? {} : {
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(data),
    }),
  });
  if (!response.ok) {
    const problem = await response.json().catch(() => null);
    const detail = problem?.error?.message ?? problem?.detail;
    throw new Error(typeof detail === "string" ? detail : `Request failed (HTTP ${response.status}).`);
  }
  if (response.status === 204) {
    if (method === "GET") throw new Error("The local service returned no data.");
    return;
  }
  return response.json();
}

export function loadWorkspace() {
  return Promise.all([
    requestApi<Profile | null>("profile"), requestApi<Area[]>("areas?include_deleted=true"),
    requestApi<Rule[]>("availability/rules?include_deleted=true"), requestApi<Exception[]>("availability/exceptions?include_deleted=true"),
  ]).then(([profile, areas, rules, exceptions]) => ({ profile, areas, rules, exceptions }));
}

export type Workspace = Awaited<ReturnType<typeof loadWorkspace>>;
export type Section = "profile" | "areas" | "rules" | "exceptions";
export const routes = { profile: "profile", areas: "areas", rules: "availability/rules", exceptions: "availability/exceptions" };

export function formPayload(section: Section, data: FormData) {
  const value = (name: string) => String(data.get(name) ?? "").trim();
  const number = (name: string) => value(name) === "" ? null : Number(value(name));
  switch (section) {
    case "profile": return {
      name: value("name"), timezone: value("timezone"), locale: value("locale"),
      max_daily_study_hours: number("max_daily_study_hours"), buffer_minutes: number("buffer_minutes"),
    };
    case "areas": return { name: value("name"), type: value("type"), color: value("color"), active: data.has("active") };
    case "rules": return {
      weekday: number("weekday"), start_time: value("start_time"), end_time: value("end_time"),
      kind: value("kind"), area_id: number("area_id"),
      valid_from: value("valid_from") || null, valid_to: value("valid_to") || null,
    };
    case "exceptions": return { start_date: value("start_date"), end_date: value("end_date"), kind: value("kind"), reason: value("reason") };
  }
}
