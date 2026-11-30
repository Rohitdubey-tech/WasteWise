import { useEffect, useRef, useState } from "react";
import { useLocation, useNavigate } from "react-router-dom";
import { CalendarDays, ChevronLeft, ChevronRight, Download, LayoutGrid, Plus, Search, X } from "lucide-react";
import { api } from "../services/api";

const TITLES = {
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

export default function Topbar({ date, isLatest, min, max, onDateChange }) {
  const { pathname } = useLocation();
  const navigate = useNavigate();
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
        <button className="chip button" onClick={onExport} disabled={exporting}>
          <Download size={14} aria-hidden />
          {exporting ? "Exporting…" : "Export"}
        </button>
        <span className="divider" aria-hidden />
        <button className="btn" onClick={() => navigate("/routes")}>
          <Plus size={15} aria-hidden />
          Plan routes
        </button>
        <span className="avatar" aria-hidden>
          <LayoutGrid size={16} />
        </span>
      </div>
    </header>
  );
}
