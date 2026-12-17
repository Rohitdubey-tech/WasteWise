import { NavLink } from "react-router-dom";
import { BarChart3, BrainCircuit, LayoutDashboard, Moon, Route, Trash2, TrendingUp, Truck, Users } from "lucide-react";

const NAV = [
  { to: "/", label: "Dashboard", icon: LayoutDashboard, end: true, roles: ["admin", "planner"] },
  { to: "/bins", label: "Bin Monitor", icon: Trash2, badge: "critical" },
  { to: "/forecasts", label: "Forecasts", icon: TrendingUp, badge: "collect", roles: ["admin", "planner"] },
  { to: "/routes", label: "Route Planner", icon: Route, roles: ["admin", "planner"] },
  { to: "/driver", label: "My route", icon: Truck, roles: ["driver"] },
  { to: "/driver", label: "Crew view", icon: Truck, roles: ["admin", "planner"] },
  { to: "/analytics", label: "Analytics", icon: BarChart3, roles: ["admin", "planner"] },
];
const GENERAL = [
  { to: "/model", label: "Model Insights", icon: BrainCircuit, roles: ["admin", "planner"] },
  { to: "/users", label: "Users", icon: Users, roles: ["admin"], badge: "pending" },
];

function Item({ to, label, icon: Icon, end, count }) {
  return (
    <NavLink to={to} end={end} className={({ isActive }) => `nav-link ${isActive ? "active" : ""}`}>
      <Icon size={16} aria-hidden />
      <span>{label}</span>
      {count > 0 && <span className="nav-badge">{count}</span>}
    </NavLink>
  );
}

export default function Sidebar({ health, counts = {}, role, theme, onToggleTheme }) {
  const model = health?.model;
  const allowed = (n) => !n.roles || n.roles.includes(role);
  const general = GENERAL.filter(allowed);
  return (
    <aside className="sidebar">
      <div className="brand">
        Waste<span>Wise.</span>
      </div>
      <nav>
        {NAV.filter(allowed).map((n) => (
          <Item key={n.label} {...n} count={n.badge ? counts[n.badge] : 0} />
        ))}
        <div className="nav-section">General</div>
        {general.map((n) => (
          <Item key={n.to} {...n} count={n.badge ? counts[n.badge] : 0} />
        ))}
        <button className="switch-row" onClick={onToggleTheme} role="switch" aria-checked={theme === "dark"}>
          <Moon size={16} aria-hidden />
          <span>Dark mode</span>
          <span className={`switch ${theme === "dark" ? "on" : ""}`} aria-hidden />
        </button>
      </nav>
      <div className="sidebar-footer">
        <span className={`dot ${model?.loaded ? "ok" : "off"}`} aria-hidden />
        <div>
          <div className="small">{model?.loaded ? "Model online" : health ? "Model not trained" : "Connecting…"}</div>
          {model?.loaded && <div className="tiny muted cap">{model.name.replace(/_/g, " ")}</div>}
        </div>
      </div>
    </aside>
  );
}
