import { NavLink } from "react-router-dom";
import { BarChart3, BrainCircuit, LayoutDashboard, Route, Trash2, TrendingUp } from "lucide-react";

const MAIN = [
  { to: "/", label: "Dashboard", icon: LayoutDashboard, end: true },
  { to: "/bins", label: "Bin Monitor", icon: Trash2, badge: "critical" },
  { to: "/forecasts", label: "Forecasts", icon: TrendingUp, badge: "collect" },
  { to: "/routes", label: "Route Planner", icon: Route },
  { to: "/analytics", label: "Analytics", icon: BarChart3 },
];
const GENERAL = [{ to: "/model", label: "Model Insights", icon: BrainCircuit }];

function Item({ to, label, icon: Icon, end, count }) {
  return (
    <NavLink to={to} end={end} className={({ isActive }) => `nav-link ${isActive ? "active" : ""}`}>
      <Icon size={16} aria-hidden />
      <span>{label}</span>
      {count > 0 && <span className="nav-badge">{count}</span>}
    </NavLink>
  );
}

export default function Sidebar({ health, counts = {} }) {
  const model = health?.model;
  return (
    <aside className="sidebar">
      <div className="brand">
        Waste<span>Wise.</span>
      </div>
      <nav>
        {MAIN.map((n) => (
          <Item key={n.to} {...n} count={n.badge ? counts[n.badge] : 0} />
        ))}
        <div className="nav-section">General</div>
        {GENERAL.map((n) => (
          <Item key={n.to} {...n} />
        ))}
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
