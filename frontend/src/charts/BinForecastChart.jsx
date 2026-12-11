import {
  Bar,
  CartesianGrid,
  ComposedChart,
  ErrorBar,
  Line,
  LineChart,
  ReferenceLine,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import ChartTooltip from "./ChartTooltip";
import SeriesLegend from "./Legend";
import { INK, SERIES, STATUS, axisProps, cursorFill, fmt } from "./palette";

/** Daily kg: recent history beside the model's forecast with an 80% range. */
export function DailyWasteForecast({ series, height = 240 }) {
  const history = series.history.map((h) => ({ date: h.date, actual: h.waste_kg, collected: h.collected }));
  const forecast = series.forecast.map((f) => ({
    date: f.date,
    actual: f.actual_waste_kg ?? undefined,
    forecast: f.predicted_waste_kg,
    range: [f.predicted_waste_kg - f.lower_kg, f.upper_kg - f.predicted_waste_kg],
    lower: f.lower_kg,
    upper: f.upper_kg,
  }));
  const data = [...history.slice(-21), ...forecast];
  return (
    <div>
      <SeriesLegend
        items={[
          { key: "actual", label: "Measured", color: SERIES[0] },
          { key: "forecast", label: "Forecast (80% range)", color: SERIES[1] },
        ]}
      />
      <ResponsiveContainer width="100%" height={height}>
        <ComposedChart data={data} margin={{ top: 8, right: 8, left: 0, bottom: 0 }} barCategoryGap={3}>
          <CartesianGrid stroke={INK.grid} vertical={false} />
          <XAxis dataKey="date" tickFormatter={fmt.date} minTickGap={24} {...axisProps} />
          <YAxis width={48} {...axisProps} axisLine={false} unit=" kg" />
          <Tooltip
            cursor={cursorFill}
            content={
              <ChartTooltip
                labelFormatter={(l) => fmt.date(l)}
                valueFormatter={(v) => `${Number(v).toFixed(1)} kg`}
                extra={(p) =>
                  p.upper !== undefined ? (
                    <div className="chart-tip-foot">
                      Range {p.lower.toFixed(0)}–{p.upper.toFixed(0)} kg
                    </div>
                  ) : p.collected ? (
                    <div className="chart-tip-foot">Bin emptied this day</div>
                  ) : null
                }
              />
            }
          />
          <Bar dataKey="actual" name="Measured" fill={SERIES[0]} radius={[4, 4, 0, 0]} maxBarSize={18} />
          <Bar dataKey="forecast" name="Forecast" fill={SERIES[1]} radius={[4, 4, 0, 0]} maxBarSize={18}>
            <ErrorBar dataKey="range" width={6} strokeWidth={1.5} stroke={INK.primary} />
          </Bar>
        </ComposedChart>
      </ResponsiveContainer>
    </div>
  );
}

/** Projected fill level, with or without the bin's usual pickups, against the 100% line. */
export function FillProjection({ series, schedule = false, height = 200 }) {
  const data = [
    { date: series.as_of, fill: series.current_fill_pct },
    ...series.forecast.map((f) => ({
      date: f.date,
      fill: schedule ? f.scheduled_fill_pct : f.cumulative_fill_pct,
      pickup: schedule && f.scheduled_pickup,
    })),
  ];
  const max = Math.max(110, ...data.map((d) => d.fill));
  return (
    <ResponsiveContainer width="100%" height={height}>
      <LineChart data={data} margin={{ top: 12, right: 12, left: 0, bottom: 0 }}>
        <CartesianGrid stroke={INK.grid} vertical={false} />
        <XAxis dataKey="date" tickFormatter={fmt.date} {...axisProps} />
        <YAxis width={48} domain={[0, Math.ceil(max / 50) * 50]} {...axisProps} axisLine={false} unit="%" />
        <ReferenceLine
          y={100}
          stroke={STATUS.critical.color}
          strokeDasharray="4 4"
          label={{ value: "Full", position: "insideTopRight", fill: INK.secondary, fontSize: 12 }}
        />
        <Tooltip
          content={
            <ChartTooltip
              labelFormatter={(l) => fmt.date(l)}
              valueFormatter={(v) => `${v.toFixed(0)}%`}
              extra={(p) => (p?.pickup ? <div className="chart-tip-foot">Scheduled pickup that morning</div> : null)}
            />
          }
        />
        <Line
          dataKey="fill"
          name="Projected fill"
          stroke={SERIES[1]}
          strokeWidth={2}
          dot={{ r: 4, stroke: INK.surface, strokeWidth: 2, fill: SERIES[1] }}
        />
      </LineChart>
    </ResponsiveContainer>
  );
}
