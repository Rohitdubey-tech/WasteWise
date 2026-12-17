import { useEffect, useState } from "react";
import { Outlet } from "react-router-dom";
import { History } from "lucide-react";
import Sidebar from "../components/Sidebar";
import Topbar from "../components/Topbar";
import { useAuth } from "../hooks/useAuth";
import { useTheme } from "../hooks/useTheme";
import { useApi } from "../hooks/useApi";
import { api, setAsOf } from "../services/api";

const STORAGE_KEY = "wastewise.asOf";

function longDate(d) {
  return new Date(`${d}T00:00:00`).toLocaleDateString(undefined, { day: "numeric", month: "short", year: "numeric" });
}

function nextDay(d) {
  const t = new Date(`${d}T00:00:00`);
  t.setDate(t.getDate() + 1);
  return t.toLocaleDateString(undefined, { day: "numeric", month: "short" });
}

export default function MainLayout() {
  // null = follow the latest data. Applied to the API client before any page fetches.
  const [asOf, setAsOfState] = useState(() => {
    const saved = sessionStorage.getItem(STORAGE_KEY);
    setAsOf(saved);
    return saved;
  });

  const { user, isStaff } = useAuth();
  const { theme, toggle } = useTheme();
  const none = () => Promise.resolve(null);
  const health = useApi(() => api.health(), []);
  // Drivers can't see analytics or forecasts, so they skip these.
  const kpis = useApi(() => (isStaff ? api.kpis() : none()), [asOf, isStaff]);
  const forecast = useApi(() => (isStaff ? api.forecast() : none()), [asOf, isStaff]);
  const alerts = useApi(() => (isStaff ? api.alerts() : none()), [asOf, isStaff]);
  const users = useApi(() => (user?.role === "admin" ? api.users() : none()), [user?.role]);

  const range = health.data?.data;
  const latest = range?.last_day;
  // A saved day that is no longer in range falls back to the latest data.
  const viewing = asOf && range && asOf >= range.earliest_as_of && asOf <= latest ? asOf : null;

  // Drop a saved day that is outside the data (e.g. after the database was reseeded).
  useEffect(() => {
    if (asOf && range && !viewing) changeDate(null);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [asOf, range, viewing]);

  const changeDate = (day) => {
    const value = !day || day === latest ? null : day;
    setAsOf(value);
    if (value) sessionStorage.setItem(STORAGE_KEY, value);
    else sessionStorage.removeItem(STORAGE_KEY);
    setAsOfState(value);
  };

  const counts = {
    critical: kpis.data?.critical_bins,
    collect: forecast.data?.bins_to_collect,
    pending: users.data?.filter((u) => u.status === "pending").length,
  };

  return (
    <div className="app-shell">
      <Sidebar health={health.data} counts={counts} role={user?.role} theme={theme} onToggleTheme={toggle} />
      <main className="main">
        <Topbar
          date={viewing || latest}
          isLatest={!viewing}
          min={range?.earliest_as_of}
          max={latest}
          onDateChange={changeDate}
          alerts={alerts.data}
        />
        {health.error && (
          <div className="banner error">
            The API is not reachable. Start it with <code>uvicorn main:app --port 8010</code> in the backend folder.
          </div>
        )}
        {health.data && !health.data.model.loaded && (
          <div className="banner warn">
            No trained model yet. Run <code>python -m ml.training.train</code> from the project root, then reload.
          </div>
        )}
        {viewing && (
          <div className="banner history">
            <History size={15} aria-hidden />
            <span>
              Viewing the city as of <b>{longDate(viewing)}</b>. Bin levels, charts and routes use data up to that day,
              and forecasts are for <b>{nextDay(viewing)}</b>.
            </span>
            <button className="btn small" onClick={() => changeDate(null)}>
              Back to latest
            </button>
          </div>
        )}
        {/* Remount pages when the date or theme changes so every view refetches and redraws. */}
        <Outlet key={`${viewing || "latest"}-${theme}`} />
      </main>
    </div>
  );
}
