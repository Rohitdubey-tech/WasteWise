import { useMemo, useState } from "react";
import { useSearchParams } from "react-router-dom";
import { AlertOctagon, CalendarDays, CloudSun, Scale, Truck } from "lucide-react";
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

const WEATHER_SOURCE = {
  observed: "recorded weather",
  forecast: "Open-Meteo forecast",
  recent: "last 7 days' average",
};

function WeatherChip({ weather }) {
  return (
    <span className="weather-chip" title={`Weather used: ${WEATHER_SOURCE[weather.source]}`}>
      <CloudSun size={13} aria-hidden />
      {weather.temperature_c}°C · {weather.rainfall_mm} mm rain · {WEATHER_SOURCE[weather.source]}
    </span>
  );
}

function AccuracyPanel({ acc, date }) {
  const o = acc.overflows;
  return (
    <Card title={`How the forecast for ${fmt.date(date)} did`} subtitle="That day has already happened, so each forecast is compared with what the sensors measured.">
      <div className="acc-grid">
        <div className="acc-item">
          <div className="muted tiny">Average error</div>
          <div className="big">{acc.mae_kg.toFixed(1)} kg</div>
          <div className="muted tiny">per bin · {acc.wmape}% of waste</div>
        </div>
        <div className="acc-item">
          <div className="muted tiny">Inside the 80% range</div>
          <div className="big">{acc.within_range_pct}%</div>
          <div className="muted tiny">of {acc.bins_compared} bins</div>
        </div>
        <div className="acc-item">
          <div className="muted tiny">City total</div>
          <div className="big">{fmt.kg(acc.predicted_total_kg)}</div>
          <div className="muted tiny">predicted · actual {fmt.kg(acc.actual_total_kg)}</div>
        </div>
        <div className="acc-item">
          <div className="muted tiny">Overflows caught</div>
          <div className="big">
            {o.caught} / {o.actual}
          </div>
          <div className="muted tiny">{o.missed} missed</div>
        </div>
        <div className="acc-item">
          <div className="muted tiny">False alarms</div>
          <div className="big">{o.false_alarms}</div>
          <div className="muted tiny">of {o.alerted} alerts</div>
        </div>
      </div>
    </Card>
  );
}

function BinForecastPanel({ binId }) {
  const series = useApi(() => api.binForecast(binId, 7), [binId]);
  const [schedule, setSchedule] = useState(true);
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
            {(() => {
              const d = schedule ? s.days_until_full_with_schedule : s.days_until_full;
              return (
                <span className={`pill ${d && d <= 1 ? "pill-critical" : d ? "pill-high" : "pill-normal"}`}>
                  {d ? `Full in ${d} day${d > 1 ? "s" : ""}` : "Not full within 7 days"}
                </span>
              );
            })()}
          </div>
          <h4 className="chart-heading">Daily waste: last 3 weeks and next 7 days</h4>
          <DailyWasteForecast series={s} />
          <div className="badge-row" style={{ justifyContent: "space-between", marginTop: 16 }}>
            <h4 className="chart-heading" style={{ margin: 0 }}>
              Projected fill {schedule ? "with the usual pickups" : "if the bin is not emptied"}
            </h4>
            <label className="toggle-row">
              <input type="checkbox" checked={schedule} onChange={(e) => setSchedule(e.target.checked)} />
              Follow pickup schedule (every {s.collection_interval_days} day{s.collection_interval_days > 1 ? "s" : ""})
            </label>
          </div>
          <FillProjection series={s} schedule={schedule} />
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
            <div className="muted small">Likely range (80%)</div>
            <div className="big">
              {Math.round(result.lower_kg)}–{Math.round(result.upper_kg)} kg
            </div>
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
          <>
          <div className="badge-row">
            <WeatherChip weather={f.weather} />
          </div>
          <div className="stat-grid four">
            <StatCard label="Forecast for" value={fmt.date(f.forecast_date)} icon={CalendarDays} hint={f.model_name.replace(/_/g, " ")} />
            <StatCard label="Predicted city waste" value={fmt.kg(f.total_predicted_kg)} icon={Scale} hint={`Across ${f.forecasts.length} bins`} />
            <StatCard label="Bins to collect" value={f.bins_to_collect} icon={Truck} hint="Today or within 24h" tone="warn" />
            <StatCard label="High overflow risk" value={f.high_risk_bins} icon={AlertOctagon} hint="50%+ chance of overflowing" tone="critical" />
          </div>
          {f.accuracy && <AccuracyPanel acc={f.accuracy} date={f.forecast_date} />}
          </>
        )}
      </Async>

      <div className="grid-1-1 forecast-grid">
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
                      <th style={{ width: 110 }}>Predicted fill</th>
                      <th className="num">Risk</th>
                      {forecast.data?.accuracy && <th className="num">Actual</th>}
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
                          <div className="muted tiny ellipsis" title={r.zone_name}>{r.zone_name}</div>
                        </td>
                        <td className="num">{r.current_fill_pct.toFixed(0)}%</td>
                        <td className="num" title={`80% range ${r.lower_kg.toFixed(0)}–${r.upper_kg.toFixed(0)} kg`}>
                          {r.predicted_waste_kg.toFixed(0)} kg
                          <div className="muted tiny">
                            {r.lower_kg.toFixed(0)}–{r.upper_kg.toFixed(0)}
                          </div>
                        </td>
                        <td>
                          <FillBar value={r.predicted_fill_pct} compact />
                        </td>
                        <td className="num">{Math.round(r.overflow_risk * 100)}%</td>
                        {forecast.data?.accuracy && (
                          <td className="num">
                            {r.actual ? (
                              <>
                                {r.actual.waste_kg.toFixed(0)} kg{" "}
                                <span
                                  className={r.actual.within_range ? "ok-mark" : "miss-mark"}
                                  aria-label={r.actual.within_range ? "inside range" : "outside range"}
                                  title={r.actual.within_range ? "Inside the 80% range" : "Outside the 80% range"}
                                >
                                  {r.actual.within_range ? "✓" : "✗"}
                                </span>
                                {r.actual.overflow && <div className="muted tiny">overflowed</div>}
                              </>
                            ) : (
                              "—"
                            )}
                          </td>
                        )}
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
        <Card title="Bin outlook" subtitle="A separate model for each of the next 7 days, with an 80% range">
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
