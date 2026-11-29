// Shared tooltip: label on top, one row per series with a colour key.
export default function ChartTooltip({ active, payload, label, labelFormatter, valueFormatter, extra }) {
  if (!active || !payload?.length) return null;
  const rows = payload.filter((p) => p.value !== null && p.value !== undefined);
  return (
    <div className="chart-tip">
      <div className="chart-tip-label">{labelFormatter ? labelFormatter(label, payload) : label}</div>
      {rows.map((p) => (
        <div className="chart-tip-row" key={p.dataKey}>
          <span className="swatch" style={{ background: p.color || p.fill || p.stroke }} />
          <span className="chart-tip-name">{p.name}</span>
          <span className="chart-tip-value">{valueFormatter ? valueFormatter(p.value, p) : p.value}</span>
        </div>
      ))}
      {extra && extra(payload[0]?.payload)}
    </div>
  );
}
