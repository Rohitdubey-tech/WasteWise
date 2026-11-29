// Thin client for the WasteWise FastAPI backend.
const BASE = import.meta.env.VITE_API_URL || "";

// The day the whole app is viewing (YYYY-MM-DD), or null for the latest data.
// Every data request carries it as ?as_of=…; model info and what-if don't need it.
let asOf = null;
const DATED = /^\/api\/(bins|zones|predictions(?!\/what-if)|routes|analytics)/;

async function request(path, { method = "GET", params, body } = {}) {
  const url = new URL(`${BASE}${path}`, window.location.origin);
  if (asOf && method === "GET" && DATED.test(path)) url.searchParams.set("as_of", asOf);
  Object.entries(params || {}).forEach(([k, v]) => {
    if (v !== undefined && v !== null && v !== "") url.searchParams.set(k, v);
  });
  const res = await fetch(url, {
    method,
    headers: body ? { "Content-Type": "application/json" } : undefined,
    body: body ? JSON.stringify(body) : undefined,
  });
  if (!res.ok) {
    let detail = res.statusText;
    try {
      const data = await res.json();
      detail = typeof data.detail === "string" ? data.detail : JSON.stringify(data.detail);
    } catch {
      /* non-JSON error body */
    }
    throw new Error(`${res.status}: ${detail}`);
  }
  return res.json();
}

export function setAsOf(day) {
  asOf = day || null;
}

export const api = {
  health: () => request("/api/health"),
  zones: () => request("/api/zones"),
  bins: (params) => request("/api/bins", { params }),
  bin: (id, days = 60) => request(`/api/bins/${id}`, { params: { days } }),
  forecast: (params) => request("/api/predictions", { params }),
  binForecast: (id, days = 7) => request(`/api/predictions/${id}`, { params: { days } }),
  whatIf: (body) => request("/api/predictions/what-if", { method: "POST", body }),
  routes: (params) => request("/api/routes/optimize", { params }),
  kpis: () => request("/api/analytics/summary"),
  trends: (days = 90) => request("/api/analytics/trends", { params: { days } }),
  zoneStats: (days = 30) => request("/api/analytics/zones", { params: { days } }),
  weekday: () => request("/api/analytics/weekday"),
  composition: (days = 30) => request("/api/analytics/composition", { params: { days } }),
  monthly: () => request("/api/analytics/monthly"),
  modelMetrics: () => request("/api/model/metrics"),
  evaluation: () => request("/api/model/evaluation"),
};
