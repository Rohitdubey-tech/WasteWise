import { afterEach, describe, expect, it, vi } from "vitest";
import { api, auth, setAsOf } from "../services/api";

function mockFetch(status = 200, body = {}) {
  const fn = vi.fn().mockResolvedValue({ ok: status < 400, status, statusText: "x", json: async () => body });
  vi.stubGlobal("fetch", fn);
  return fn;
}

afterEach(() => {
  vi.unstubAllGlobals();
  setAsOf(null);
});

describe("api client", () => {
  it("adds the bearer token and as_of to dated requests", async () => {
    const f = mockFetch(200, []);
    auth.set("tok123");
    setAsOf("2026-11-01");
    await api.bins();
    const [url, opts] = f.mock.calls[0];
    expect(String(url)).toContain("/api/bins?as_of=2026-11-01");
    expect(opts.headers.Authorization).toBe("Bearer tok123");
  });

  it("does not send as_of to model or auth endpoints", async () => {
    const f = mockFetch(200, {});
    setAsOf("2026-11-01");
    await api.modelMetrics();
    await api.whatIf({ date: "2026-12-01" });
    expect(String(f.mock.calls[0][0])).not.toContain("as_of");
    expect(String(f.mock.calls[1][0])).not.toContain("as_of");
  });

  it("clears the session on 401 and raises the server message", async () => {
    mockFetch(401, { detail: "Not signed in or session expired." });
    auth.set("old");
    const onLogout = vi.fn();
    window.addEventListener("wastewise:logout", onLogout);
    await expect(api.kpis()).rejects.toThrow("Not signed in");
    expect(auth.token()).toBeNull();
    expect(onLogout).toHaveBeenCalled();
  });
});
