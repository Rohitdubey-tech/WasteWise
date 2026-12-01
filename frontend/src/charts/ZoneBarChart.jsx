import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import ChartTooltip from "./ChartTooltip";
import { BRAND, INK, SERIES, axisProps, cursorFill, fmt } from "./palette";

/** Waste per zone (one series, so no legend). */
export default function ZoneBarChart({ data, dataKey = "waste_kg", name = "Waste", height = 300 }) {
  return (
    <ResponsiveContainer width="100%" height={height}>
      <BarChart data={data} layout="vertical" margin={{ top: 4, right: 16, left: 8, bottom: 0 }} barCategoryGap={6}>
        <CartesianGrid stroke={INK.grid} horizontal={false} />
        <XAxis type="number" tickFormatter={fmt.kg} {...axisProps} />
        <YAxis type="category" dataKey="zone_name" width={170} interval={0} {...axisProps} axisLine={false} />
        <Tooltip
          cursor={cursorFill}
          content={
            <ChartTooltip
              valueFormatter={(v) => fmt.kg(v)}
              extra={(p) => (
                <div className="chart-tip-foot">
                  {fmt.title(p.zone_type)} · {p.bin_count} bins · {p.overflows} overflows · avg fill {p.avg_fill_pct}%
                </div>
              )}
            />
          }
        />
        <Bar dataKey={dataKey} name={name} fill={BRAND} radius={[0, 4, 4, 0]} maxBarSize={22} />
      </BarChart>
    </ResponsiveContainer>
  );
}
