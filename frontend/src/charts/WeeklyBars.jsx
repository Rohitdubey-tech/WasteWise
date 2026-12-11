import { Bar, BarChart, LabelList, ResponsiveContainer, Tooltip, XAxis } from "recharts";
import ChartTooltip from "./ChartTooltip";
import { BRAND, INK, cursorFill, fmt } from "./palette";

// Value printed vertically inside the most recent bar.
function LastLabel({ x, y, width, height, value, index, count }) {
  if (index !== count - 1 || height < 60) return null;
  const cx = x + width / 2;
  const cy = y + 34;
  return (
    <text x={cx} y={cy} transform={`rotate(-90 ${cx} ${cy})`} textAnchor="middle" dominantBaseline="central" fill={INK.onBrand} fontSize="12" fontWeight="700">
      {fmt.kg(value)}
    </text>
  );
}

/** Daily totals as rounded bars on full-height tracks (one series, no legend). */
export default function WeeklyBars({ data, height = 190 }) {
  return (
    <ResponsiveContainer width="100%" height={height}>
      <BarChart data={data} margin={{ top: 0, right: 0, left: 0, bottom: 0 }} barCategoryGap={6}>
        <XAxis dataKey="date" tickFormatter={(d) => new Date(`${d}T00:00:00`).toLocaleDateString(undefined, { weekday: "short" })} axisLine={false} tickLine={false} tick={{ fill: INK.secondary, fontSize: 11 }} />
        <Tooltip cursor={cursorFill} content={<ChartTooltip labelFormatter={(l) => fmt.date(l)} valueFormatter={(v) => fmt.kg(v)} />} />
        <Bar dataKey="total" name="City waste" fill={BRAND} radius={[10, 10, 10, 10]} background={{ fill: INK.track, radius: 10 }}>
          <LabelList dataKey="total" content={(p) => <LastLabel {...p} count={data.length} />} />
        </Bar>
      </BarChart>
    </ResponsiveContainer>
  );
}
