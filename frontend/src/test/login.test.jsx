import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { afterEach, expect, it, vi } from "vitest";
import { AuthProvider } from "../hooks/useAuth";
import Login from "../pages/Login";

afterEach(() => vi.unstubAllGlobals());

function renderAt(path) {
  return render(
    <MemoryRouter initialEntries={[path]}>
      <AuthProvider>
        <Routes>
          <Route path="/login" element={<Login />} />
          <Route path="/register" element={<Login />} />
          <Route path="/driver" element={<div>Driver home</div>} />
        </Routes>
      </AuthProvider>
    </MemoryRouter>,
  );
}

it("registers a request for approval and checks the passwords match", async () => {
  const fetchMock = vi.fn().mockResolvedValue({ ok: true, status: 201, json: async () => ({ status: "pending" }) });
  vi.stubGlobal("fetch", fetchMock);
  vi.stubGlobal("matchMedia", () => ({ matches: false }));
  renderAt("/register");
  fireEvent.change(screen.getByLabelText("Full name"), { target: { value: "Ravi" } });
  fireEvent.change(screen.getByLabelText("Work email"), { target: { value: "ravi@example.org" } });
  fireEvent.click(screen.getByText("Planner"));
  fireEvent.change(screen.getByLabelText("Password"), { target: { value: "long-password" } });
  fireEvent.change(screen.getByLabelText("Confirm password"), { target: { value: "different-pw" } });
  fireEvent.click(screen.getByRole("button", { name: "Request access" }));
  expect(await screen.findByText("The two passwords don't match.")).toBeInTheDocument();

  fireEvent.change(screen.getByLabelText("Confirm password"), { target: { value: "long-password" } });
  fireEvent.click(screen.getByRole("button", { name: "Request access" }));
  expect(await screen.findByText("Request sent")).toBeInTheDocument();
  const call = fetchMock.mock.calls.find(([url]) => String(url).includes("/api/auth/register"));
  expect(JSON.parse(call[1].body)).toEqual({
    name: "Ravi", email: "ravi@example.org", password: "long-password", requested_role: "planner",
  });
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
