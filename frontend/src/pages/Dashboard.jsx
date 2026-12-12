import { Link } from "react-router-dom";
import { Sparkles } from "lucide-react";
import BinMap, { StatusLegend } from "../components/BinMap";
import Card from "../components/Card";
import FillBar from "../components/FillBar";
import Gauge from "../components/Gauge";
import StatCard from "../components/StatCard";
import { Async } from "../components/States";
import { ActionBadge } from "../components/StatusBadge";
import CumulativeChart from "../charts/CumulativeChart";
import WasteTrendChart from "../charts/WasteTrendChart";
import WeeklyBars from "../charts/WeeklyBars";
import { BRAND, INK, fmt } from "../charts/palette";
import { useApi } from "../hooks/useApi";
import { api } from "../services/api";

const ShowAll = ({ to }) => (
  <Link to={to} className="show-all">
    Show all
  </Link>
);

// Lower is better for every dashboard KPI (less fill, fewer overflows, less waste).
const lowerIsBetter = (value) => ({ value, good: value <= 0 });

function forecastTip(f) {
  const risky = f.forecasts.filter((b) => b.overflow_risk >= 0.5);
  if (!risky.length) return `No bin is likely to overflow on ${fmt.date(f.forecast_date)}.`;
  const byZone = {};
  risky.forEach((b) => (byZone[b.zone_name] = (byZone[b.zone_name] || 0) + 1));
  const [zone, n] = Object.entries(byZone).sort((a, b) => b[1] - a[1])[0];
  return `${risky.length} bins are likely to overflow on ${fmt.date(f.forecast_date)}. Start with ${zone} (${n} of them).`;
}

export default function Dashboard() {
  const kpis = useApi(() => api.kpis(), []);
  const bins = useApi(() => api.bins(), []);
  const forecast = useApi(() => api.forecast(), []);
  const trend30 = useApi(() => api.trends(30), []);
  const trend90 = useApi(() => api.trends(90), []);

  return (
    <div className="page">
      <Async result={kpis} height={120}>
        {(k) => (
          <div className="stat-grid four">
            <StatCard
              label="Average bin fill"
              value={`${k.avg_fill_pct}%`}
              info="Mean fill level reported by all bin sensors at the last reading"
              delta={lowerIsBetter(k.avg_fill_change_pct)}
            />
            <StatCard
              label="Critical bins"
              value={k.critical_bins}
              info="Bins at 90% or more of capacity right now"
              delta={lowerIsBetter(k.critical_bins_change_pct)}
            />
            <StatCard
              label="Waste this week"
              value={fmt.kg(k.waste_7d_kg)}
              info="Waste generated across the city in the last 7 days"
              delta={lowerIsBetter(k.waste_7d_change_pct)}
            />
            <StatCard
              label="Overflow events"
              value={k.overflows_7d}
              info="Bin-days where waste exceeded capacity, last 7 days"
              delta={lowerIsBetter(k.overflows_7d_change_pct)}
            />
          </div>
        )}
      </Async>

      <div className="dash-row">
        <section className="card card-lift outlook">
          <header className="card-header">
            <h2 className="card-title">Collection outlook</h2>
          </header>
          <div className="card-body">
            <Async result={forecast} height={300}>
              {(f) => (
                <>
                  <Gauge value={f.bins_to_collect} max={f.forecasts.length} display={f.bins_to_collect} label={`of ${f.forecasts.length} bins to collect`} />
                  <div className="legend centered">
                    <span className="legend-item">
                      <span className="swatch round" style={{ background: BRAND }} /> Collect
                    </span>
                    <span className="legend-item">
                      <span className="swatch round" style={{ background: INK.gaugeTrack }} /> Can wait
                    </span>
                  </div>
                  <div className="tip">
                    <div className="tip-title">
                      <Sparkles size={13} aria-hidden /> Forecast tip
                    </div>
                    <p>{forecastTip(f)}</p>
                  </div>
                  <Link to="/forecasts" className="btn block">
                    Show all
                  </Link>
                </>
              )}
            </Async>
          </div>
        </section>

        <Card title="Waste generation" actions={<ShowAll to="/analytics" />}>
          <Async result={trend30} height={260}>
            {(t) => {
              const total = t.reduce((s, d) => s + d.total, 0);
              const recyc = t.reduce((s, d) => s + (d.recyclable || 0), 0);
              const overflows = t.reduce((s, d) => s + d.overflows, 0);
              return (
                <>
                  <div className="legend">
                    <span className="legend-item">
                      <span className="swatch round" style={{ background: BRAND }} />
                      Running total: {fmt.kg(total)} in 30 days
                    </span>
                    <span className="legend-item">{fmt.kg(total / t.length)} per day on average</span>
                  </div>
                  <div className="gen-grid">
                    <div className="big-stats">
                      <div>
                        <div className="big">{kpis.data?.total_bins ?? "—"}</div>
                        <div className="muted tiny">Smart bins</div>
                      </div>
                      <div>
                        <div className="big">{kpis.data ? kpis.data.collections_7d.toLocaleString() : "—"}</div>
                        <div className="muted tiny">Pickups (7d)</div>
                      </div>
                      <div>
                        <div className="big">{((100 * recyc) / total).toFixed(1)}%</div>
                        <div className="muted tiny">Recyclable</div>
                      </div>
                      <div>
                        <div className="big">{overflows}</div>
                        <div className="muted tiny">Overflows (30d)</div>
                      </div>
                    </div>
                    <CumulativeChart data={t} height={210} />
                  </div>
                </>
              );
            }}
          </Async>
        </Card>

        <Card title="Weekly waste" actions={<ShowAll to="/analytics" />}>
          <Async result={trend30} height={260}>
            {(t) => {
              const week = t.slice(-7);
              const prev = t.slice(-14, -7);
              const a = week.reduce((s, d) => s + d.total, 0);
              const b = prev.reduce((s, d) => s + d.total, 0);
              const change = b ? (100 * (a - b)) / b : 0;
              return (
                <div className="weekly">
                  <div className="weekly-stat">
                    <div className="big">
                      {change >= 0 ? "+" : "−"}
                      {Math.abs(change).toFixed(1)}%
                    </div>
                    <div className="muted tiny">vs previous week</div>
                  </div>
                  <WeeklyBars data={week} height={220} />
                </div>
              );
            }}
          </Async>
        </Card>
      </div>

      <div className="dash-row-2">
        <Card title="Collect next" subtitle={
            forecast.data
              ? forecast.data.accuracy
                ? `For ${fmt.date(forecast.data.forecast_date)} · that day's forecasts were off by ${forecast.data.accuracy.mae_kg.toFixed(1)} kg per bin on average`
                : `Highest overflow risk for ${fmt.date(forecast.data.forecast_date)}`
              : null
          } actions={<ShowAll to="/forecasts" />} bodyClass="flush">
          <Async result={forecast} height={320}>
            {(f) => (
              <table className="table">
                <thead>
                  <tr>
                    <th>Bin ID</th>
                    <th>Zone</th>
                    <th>Stream</th>
                    <th style={{ width: 150 }}>Predicted fill</th>
                    <th className="num">Risk</th>
                    <th>Action</th>
                  </tr>
                </thead>
                <tbody>
                  {f.forecasts.slice(0, 7).map((b) => (
                    <tr key={b.bin_id}>
                      <td>
                        <Link to={`/forecasts?bin=${b.bin_id}`} className="link strong">
                          #{b.bin_id}
                        </Link>
                      </td>
                      <td>{b.zone_name}</td>
                      <td>{fmt.title(b.waste_type)}</td>
                      <td>
                        <FillBar value={b.predicted_fill_pct} compact />
                      </td>
                      <td className="num">{Math.round(b.overflow_risk * 100)}%</td>
                      <td>
                        <ActionBadge action={b.action} />
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            )}
          </Async>
        </Card>
        <Card title="Live bin map" actions={<ShowAll to="/bins" />}>
          <StatusLegend />
          <Async result={bins} height={320}>
            {(data) => <BinMap bins={data} height={320} />}
          </Async>
        </Card>
      </div>

      <Card title="Daily waste by stream" subtitle="City total, last 90 days">
        <Async result={trend90} height={260}>
          {(data) => <WasteTrendChart data={data} height={260} />}
        </Async>
      </Card>
    </div>
  );
}
