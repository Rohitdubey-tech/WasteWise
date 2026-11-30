import { STATUS } from "../charts/palette";

function statusFor(pct) {
  if (pct >= 90) return "critical";
  if (pct >= 75) return "high";
  if (pct >= 50) return "moderate";
  return "normal";
}

/** Horizontal fill gauge with the value printed beside it. */
export default function FillBar({ value, compact = false }) {
  const pct = Math.max(0, Math.min(100, value ?? 0));
  const color = STATUS[statusFor(pct)].color;
  return (
    <div className={`fillbar ${compact ? "compact" : ""}`} title={`${pct.toFixed(1)}% full`}>
      <div className="fillbar-track">
        <div className="fillbar-fill" style={{ width: `${pct}%`, background: color }} />
      </div>
      <span className="fillbar-value">{pct.toFixed(0)}%</span>
    </div>
  );
}

export { statusFor };
