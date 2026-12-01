import { Area, AreaChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import ChartTooltip from "./ChartTooltip";
import { BRAND, INK, fmt } from "./palette";

/** Running total of city waste over the period (one series). */
export default function CumulativeChart({ data, height = 200 }) {
  let sum = 0;
  const rows = data.map((d) => ({ date: d.date, cumulative: (sum += d.total), day: d.total }));
  return (
    <ResponsiveContainer width="100%" height={height}>
      <AreaChart data={rows} margin={{ top: 10, right: 6, left: 6, bottom: 0 }}>
        <defs>
          <linearGradient id="cumFill" x1="0" x2="0" y1="0" y2="1">
            <stop offset="0%" stopColor={BRAND} stopOpacity={0.35} />
            <stop offset="100%" stopColor={BRAND} stopOpacity={0} />
          </linearGradient>
        </defs>
        <XAxis dataKey="date" hide />
        <YAxis hide domain={[0, "dataMax"]} />
        <Tooltip
          cursor={{ stroke: "rgba(255,255,255,0.4)" }}
          content={
            <ChartTooltip
              labelFormatter={(l) => fmt.date(l)}
              valueFormatter={(v) => fmt.kg(v)}
              extra={(p) => <div className="chart-tip-foot">{fmt.kg(p.day)} that day</div>}
            />
          }
        />
        <Area
          type="monotone"
          dataKey="cumulative"
          name="Running total"
          stroke={BRAND}
          strokeWidth={2.5}
          fill="url(#cumFill)"
          activeDot={{ r: 5, stroke: INK.surface, strokeWidth: 2, fill: BRAND }}
        />
      </AreaChart>
    </ResponsiveContainer>
  );
}
