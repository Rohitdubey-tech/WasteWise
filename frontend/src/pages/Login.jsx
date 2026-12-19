import { useEffect, useState } from "react";
import { Link, Navigate, useLocation, useNavigate } from "react-router-dom";
import { BellRing, BrainCircuit, CheckCircle2, Route, TrendingUp, Truck } from "lucide-react";
import CityIllustration from "../components/CityIllustration";
import { homeFor, useAuth } from "../hooks/useAuth";
import { useTheme } from "../hooks/useTheme";
import { api } from "../services/api";

const POINTS = [
  { icon: TrendingUp, title: "Forecast every bin", text: "Fill levels predicted up to 7 days ahead, with a likely range." },
  { icon: BellRing, title: "Catch overflows early", text: "See which bins will spill over tomorrow, before residents do." },
  { icon: Route, title: "Drive only where needed", text: "Routes skip half-empty bins, cutting distance, fuel and CO₂." },
];

function SignInForm() {
  const { login } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState(null);
  const [busy, setBusy] = useState(false);

  const submit = async (e) => {
    e.preventDefault();
    setBusy(true);
    setError(null);
    try {
      const u = await login(email, password);
      const from = location.state?.from;
      navigate(from && !["/login", "/register"].includes(from) ? from : homeFor(u), { replace: true });
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  };

  return (
    <form className="auth-form" onSubmit={submit}>
      <label>
        Email
        <input className="input" type="email" autoComplete="username" value={email} onChange={(e) => setEmail(e.target.value)} required />
      </label>
      <label>
        Password
        <input className="input" type="password" autoComplete="current-password" value={password} onChange={(e) => setPassword(e.target.value)} required />
      </label>
      {error && <div className="banner error">{error}</div>}
      <button className="btn" disabled={busy}>
        {busy ? "Signing in…" : "Sign in"}
      </button>
    </form>
  );
}

function RegisterForm({ mode }) {
  const { adopt } = useAuth();
  const navigate = useNavigate();
  const [form, setForm] = useState({ name: "", email: "", password: "", confirm: "", requested_role: "driver" });
  const [error, setError] = useState(null);
  const [busy, setBusy] = useState(false);
  const [done, setDone] = useState(false);
  const set = (k) => (e) => setForm((f) => ({ ...f, [k]: e.target.value }));

  const submit = async (e) => {
    e.preventDefault();
    setError(null);
    if (form.password !== form.confirm) {
      setError("The two passwords don't match.");
      return;
    }
    setBusy(true);
    try {
      const { confirm: _confirm, ...body } = form;
      const res = await api.register(body);
      if (res.access_token) {
        navigate(homeFor(adopt(res)), { replace: true });
        return;
      }
      setDone(true);
    } catch (err) {
      setError(err.status === 422 ? "Check the email address, and use a password of at least 8 characters." : err.message);
      setBusy(false);
      return;
    } finally {
      setBusy(false);
    }
  };

  if (done) {
    return (
      <div className="auth-done">
        <CheckCircle2 size={28} aria-hidden />
        <h2>Request sent</h2>
        <p className="muted">
          An administrator will review your request and choose your access. Once it's approved, sign in with the email and
          password you just entered.
        </p>
        <Link to="/login" className="btn">
          Back to sign in
        </Link>
      </div>
    );
  }

  return (
    <form className="auth-form" onSubmit={submit}>
      <label>
        Full name
        <input className="input" autoComplete="name" value={form.name} onChange={set("name")} required maxLength={80} />
      </label>
      <label>
        Work email
        <input className="input" type="email" autoComplete="email" value={form.email} onChange={set("email")} required />
      </label>
      <fieldset className="role-pick">
        <legend>I need access as</legend>
        {[
          { v: "driver", t: "Collection crew", d: "Your truck's stops and pickups" },
          { v: "planner", t: "Planner", d: "Forecasts, routes and analytics" },
        ].map((r) => (
          <label key={r.v} className={`role-option ${form.requested_role === r.v ? "on" : ""}`}>
            <input type="radio" name="role" value={r.v} checked={form.requested_role === r.v} onChange={set("requested_role")} />
            <span className="strong">{r.t}</span>
            <span className="muted tiny">{r.d}</span>
          </label>
        ))}
      </fieldset>
      <div className="two-col">
        <label>
          Password
          <input className="input" type="password" autoComplete="new-password" minLength={8} value={form.password} onChange={set("password")} required />
        </label>
        <label>
          Confirm password
          <input className="input" type="password" autoComplete="new-password" minLength={8} value={form.confirm} onChange={set("confirm")} required />
        </label>
      </div>
      {error && <div className="banner error">{error}</div>}
      <button className="btn" disabled={busy}>
        {busy ? "Creating account…" : mode === "approval" ? "Request access" : "Create account"}
      </button>
      {mode === "approval" && (
        <p className="muted tiny" style={{ margin: 0 }}>
          New accounts are checked by an administrator before they can sign in.
        </p>
      )}
    </form>
  );
}

const DEMO = [
  { role: "admin", label: "Admin", icon: BrainCircuit, text: "Everything, incl. users and retraining" },
  { role: "planner", label: "Planner", icon: Route, text: "Dashboards, forecasts, routes" },
  { role: "driver", label: "Driver", icon: Truck, text: "Truck 1's stops and pickups" },
];

function DemoLogin() {
  const { adopt } = useAuth();
  const navigate = useNavigate();
  const [busy, setBusy] = useState(null);
  const [error, setError] = useState(null);
  const go = async (role) => {
    setBusy(role);
    setError(null);
    try {
      navigate(homeFor(adopt(await api.demoLogin(role))), { replace: true });
    } catch (err) {
      setError(err.message);
      setBusy(null);
    }
  };
  return (
    <div className="demo-login">
      <div className="demo-divider">
        <span>or try the demo</span>
      </div>
      <div className="demo-buttons">
        {DEMO.map(({ role, label, icon: Icon, text }) => (
          <button key={role} type="button" className="demo-btn" onClick={() => go(role)} disabled={busy !== null} title={text}>
            <Icon size={16} aria-hidden />
            <span className="strong">{busy === role ? "Opening…" : label}</span>
            <span className="muted tiny">{text}</span>
          </button>
        ))}
      </div>
      {error && <div className="banner error">{error}</div>}
    </div>
  );
}

export default function Login() {
  useTheme();
  const { user } = useAuth();
  const { pathname } = useLocation();
  const mode = pathname === "/register" ? "register" : "signin";
  const [health, setHealth] = useState(null);

  useEffect(() => {
    api.health().then(setHealth).catch(() => {});
  }, []);

  if (user) return <Navigate to={homeFor(user)} replace />;
  const canRegister = health?.registration !== false;
  const regMode = health?.registration_mode || "open";

  return (
    <div className="auth-page">
      <section className="auth-hero">
        <div className="brand" style={{ padding: 0 }}>
          Waste<span>Wise.</span>
        </div>
        <div className="auth-hero-copy">
          <h1>Cleaner streets, fewer wasted trips.</h1>
          <p>
            WasteWise reads the city's smart-bin sensors, forecasts how full each bin will be, and sends collection crews
            only where they're needed.
          </p>
        </div>
        <CityIllustration />
        <ul className="auth-points">
          {POINTS.map(({ icon: Icon, title, text }) => (
            <li key={title}>
              <span className="auth-point-icon">
                <Icon size={16} aria-hidden />
              </span>
              <div>
                <div className="strong">{title}</div>
                <div className="muted small">{text}</div>
              </div>
            </li>
          ))}
        </ul>
        {health?.data && (
          <div className="auth-live">
            <span className={`dot ${health.model?.loaded ? "ok" : ""}`} aria-hidden />
            Sensor data up to{" "}
            {new Date(`${health.data.last_day}T00:00:00`).toLocaleDateString(undefined, { day: "numeric", month: "short", year: "numeric" })}
            {health.model?.loaded && " · forecasting model online"}
          </div>
        )}
      </section>

      <section className="auth-panel">
        <div className="auth-card">
          <div className="brand auth-card-brand" style={{ padding: 0 }}>
            Waste<span>Wise.</span>
          </div>
          <div>
            <h2 className="auth-title">
              {mode === "register" ? (regMode === "approval" ? "Request an account" : "Create your account") : "Welcome back"}
            </h2>
            <p className="muted small" style={{ margin: "4px 0 0" }}>
              {mode === "register"
                ? "For city operations staff and collection crews."
                : "Sign in to see today's bins, forecasts and routes."}
            </p>
          </div>
          {canRegister && (
            <div className="segmented auth-tabs" role="tablist">
              <Link role="tab" aria-selected={mode === "signin"} className={mode === "signin" ? "active" : ""} to="/login">
                Sign in
              </Link>
              <Link role="tab" aria-selected={mode === "register"} className={mode === "register" ? "active" : ""} to="/register">
                Register
              </Link>
            </div>
          )}
          {mode === "register" && canRegister ? <RegisterForm mode={regMode} /> : <SignInForm />}
          {mode !== "register" && health?.demo_login && <DemoLogin />}
        </div>
      </section>
    </div>
  );
}
