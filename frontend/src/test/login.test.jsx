import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { afterEach, expect, it, vi } from "vitest";
import { AuthProvider } from "../hooks/useAuth";
import Login from "../pages/Login";

afterEach(() => vi.unstubAllGlobals());


function respond(routes) {
  return vi.fn(async (url, opts) => {
    const path = new URL(String(url)).pathname;
    const body = routes[path] ?? {};
    return { ok: true, status: 200, json: async () => (typeof body === "function" ? body(opts) : body) };
  });
}

it("creates an account and signs straight in (open registration)", async () => {
  const fetchMock = respond({
    "/api/health": { registration: true, registration_mode: "open", demo_login: true },
    "/api/auth/register": {
      status: "active", access_token: "new-token", user: { id: 9, name: "Ravi", email: "ravi@example.org", role: "planner" },
    },
  });
  vi.stubGlobal("fetch", fetchMock);
  vi.stubGlobal("matchMedia", () => ({ matches: false }));
  render(
    <MemoryRouter initialEntries={["/register"]}>
      <AuthProvider>
        <Routes>
          <Route path="/register" element={<Login />} />
          <Route path="/" element={<div>Planner home</div>} />
        </Routes>
      </AuthProvider>
    </MemoryRouter>,
  );
  fireEvent.change(screen.getByLabelText("Full name"), { target: { value: "Ravi" } });
  fireEvent.change(screen.getByLabelText("Work email"), { target: { value: "ravi@example.org" } });
  fireEvent.click(screen.getByText("Planner"));
  fireEvent.change(screen.getByLabelText("Password"), { target: { value: "long-password" } });
  fireEvent.change(screen.getByLabelText("Confirm password"), { target: { value: "different-pw" } });
  fireEvent.click(await screen.findByRole("button", { name: "Create account" }));
  expect(await screen.findByText("The two passwords don't match.")).toBeInTheDocument();

  fireEvent.change(screen.getByLabelText("Confirm password"), { target: { value: "long-password" } });
  fireEvent.click(screen.getByRole("button", { name: "Create account" }));
  await waitFor(() => expect(screen.getByText("Planner home")).toBeInTheDocument());
  expect(localStorage.getItem("wastewise.token")).toBe("new-token");
  const call = fetchMock.mock.calls.find(([url]) => String(url).includes("/api/auth/register"));
  expect(JSON.parse(call[1].body)).toMatchObject({ requested_role: "planner", email: "ravi@example.org" });
});

it("offers one-click demo sign-in", async () => {
  const fetchMock = respond({
    "/api/health": { registration: true, registration_mode: "open", demo_login: true },
    "/api/auth/demo": { access_token: "demo-token", user: { id: 3, name: "Dev", email: "d@x", role: "driver", truck_id: 1 } },
  });
  vi.stubGlobal("fetch", fetchMock);
  vi.stubGlobal("matchMedia", () => ({ matches: false }));
  render(
    <MemoryRouter initialEntries={["/login"]}>
      <AuthProvider>
        <Routes>
          <Route path="/login" element={<Login />} />
          <Route path="/driver" element={<div>Driver home</div>} />
        </Routes>
      </AuthProvider>
    </MemoryRouter>,
  );
  fireEvent.click(await screen.findByRole("button", { name: /Driver/ }));
  await waitFor(() => expect(screen.getByText("Driver home")).toBeInTheDocument());
  const call = fetchMock.mock.calls.find(([url]) => String(url).includes("/api/auth/demo"));
  expect(JSON.parse(call[1].body)).toEqual({ role: "driver" });
  expect(localStorage.getItem("wastewise.token")).toBe("demo-token");
});

it("signs in and sends a driver to their route", async () => {
  vi.stubGlobal(
    "fetch",
    vi.fn().mockResolvedValue({
      ok: true,
      status: 200,
      json: async () => ({ access_token: "t", user: { id: 3, name: "Dev", email: "d@x", role: "driver", truck_id: 1 } }),
    }),
  );
  vi.stubGlobal("matchMedia", () => ({ matches: false }));
  render(
    <MemoryRouter initialEntries={["/login"]}>
      <AuthProvider>
        <Routes>
          <Route path="/login" element={<Login />} />
          <Route path="/driver" element={<div>Driver home</div>} />
        </Routes>
      </AuthProvider>
    </MemoryRouter>,
  );
  fireEvent.change(screen.getByLabelText("Email"), { target: { value: "d@x" } });
  fireEvent.change(screen.getByLabelText("Password"), { target: { value: "secret-pw" } });
  fireEvent.click(screen.getByRole("button", { name: "Sign in" }));
  await waitFor(() => expect(screen.getByText("Driver home")).toBeInTheDocument());
  expect(localStorage.getItem("wastewise.token")).toBe("t");
});
