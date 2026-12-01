import { Area, AreaChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import ChartTooltip from "./ChartTooltip";
import SeriesLegend from "./Legend";
import { INK, WASTE_COLORS, WASTE_TYPES, axisProps, fmt } from "./palette";

/** Daily city waste, stacked by waste stream. */
export default function WasteTrendChart({ data, height = 280 }) {
  return (
    <div>
      <SeriesLegend items={WASTE_TYPES.map((k) => ({ key: k, color: WASTE_COLORS[k] }))} />
      <ResponsiveContainer width="100%" height={height}>
        <AreaChart data={data} margin={{ top: 8, right: 8, left: 0, bottom: 0 }}>
          <CartesianGrid stroke={INK.grid} vertical={false} />
          <XAxis dataKey="date" tickFormatter={fmt.date} minTickGap={36} {...axisProps} />
          <YAxis tickFormatter={fmt.kg} width={56} {...axisProps} axisLine={false} />
          <Tooltip
            content={
              <ChartTooltip
                labelFormatter={(l) => fmt.date(l)}
                valueFormatter={(v) => fmt.kg(v)}
                extra={(p) => (
                  <div className="chart-tip-foot">
                    Total {fmt.kg(p.total)} · {p.overflows} overflow{p.overflows === 1 ? "" : "s"}
                  </div>
                )}
              />
            }
          />
          {WASTE_TYPES.map((k) => (
            <Area
              key={k}
              type="monotone"
              dataKey={k}
              name={fmt.title(k)}
              stackId="1"
              stroke={INK.surface}
              strokeWidth={2}
              fill={WASTE_COLORS[k]}
              fillOpacity={0.9}
              activeDot={{ r: 4, stroke: INK.surface, strokeWidth: 2 }}
            />
          ))}
        </AreaChart>
      </ResponsiveContainer>
    </div>
  );
}
