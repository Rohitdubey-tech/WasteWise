import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import ChartTooltip from "./ChartTooltip";
import { BRAND, INK, SERIES, axisProps, cursorFill, fmt } from "./palette";

/** Average daily city waste per month (one series). */
export default function MonthlyChart({ data, height = 280 }) {
  return (
    <ResponsiveContainer width="100%" height={height}>
      <BarChart data={data} margin={{ top: 8, right: 8, left: 0, bottom: 0 }} barCategoryGap={4}>
        <CartesianGrid stroke={INK.grid} vertical={false} />
        <XAxis dataKey="month" tickFormatter={(m) => m.split(" ")[0]} {...axisProps} />
        <YAxis width={56} tickFormatter={fmt.kg} {...axisProps} axisLine={false} />
        <Tooltip
          cursor={cursorFill}
          content={
            <ChartTooltip
              valueFormatter={(v) => `${fmt.kg(v)} / day`}
              extra={(p) => (
                <div className="chart-tip-foot">
                  {p.overflows} overflows · {p.temperature_c}°C avg · {p.rainfall_mm} mm rain/day
                </div>
              )}
            />
          }
        />
        <Bar dataKey="avg_daily_kg" name="Avg daily waste" fill={BRAND} radius={[4, 4, 0, 0]} maxBarSize={36} />
      </BarChart>
    </ResponsiveContainer>
  );
}
