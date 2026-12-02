import { useState } from "react";
import Card from "../components/Card";
import PageHeader from "../components/PageHeader";
import { Async } from "../components/States";
import CompositionBar from "../charts/CompositionBar";
import MonthlyChart from "../charts/MonthlyChart";
import WasteTrendChart from "../charts/WasteTrendChart";
import WeekdayChart from "../charts/WeekdayChart";
import { fmt } from "../charts/palette";
import { useApi } from "../hooks/useApi";
import { api } from "../services/api";

const RANGES = [
  { days: 30, label: "30 days" },
  { days: 90, label: "90 days" },
  { days: 180, label: "6 months" },
  { days: 365, label: "12 months" },
];

export default function Analytics() {
  const [days, setDays] = useState(90);
  const trend = useApi(() => api.trends(days), [days]);
  const zones = useApi(() => api.zoneStats(Math.min(days, 365)), [days]);
  const comp = useApi(() => api.composition(days), [days]);
  const weekday = useApi(() => api.weekday(), []);
  const monthly = useApi(() => api.monthly(), []);

  return (
    <div className="page">
      <PageHeader title="Analytics" description="How much waste the city produces, where, and when.">
        <div className="segmented" role="group" aria-label="Time range">
          {RANGES.map((r) => (
            <button key={r.days} className={days === r.days ? "active" : ""} onClick={() => setDays(r.days)}>
              {r.label}
            </button>
          ))}
        </div>
      </PageHeader>

      <Card title="Daily waste by stream" subtitle={`City total, last ${days} days`}>
        <Async result={trend} height={300}>
          {(d) => <WasteTrendChart data={d} height={300} />}
        </Async>
      </Card>

      <div className="grid-2">
        <Card title="Weekly rhythm" subtitle="Average kg per bin per day, by zone type (last 120 days)">
          <Async result={weekday} height={300}>
            {(d) => <WeekdayChart data={d} />}
          </Async>
        </Card>
        <Card title="Seasonality" subtitle="Average daily city waste per month">
          <Async result={monthly} height={300}>
            {(d) => <MonthlyChart data={d} height={300} />}
          </Async>
        </Card>
      </div>

      <Card title="Composition" subtitle={`Share of weight by stream, last ${days} days`}>
        <Async result={comp} height={100}>
          {(d) => <CompositionBar data={d} />}
        </Async>
      </Card>

      <Card title="Zone breakdown" subtitle={`Last ${days} days`} bodyClass="flush">
        <Async result={zones} height={240}>
          {(rows) => (
            <div className="table-scroll">
              <table className="table">
                <thead>
                  <tr>
                    <th>Zone</th>
                    <th>Type</th>
                    <th className="num">Bins</th>
                    <th className="num">Total waste</th>
                    <th className="num">Per bin</th>
                    <th className="num">Avg fill now</th>
                    <th className="num">Collections</th>
                    <th className="num">Overflows</th>
                    <th className="num">Overflow rate</th>
                  </tr>
                </thead>
                <tbody>
                  {rows.map((z) => (
                    <tr key={z.zone_id}>
                      <td className="strong">{z.zone_name}</td>
                      <td>{fmt.title(z.zone_type)}</td>
                      <td className="num">{z.bin_count}</td>
                      <td className="num">{fmt.kg(z.waste_kg)}</td>
                      <td className="num">{fmt.kg(z.waste_per_bin_kg)}</td>
                      <td className="num">{z.avg_fill_pct}%</td>
                      <td className="num">{z.collections}</td>
                      <td className="num">{z.overflows}</td>
                      <td className="num">{((100 * z.overflows) / (z.bin_count * days)).toFixed(1)}%</td>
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
