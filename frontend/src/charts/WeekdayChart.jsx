import { CartesianGrid, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import ChartTooltip from "./ChartTooltip";
import SeriesLegend from "./Legend";
import { INK, ZONE_COLORS, ZONE_TYPES, axisProps, fmt } from "./palette";

/** Average kg per bin per day across the week, one line per zone type. */
export default function WeekdayChart({ data, height = 300 }) {
  const present = ZONE_TYPES.filter((z) => data.some((d) => d[z] !== undefined));
  return (
    <div>
      <SeriesLegend items={present.map((k) => ({ key: k, color: ZONE_COLORS[k] }))} />
      <ResponsiveContainer width="100%" height={height}>
        <LineChart data={data} margin={{ top: 8, right: 12, left: 0, bottom: 0 }}>
          <CartesianGrid stroke={INK.grid} vertical={false} />
          <XAxis dataKey="weekday" {...axisProps} />
          <YAxis width={48} tickFormatter={(v) => `${v}`} {...axisProps} axisLine={false} unit=" kg" />
          <Tooltip content={<ChartTooltip valueFormatter={(v) => `${v} kg / bin`} />} />
          {present.map((k) => (
            <Line
              key={k}
              dataKey={k}
              name={fmt.title(k)}
              stroke={ZONE_COLORS[k]}
              strokeWidth={2}
              dot={{ r: 4, stroke: INK.surface, strokeWidth: 2, fill: ZONE_COLORS[k] }}
              activeDot={{ r: 5, stroke: INK.surface, strokeWidth: 2 }}
            />
          ))}
        </LineChart>
      </ResponsiveContainer>
    </div>
  );
}
