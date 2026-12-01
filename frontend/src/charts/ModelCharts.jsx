import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Line,
  LineChart,
  ReferenceLine,
  ResponsiveContainer,
  Scatter,
  ScatterChart,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import ChartTooltip from "./ChartTooltip";
import SeriesLegend from "./Legend";
import { BRAND, BRAND_DIM, INK, SERIES, axisProps, cursorFill, fmt } from "./palette";

const pretty = (s) => s.replace(/_/g, " ");

export function FeatureImportanceChart({ data, top = 12, height = 360 }) {
  const rows = data.slice(0, top).map((d) => ({ ...d, label: pretty(d.feature) }));
  return (
    <ResponsiveContainer width="100%" height={height}>
      <BarChart data={rows} layout="vertical" margin={{ top: 4, right: 16, left: 8, bottom: 0 }} barCategoryGap={4}>
        <CartesianGrid stroke={INK.grid} horizontal={false} />
        <XAxis type="number" {...axisProps} unit=" kg" />
        <YAxis type="category" dataKey="label" width={160} interval={0} {...axisProps} axisLine={false} />
        <Tooltip
          cursor={cursorFill}
          content={
            <ChartTooltip
              valueFormatter={(v, p) => `+${v.toFixed(2)} kg MAE (±${p.payload.std.toFixed(2)})`}
            />
          }
        />
        <Bar dataKey="importance" name="MAE increase when shuffled" fill={BRAND} radius={[0, 4, 4, 0]} maxBarSize={18} />
      </BarChart>
    </ResponsiveContainer>
  );
}

export function ModelComparisonChart({ comparison, selected, height = 240 }) {
  const rows = Object.entries(comparison)
    .map(([name, m]) => ({ name: pretty(name), key: name, mae: m.mae, r2: m.r2, kind: m.kind }))
    .sort((a, b) => a.mae - b.mae);
  return (
    <div>
      <SeriesLegend
        items={[
          { key: "sel", label: "Selected model", color: BRAND },
          { key: "model", label: "Other models", color: BRAND_DIM },
          { key: "base", label: "Naive baselines", color: INK.axis },
        ]}
      />
      <ResponsiveContainer width="100%" height={height}>
        <BarChart data={rows} layout="vertical" margin={{ top: 4, right: 16, left: 8, bottom: 0 }} barCategoryGap={6}>
          <CartesianGrid stroke={INK.grid} horizontal={false} />
          <XAxis type="number" {...axisProps} unit=" kg" />
          <YAxis type="category" dataKey="name" width={140} interval={0} {...axisProps} axisLine={false} />
          <Tooltip
            cursor={cursorFill}
            content={
              <ChartTooltip
                valueFormatter={(v) => `${v.toFixed(2)} kg`}
                extra={(p) => <div className="chart-tip-foot">R² {p.r2.toFixed(3)}</div>}
              />
            }
          />
          <Bar dataKey="mae" name="Test MAE" radius={[0, 4, 4, 0]} maxBarSize={20}>
            {rows.map((r) => (
              <Cell key={r.key} fill={r.key === selected ? BRAND : r.kind === "baseline" ? INK.axis : BRAND_DIM} />
            ))}
          </Bar>
        </BarChart>
      </ResponsiveContainer>
    </div>
  );
}

export function ActualVsPredicted({ data, height = 320 }) {
  const max = Math.ceil(Math.max(...data.map((d) => Math.max(d.actual, d.predicted))) / 20) * 20;
  return (
    <ResponsiveContainer width="100%" height={height}>
      <ScatterChart margin={{ top: 8, right: 16, left: 0, bottom: 16 }}>
        <CartesianGrid stroke={INK.grid} />
        <XAxis
          type="number"
          dataKey="actual"
          name="Actual"
          domain={[0, max]}
          unit=" kg"
          {...axisProps}
          label={{ value: "Actual kg", position: "insideBottom", offset: -8, fill: INK.secondary, fontSize: 12 }}
        />
        <YAxis type="number" dataKey="predicted" name="Predicted" domain={[0, max]} unit=" kg" width={56} {...axisProps} />
        <ReferenceLine
          segment={[
            { x: 0, y: 0 },
            { x: max, y: max },
          ]}
          stroke={INK.axis}
          strokeDasharray="4 4"
        />
        <Tooltip
          cursor={{ strokeDasharray: "3 3" }}
          content={({ active, payload }) =>
            active && payload?.length ? (
              <div className="chart-tip">
                <div className="chart-tip-label">{fmt.title(payload[0].payload.zone_type)} bin-day</div>
                <div>Actual {payload[0].payload.actual.toFixed(1)} kg</div>
                <div>Predicted {payload[0].payload.predicted.toFixed(1)} kg</div>
              </div>
            ) : null
          }
        />
        <Scatter data={data} fill={BRAND} fillOpacity={0.55} shape="circle" />
      </ScatterChart>
    </ResponsiveContainer>
  );
}

export function DailyTotalChart({ data, height = 260 }) {
  return (
    <div>
      <SeriesLegend
        items={[
          { key: "actual", label: "Actual city total", color: SERIES[0] },
          { key: "prediction", label: "Model forecast", color: SERIES[1] },
        ]}
      />
      <ResponsiveContainer width="100%" height={height}>
        <LineChart data={data} margin={{ top: 8, right: 12, left: 0, bottom: 0 }}>
          <CartesianGrid stroke={INK.grid} vertical={false} />
          <XAxis dataKey="date" tickFormatter={fmt.date} minTickGap={32} {...axisProps} />
          <YAxis width={56} tickFormatter={fmt.kg} {...axisProps} axisLine={false} domain={["auto", "auto"]} />
          <Tooltip content={<ChartTooltip labelFormatter={(l) => fmt.date(l)} valueFormatter={(v) => fmt.kg(v)} />} />
          <Line dataKey="actual" name="Actual" stroke={SERIES[0]} strokeWidth={2} dot={false} />
          <Line dataKey="prediction" name="Forecast" stroke={SERIES[1]} strokeWidth={2} dot={false} />
        </LineChart>
      </ResponsiveContainer>
    </div>
  );
}

export function ResidualHistogram({ data, height = 220 }) {
  const rows = data.map((d) => ({ ...d, mid: ((d.bin_start + d.bin_end) / 2).toFixed(0) }));
  return (
    <ResponsiveContainer width="100%" height={height}>
      <BarChart data={rows} margin={{ top: 8, right: 8, left: 0, bottom: 0 }} barCategoryGap={1}>
        <CartesianGrid stroke={INK.grid} vertical={false} />
        <XAxis dataKey="mid" {...axisProps} unit=" kg" minTickGap={20} />
        <YAxis width={48} {...axisProps} axisLine={false} />
        <Tooltip
          cursor={cursorFill}
          content={
            <ChartTooltip
              labelFormatter={(_, p) => (p[0] ? `${p[0].payload.bin_start} to ${p[0].payload.bin_end} kg` : "")}
              valueFormatter={(v) => `${v} bin-days`}
            />
          }
        />
        <Bar dataKey="count" name="Error (actual − predicted)" fill={BRAND} radius={[3, 3, 0, 0]} />
      </BarChart>
    </ResponsiveContainer>
  );
}
