import { useEffect, useRef, useState } from "react";
import { Link, useLocation, useNavigate } from "react-router-dom";
import { Bell, CalendarDays, ChevronLeft, ChevronRight, Download, LogOut, Plus, Search, Send, X } from "lucide-react";
import { useAuth } from "../hooks/useAuth";
import { api } from "../services/api";

const TITLES = {
  "/driver": "Collection route",
  "/users": "Users",
  "/": "Overview",
  "/bins": "Bin Monitor",
  "/forecasts": "Forecasts",
  "/routes": "Route Planner",
  "/analytics": "Analytics",
  "/model": "Model Insights",
};

async function exportBinsCsv() {
  const bins = await api.bins();
  const cols = ["bin_id", "zone_name", "zone_type", "waste_type", "capacity_kg", "fill_level_pct", "status", "avg_daily_kg_7d", "last_collected", "overflows_30d"];
  const esc = (v) => (v === null || v === undefined ? "" : /[",\n]/.test(String(v)) ? `"${String(v).replace(/"/g, '""')}"` : v);
  const csv = [cols.join(","), ...bins.map((b) => cols.map((c) => esc(b[c])).join(","))].join("\n");
  const url = URL.createObjectURL(new Blob([csv], { type: "text/csv" }));
  const a = Object.assign(document.createElement("a"), { href: url, download: "wastewise-bins.csv" });
  a.click();
  URL.revokeObjectURL(url);
}

function shift(day, n) {
  const t = new Date(`${day}T00:00:00`);
  t.setDate(t.getDate() + n);
  return [t.getFullYear(), String(t.getMonth() + 1).padStart(2, "0"), String(t.getDate()).padStart(2, "0")].join("-");
}

/** Date chip: click to pick a day, arrows to step one day, × to return to the latest data. */
function DatePicker({ date, isLatest, min, max, onChange }) {
  const input = useRef(null);
  if (!date) return null;
  const open = () => {
    const el = input.current;
    if (!el) return;
    if (typeof el.showPicker === "function") el.showPicker();
    else el.focus();
  };
  const label = new Date(`${date}T00:00:00`).toLocaleDateString(undefined, { day: "numeric", month: "short", year: "numeric" });
  return (
    <div className={`datepick ${isLatest ? "" : "past"}`}>
      <button className="datepick-step" onClick={() => onChange(shift(date, -1))} disabled={!!min && date <= min} aria-label="Previous day">
        <ChevronLeft size={14} />
      </button>
      <button className="datepick-main" onClick={open} title="Choose the day to view">
        <CalendarDays size={14} aria-hidden />
        {label}
        {isLatest && <span className="datepick-tag">Latest</span>}
      </button>
      <input
        ref={input}
        type="date"
        className="datepick-input"
        value={date}
        min={min}
        max={max}
        onChange={(e) => e.target.value && onChange(e.target.value)}
        tabIndex={-1}
        aria-hidden
      />
      {isLatest ? (
        <button className="datepick-step" onClick={() => onChange(shift(date, 1))} disabled aria-label="Next day">
          <ChevronRight size={14} />
        </button>
      ) : (
        <>
          <button className="datepick-step" onClick={() => onChange(shift(date, 1))} disabled={!!max && date >= max} aria-label="Next day">
            <ChevronRight size={14} />
          </button>
          <button className="datepick-step" onClick={() => onChange(null)} aria-label="Back to latest data" title="Back to latest data">
            <X size={14} />
          </button>
        </>
      )}
    </div>
  );
}

function useOutside(ref, onClose) {
  useEffect(() => {
    const onDown = (e) => ref.current && !ref.current.contains(e.target) && onClose();
    const onKey = (e) => e.key === "Escape" && onClose();
    document.addEventListener("mousedown", onDown);
    document.addEventListener("keydown", onKey);
    return () => {
      document.removeEventListener("mousedown", onDown);
      document.removeEventListener("keydown", onKey);
    };
  }, [ref, onClose]);
}

function AlertsBell({ alerts, isAdmin }) {
  const [open, setOpen] = useState(false);
  const [sending, setSending] = useState(null);
  const ref = useRef(null);
  useOutside(ref, () => setOpen(false));
  const list = alerts?.alerts || [];
  const urgent = list.filter((a) => a.severity !== "info").length;
  const canSend = alerts && Object.values(alerts.channels).some(Boolean);

  const send = async () => {
    setSending("Sending…");
    try {
      const r = await api.sendAlerts();
      setSending(`Sent ${r.alerts} alerts via ${Object.keys(r.sent).join(" and ")}.`);
    } catch (e) {
      setSending(e.message);
    }
  };

  return (
    <div className="popover-wrap" ref={ref}>
      <button className="icon-btn" onClick={() => setOpen((o) => !o)} aria-label={`${urgent} alerts`} aria-expanded={open}>
        <Bell size={16} aria-hidden />
        {urgent > 0 && <span className="count">{urgent > 99 ? "99+" : urgent}</span>}
      </button>
      {open && (
        <div className="popover" role="dialog" aria-label="Alerts">
          <div className="popover-head">
            <div>
              <div className="strong">Alerts</div>
              <div className="muted tiny">{alerts ? `For ${alerts.forecast_date}` : "Loading…"}</div>
            </div>
            {isAdmin && (
              <button
                className="btn small"
                onClick={send}
                disabled={!canSend}
                title={canSend ? "Send these alerts as one digest" : "Set SMTP_* or ALERT_WEBHOOK_URL on the server to enable"}
              >
                <Send size={13} aria-hidden /> Send digest
              </button>
            )}
          </div>
          {sending && <div className="popover-item muted">{sending}</div>}
          {isAdmin && !canSend && (
            <div className="popover-item muted">
              Email/webhook delivery is off. Configure it on the server to send digests.
            </div>
          )}
          {list.length === 0 && <div className="popover-item muted">No alerts. All clear.</div>}
          {list.map((a) => (
            <div className="popover-item" key={a.id}>
              <span className={`sev ${a.severity}`} aria-hidden />
              <div>
                <div className="strong">
                  {a.bin_id ? (
                    <Link className="link" to={`/forecasts?bin=${a.bin_id}`} onClick={() => setOpen(false)}>
                      {a.title}
                    </Link>
                  ) : (
                    a.title
                  )}
                </div>
                <div className="muted">{a.detail}</div>
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}

function UserMenu({ user, onLogout }) {
  const [open, setOpen] = useState(false);
  const ref = useRef(null);
  useOutside(ref, () => setOpen(false));
  const initials = user.name
    .split(" ")
    .map((w) => w[0])
    .slice(0, 2)
    .join("")
    .toUpperCase();
  return (
    <div className="popover-wrap" ref={ref}>
      <button className="user-chip" onClick={() => setOpen((o) => !o)} aria-expanded={open} aria-label="Account menu">
        <span className="avatar">{initials}</span>
      </button>
      {open && (
        <div className="popover user-menu">
          <div style={{ padding: "8px 10px 10px" }}>
            <div className="strong">{user.name}</div>
            <div className="muted tiny">{user.email}</div>
            <div className="role-tag" style={{ marginTop: 4 }}>
              {user.role}
              {user.truck_id ? ` · Truck ${user.truck_id}` : ""}
            </div>
          </div>
          <button className="menu-item" onClick={onLogout}>
            <LogOut size={15} aria-hidden /> Sign out
          </button>
        </div>
      )}
    </div>
  );
}

export default function Topbar({ date, isLatest, min, max, onDateChange, alerts }) {
  const { pathname } = useLocation();
  const navigate = useNavigate();
  const { user, logout, isStaff } = useAuth();
  const [q, setQ] = useState("");
  const [exporting, setExporting] = useState(false);
  const input = useRef(null);

  useEffect(() => {
    const onKey = (e) => {
      if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === "k") {
        e.preventDefault();
        input.current?.focus();
      }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, []);

  const submit = (e) => {
    e.preventDefault();
    navigate(`/bins${q.trim() ? `?q=${encodeURIComponent(q.trim())}` : ""}`);
  };

  const onExport = async () => {
    setExporting(true);
    try {
      await exportBinsCsv();
    } finally {
      setExporting(false);
    }
  };

  return (
    <header className="topbar">
      <h1 className="topbar-title">{TITLES[pathname] || "WasteWise"}</h1>
      <div className="topbar-actions">
        <form className="search" onSubmit={submit} role="search">
          <Search size={15} aria-hidden />
          <input ref={input} value={q} onChange={(e) => setQ(e.target.value)} placeholder="Search bins or zones" aria-label="Search bins or zones" />
          <kbd>⌘K</kbd>
        </form>
        <DatePicker date={date} isLatest={isLatest} min={min} max={max} onChange={onDateChange} />
        {isStaff && (
          <>
            <button className="chip button" onClick={onExport} disabled={exporting}>
              <Download size={14} aria-hidden />
              <span className="label-text">{exporting ? "Exporting…" : "Export"}</span>
            </button>
            <AlertsBell alerts={alerts} isAdmin={user?.role === "admin"} />
            <span className="divider" aria-hidden />
            <button className="btn" onClick={() => navigate("/routes")} aria-label="Plan routes">
              <Plus size={15} aria-hidden />
              <span className="label-text">Plan routes</span>
            </button>
          </>
        )}
        {user && <UserMenu user={user} onLogout={logout} />}
      </div>
    </header>
  );
}
