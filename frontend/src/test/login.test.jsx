import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { afterEach, expect, it, vi } from "vitest";
import { AuthProvider } from "../hooks/useAuth";
import Login from "../pages/Login";

afterEach(() => vi.unstubAllGlobals());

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
