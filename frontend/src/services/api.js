// Client for the WasteWise FastAPI backend.
const BASE = import.meta.env.VITE_API_URL || "";
const TOKEN_KEY = "wastewise.token";

// The day the whole app is viewing (YYYY-MM-DD), or null for the latest data.
// Every data request carries it as ?as_of=…; model info, auth and what-if don't need it.
let asOf = null;
const DATED = /^\/api\/(bins|zones|predictions(?!\/what-if)|routes|analytics|alerts)/;

export function setAsOf(day) {
  asOf = day || null;
}

export const auth = {
  token: () => localStorage.getItem(TOKEN_KEY),
  set: (t) => (t ? localStorage.setItem(TOKEN_KEY, t) : localStorage.removeItem(TOKEN_KEY)),
};

export class ApiError extends Error {
  constructor(status, message) {
    super(message);
    this.status = status;
  }
}

export async function request(path, { method = "GET", params, body } = {}) {
  const url = new URL(`${BASE}${path}`, window.location.origin);
  if (asOf && DATED.test(path) && (method === "GET" || path.startsWith("/api/alerts"))) url.searchParams.set("as_of", asOf);
  Object.entries(params || {}).forEach(([k, v]) => {
    if (v !== undefined && v !== null && v !== "") url.searchParams.set(k, v);
  });
  const headers = {};
  if (body) headers["Content-Type"] = "application/json";
  const token = auth.token();
  if (token) headers.Authorization = `Bearer ${token}`;
  const res = await fetch(url, { method, headers, body: body ? JSON.stringify(body) : undefined });
  if (res.status === 401 && !path.startsWith("/api/auth/")) {
    auth.set(null);
    window.dispatchEvent(new Event("wastewise:logout"));
  }
  if (!res.ok) {
    let detail = res.statusText;
    try {
      const data = await res.json();
      detail = typeof data.detail === "string" ? data.detail : JSON.stringify(data.detail);
    } catch {
      /* non-JSON error body */
    }
    throw new ApiError(res.status, detail);
  }
  return res.status === 204 ? null : res.json();
}

export const api = {
  // auth & users
  login: (email, password) => request("/api/auth/login", { method: "POST", body: { email, password } }),
  me: () => request("/api/auth/me"),
  register: (body) => request("/api/auth/register", { method: "POST", body }),
  demoLogin: (role) => request("/api/auth/demo", { method: "POST", body: { role } }),
  approveUser: (id, body) => request(`/api/users/${id}/approve`, { method: "POST", body }),
  users: () => request("/api/users"),
  createUser: (body) => request("/api/users", { method: "POST", body }),
  removeUser: (id) => request(`/api/users/${id}`, { method: "DELETE" }),
  // city data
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
  // crews
  collections: (date) => request("/api/collections", { params: { date } }),
  collect: (body) => request("/api/collections", { method: "POST", body }),
  undoCollect: (id) => request(`/api/collections/${id}`, { method: "DELETE" }),
  // alerts & model ops
  alerts: () => request("/api/alerts"),
  sendAlerts: () => request("/api/alerts/send", { method: "POST" }),
  modelMetrics: () => request("/api/model/metrics"),
  evaluation: () => request("/api/model/evaluation"),
  drift: () => request("/api/model/drift"),
  retrain: (source = "db") => request("/api/model/retrain", { method: "POST", body: { source } }),
  retrainStatus: () => request("/api/model/retrain/status"),
};
