import { useEffect, useMemo, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { CartesianGrid, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import BinMap, { StatusLegend } from "../components/BinMap";
import Card from "../components/Card";
import FillBar from "../components/FillBar";
import PageHeader from "../components/PageHeader";
import { Async } from "../components/States";
import StatusBadge from "../components/StatusBadge";
import ChartTooltip from "../charts/ChartTooltip";
import { INK, SERIES, axisProps, fmt } from "../charts/palette";
import { useApi } from "../hooks/useApi";
import { api } from "../services/api";

function BinDetail({ binId }) {
  const detail = useApi(() => api.bin(binId, 45), [binId]);
  return (
    <Async result={detail} height={260}>
      {(b) => (
        <div className="detail">
          <div className="detail-head">
            <div>
              <h3>{b.bin_id}</h3>
              <div className="muted small">
                {b.zone_name} · {fmt.title(b.waste_type)} · {b.capacity_kg} kg capacity
              </div>
            </div>
            <StatusBadge status={b.status} />
          </div>
          <dl className="facts">
            <div>
              <dt>Fill now</dt>
              <dd>{b.fill_level_pct}%</dd>
            </div>
            <div>
              <dt>Avg / day (7d)</dt>
              <dd>{b.avg_daily_kg_7d} kg</dd>
            </div>
            <div>
              <dt>Last emptied</dt>
              <dd>{b.last_collected ? fmt.date(b.last_collected) : "—"}</dd>
            </div>
            <div>
              <dt>Overflows (30d)</dt>
              <dd>{b.overflows_30d}</dd>
            </div>
          </dl>
          <div className="muted small mb">Fill level, last 45 days (drops are collections)</div>
          <ResponsiveContainer width="100%" height={180}>
            <LineChart data={b.history} margin={{ top: 4, right: 8, left: 0, bottom: 0 }}>
              <CartesianGrid stroke={INK.grid} vertical={false} />
              <XAxis dataKey="date" tickFormatter={fmt.date} minTickGap={28} {...axisProps} />
              <YAxis width={44} domain={[0, 100]} unit="%" {...axisProps} axisLine={false} />
              <Tooltip
                content={
                  <ChartTooltip
                    labelFormatter={(l) => fmt.date(l)}
                    valueFormatter={(v) => `${v}%`}
                    extra={(p) => (
                      <div className="chart-tip-foot">
                        {p.waste_kg} kg added{p.collected ? " · emptied" : ""}
                        {p.overflow ? " · overflowed" : ""}
                      </div>
                    )}
                  />
                }
              />
              <Line dataKey="fill_level_pct" name="Fill level" stroke={SERIES[0]} strokeWidth={2} dot={false} />
            </LineChart>
          </ResponsiveContainer>
          <Link to={`/forecasts?bin=${b.bin_id}`} className="btn mt">
            See 7-day forecast
          </Link>
        </div>
      )}
    </Async>
  );
}

export default function Bins() {
  const zones = useApi(() => api.zones(), []);
  const [filters, setFilters] = useState({ zone_id: "", status: "", waste_type: "" });
  const [params] = useSearchParams();
  const [query, setQuery] = useState(params.get("q") || "");
  // Searches from the top bar arrive as ?q=…
  useEffect(() => setQuery(params.get("q") || ""), [params]);
  const [selected, setSelected] = useState(null);
  const bins = useApi(() => api.bins(filters), [filters.zone_id, filters.status, filters.waste_type]);

  const rows = useMemo(() => {
    const q = query.trim().toLowerCase();
    return (bins.data || []).filter((b) => !q || b.bin_id.toLowerCase().includes(q) || b.zone_name.toLowerCase().includes(q));
  }, [bins.data, query]);

  const set = (k) => (e) => setFilters((f) => ({ ...f, [k]: e.target.value }));

  return (
    <div className="page">
      <PageHeader title="Bin monitor" description="Every smart bin's latest sensor reading. Select a bin to see its history." />

      <div className="filters">
        <input className="input" placeholder="Search bin or zone…" value={query} onChange={(e) => setQuery(e.target.value)} />
        <select className="input" value={filters.zone_id} onChange={set("zone_id")}>
          <option value="">All zones</option>
          {(zones.data || []).map((z) => (
            <option key={z.zone_id} value={z.zone_id}>
              {z.name}
            </option>
          ))}
        </select>
        <select className="input" value={filters.status} onChange={set("status")}>
          <option value="">Any status</option>
          <option value="critical">Critical (90%+)</option>
          <option value="high">High (75–90%)</option>
          <option value="moderate">Moderate (50–75%)</option>
          <option value="normal">Normal (under 50%)</option>
        </select>
        <select className="input" value={filters.waste_type} onChange={set("waste_type")}>
          <option value="">All streams</option>
          <option value="general">General</option>
          <option value="recyclable">Recyclable</option>
          <option value="organic">Organic</option>
        </select>
        <span className="muted small">{rows.length} bins</span>
      </div>

      <div className="grid-2">
        <Card title="Map" actions={<StatusLegend />}>
          <Async result={bins} height={380}>
            {() => <BinMap bins={rows} height={380} onSelect={setSelected} selectedId={selected} />}
          </Async>
        </Card>
        <Card title={selected ? "Bin details" : "Bin details"} subtitle={selected ? null : "Click a bin on the map or in the table."}>
          {selected ? <BinDetail binId={selected} /> : <div className="empty">No bin selected</div>}
        </Card>
      </div>

      <Card title="All bins" bodyClass="flush">
        <Async result={bins} height={240}>
          {() => (
            <div className="table-scroll">
              <table className="table">
                <thead>
                  <tr>
                    <th>Bin</th>
                    <th>Zone</th>
                    <th>Stream</th>
                    <th className="num">Capacity</th>
                    <th style={{ width: 200 }}>Fill level</th>
                    <th>Status</th>
                    <th className="num">Avg / day</th>
                    <th>Last emptied</th>
                    <th className="num">Overflows 30d</th>
                  </tr>
                </thead>
                <tbody>
                  {rows.map((b) => (
                    <tr
                      key={b.bin_id}
                      className={`clickable ${selected === b.bin_id ? "selected" : ""}`}
                      onClick={() => setSelected(b.bin_id)}
                    >
                      <td className="strong">{b.bin_id}</td>
                      <td>{b.zone_name}</td>
                      <td>{fmt.title(b.waste_type)}</td>
                      <td className="num">{b.capacity_kg} kg</td>
                      <td>
                        <FillBar value={b.fill_level_pct} />
                      </td>
                      <td>
                        <StatusBadge status={b.status} />
                      </td>
                      <td className="num">{b.avg_daily_kg_7d} kg</td>
                      <td>{b.last_collected ? fmt.date(b.last_collected) : "—"}</td>
                      <td className="num">{b.overflows_30d}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </Async>
      </Card>
    </div>
  );
}
