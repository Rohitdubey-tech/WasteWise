import { useMemo, useState } from "react";
import { useSearchParams } from "react-router-dom";
import { AlertOctagon, CalendarDays, Scale, Truck } from "lucide-react";
import Card from "../components/Card";
import FillBar from "../components/FillBar";
import PageHeader from "../components/PageHeader";
import StatCard from "../components/StatCard";
import { Async } from "../components/States";
import { ActionBadge } from "../components/StatusBadge";
import { DailyWasteForecast, FillProjection } from "../charts/BinForecastChart";
import { fmt } from "../charts/palette";
import { useApi } from "../hooks/useApi";
import { api } from "../services/api";

const ACTIONS = ["Collect today", "Collect within 24h", "Monitor", "No action"];

function BinForecastPanel({ binId }) {
  const series = useApi(() => api.binForecast(binId, 7), [binId]);
  return (
    <Async result={series} height={460}>
      {(s) => (
        <div>
          <div className="detail-head">
            <div>
              <h3>{s.bin_id}</h3>
              <div className="muted small">
                Now {s.current_fill_pct}% full · {s.capacity_kg} kg capacity
              </div>
            </div>
            <span className={`pill ${s.days_until_full && s.days_until_full <= 1 ? "pill-critical" : "pill-normal"}`}>
              {s.days_until_full ? `Full in ${s.days_until_full} day${s.days_until_full > 1 ? "s" : ""}` : "Not full within 7 days"}
            </span>
          </div>
          <h4 className="chart-heading">Daily waste: last 3 weeks and next 7 days</h4>
          <DailyWasteForecast series={s} />
          <h4 className="chart-heading">Projected fill if the bin is not emptied</h4>
          <FillProjection series={s} />
        </div>
      )}
    </Async>
  );
}

function WhatIf() {
  const [form, setForm] = useState({
    zone_type: "market",
    waste_type: "organic",
    capacity_kg: 150,
    date: new Date(Date.now() + 864e5).toISOString().slice(0, 10),
    temperature_c: 29,
    rainfall_mm: 0,
    is_holiday: false,
    local_event: false,
    yesterday_kg: 70,
    recent_avg_kg: 65,
  });
  const [result, setResult] = useState(null);
  const [error, setError] = useState(null);
  const [busy, setBusy] = useState(false);
  const set = (k, num) => (e) => {
    const v = e.target.type === "checkbox" ? e.target.checked : num ? Number(e.target.value) : e.target.value;
    setForm((f) => ({ ...f, [k]: v }));
  };

  const submit = async (e) => {
    e.preventDefault();
    setBusy(true);
    setError(null);
    try {
      setResult(await api.whatIf(form));
    } catch (err) {
      setError(err);
    } finally {
      setBusy(false);
    }
  };

  return (
    <form className="whatif" onSubmit={submit}>
      <div className="form-grid">
        <label>
          Zone type
          <select className="input" value={form.zone_type} onChange={set("zone_type")}>
            {["commercial", "market", "residential", "institutional", "industrial", "mixed"].map((z) => (
              <option key={z} value={z}>
                {fmt.title(z)}
              </option>
            ))}
          </select>
        </label>
        <label>
          Waste stream
          <select className="input" value={form.waste_type} onChange={set("waste_type")}>
            {["general", "recyclable", "organic"].map((z) => (
              <option key={z} value={z}>
                {fmt.title(z)}
              </option>
            ))}
          </select>
        </label>
        <label>
          Bin capacity (kg)
          <select className="input" value={form.capacity_kg} onChange={set("capacity_kg", true)}>
            {[60, 150, 250].map((c) => (
              <option key={c} value={c}>
                {c}
              </option>
            ))}
          </select>
        </label>
        <label>
          Date
          <input className="input" type="date" value={form.date} onChange={set("date")} />
        </label>
        <label>
          Temperature (°C)
          <input className="input" type="number" step="0.5" value={form.temperature_c} onChange={set("temperature_c", true)} />
        </label>
        <label>
          Rainfall (mm)
          <input className="input" type="number" min="0" value={form.rainfall_mm} onChange={set("rainfall_mm", true)} />
        </label>
        <label>
          Yesterday (kg)
          <input className="input" type="number" min="0" value={form.yesterday_kg} onChange={set("yesterday_kg", true)} />
        </label>
        <label>
          Recent daily avg (kg)
          <input className="input" type="number" min="0" value={form.recent_avg_kg} onChange={set("recent_avg_kg", true)} />
        </label>
      </div>
      <div className="form-row">
        <label className="check">
          <input type="checkbox" checked={form.is_holiday} onChange={set("is_holiday")} /> Public holiday
        </label>
        <label className="check">
          <input type="checkbox" checked={form.local_event} onChange={set("local_event")} /> Local event nearby
        </label>
        <button className="btn" disabled={busy}>
          {busy ? "Predicting…" : "Predict"}
        </button>
      </div>
      {error && <div className="banner error">{error.message}</div>}
      {result && (
        <div className="whatif-result">
          <div>
            <div className="muted small">Predicted waste</div>
            <div className="big">{result.predicted_waste_kg} kg</div>
          </div>
          <div>
            <div className="muted small">Share of capacity</div>
            <div className="big">{result.predicted_fill_pct_of_capacity}%</div>
          </div>
          <div className="muted small">
            Scored by the {result.model_name.replace(/_/g, " ")} model. Missing history features are filled from your
            averages.
          </div>
        </div>
      )}
    </form>
  );
}

export default function Forecasts() {
  const [params, setParams] = useSearchParams();
  const selected = params.get("bin");
  const [action, setAction] = useState("");
  const forecast = useApi(() => api.forecast(), []);

  const rows = useMemo(
    () => (forecast.data?.forecasts || []).filter((r) => !action || r.action === action),
    [forecast.data, action],
  );
  const select = (id) => setParams(id ? { bin: id } : {});
  const current = selected || forecast.data?.forecasts[0]?.bin_id;

  return (
    <div className="page">
      <PageHeader
        title="Forecasts"
        description="Next-day waste and fill level for every bin, from the gradient-boosting model, with overflow risk and a suggested action."
      />

      <Async result={forecast} height={110}>
        {(f) => (
          <div className="stat-grid four">
            <StatCard label="Forecast for" value={fmt.date(f.forecast_date)} icon={CalendarDays} hint={f.model_name.replace(/_/g, " ")} />
            <StatCard label="Predicted city waste" value={fmt.kg(f.total_predicted_kg)} icon={Scale} hint={`Across ${f.forecasts.length} bins`} />
            <StatCard label="Bins to collect" value={f.bins_to_collect} icon={Truck} hint="Today or within 24h" tone="warn" />
            <StatCard label="High overflow risk" value={f.high_risk_bins} icon={AlertOctagon} hint="50%+ chance of overflowing" tone="critical" />
          </div>
        )}
      </Async>

      <div className="grid-1-1">
        <Card
          title="Bin forecasts"
          subtitle="Sorted by overflow risk"
          bodyClass="flush"
          actions={
            <select className="input small" value={action} onChange={(e) => setAction(e.target.value)}>
              <option value="">All actions</option>
              {ACTIONS.map((a) => (
                <option key={a}>{a}</option>
              ))}
            </select>
          }
        >
          <Async result={forecast} height={460}>
            {() => (
              <div className="table-scroll tall">
                <table className="table">
                  <thead>
                    <tr>
                      <th>Bin</th>
                      <th className="num">Now</th>
                      <th className="num">Adds</th>
                      <th style={{ width: 150 }}>Predicted fill</th>
                      <th className="num">Risk</th>
                      <th>Action</th>
                    </tr>
                  </thead>
                  <tbody>
                    {rows.map((r) => (
                      <tr
                        key={r.bin_id}
                        className={`clickable ${current === r.bin_id ? "selected" : ""}`}
                        onClick={() => select(r.bin_id)}
                      >
                        <td>
                          <div className="strong">{r.bin_id}</div>
                          <div className="muted tiny">{r.zone_name}</div>
                        </td>
                        <td className="num">{r.current_fill_pct.toFixed(0)}%</td>
                        <td className="num">{r.predicted_waste_kg.toFixed(0)} kg</td>
                        <td>
                          <FillBar value={r.predicted_fill_pct} compact />
                        </td>
                        <td className="num">{Math.round(r.overflow_risk * 100)}%</td>
                        <td>
                          <ActionBadge action={r.action} />
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </Async>
        </Card>
        <Card title="Bin outlook" subtitle="Recursive 7-day forecast, assuming no collection">
          {current ? <BinForecastPanel binId={current} /> : <div className="empty">Select a bin</div>}
        </Card>
      </div>

      <Card
        title="What-if simulator"
        subtitle="Ask the model how much waste a bin would get under different conditions"
      >
        <WhatIf />
      </Card>
    </div>
  );
}
