import { useState } from "react";
import { Navigate, useLocation, useNavigate } from "react-router-dom";
import { homeFor, useAuth } from "../hooks/useAuth";
import { useTheme } from "../hooks/useTheme";

// Demo accounts exist only in local development (backend/app/database/seed_users.py).
const DEMO = [
  { email: "admin@wastewise.local", role: "Admin: everything, users, retraining" },
  { email: "planner@wastewise.local", role: "Planner: dashboards, forecasts, routes" },
  { email: "driver1@wastewise.local", role: "Driver: Truck 1 route and pickups" },
];

export default function Login() {
  useTheme();
  const { user, login } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState(null);
  const [busy, setBusy] = useState(false);

  if (user) return <Navigate to={homeFor(user)} replace />;

  const submit = async (e) => {
    e.preventDefault();
    setBusy(true);
    setError(null);
    try {
      const u = await login(email, password);
      const from = location.state?.from;
      navigate(from && from !== "/login" ? from : homeFor(u), { replace: true });
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="login-page">
      <form className="login-card" onSubmit={submit}>
        <div className="brand" style={{ padding: 0 }}>
          Waste<span>Wise.</span>
        </div>
        <div>
          <h1>Sign in</h1>
          <p className="muted small" style={{ margin: "4px 0 0" }}>
            Smart-city waste forecasting and collection.
          </p>
        </div>
        <label>
          Email
          <input className="input" type="email" autoComplete="username" value={email} onChange={(e) => setEmail(e.target.value)} required />
        </label>
        <label>
          Password
          <input
            className="input"
            type="password"
            autoComplete="current-password"
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            required
          />
        </label>
        {error && <div className="banner error" style={{ margin: 0 }}>{error}</div>}
        <button className="btn" disabled={busy}>
          {busy ? "Signing in…" : "Sign in"}
        </button>
        <div className="demo-accounts">
          <div className="strong" style={{ marginBottom: 4 }}>
            Local demo accounts
          </div>
          {DEMO.map((d) => (
            <div key={d.email}>
              <button type="button" onClick={() => setEmail(d.email)}>
                {d.email}
              </button>{" "}
              <span>{d.role}</span>
            </div>
          ))}
          <div style={{ marginTop: 6 }}>
            Passwords are in <code>backend/app/database/seed_users.py</code>.
          </div>
        </div>
      </form>
    </div>
  );
}
