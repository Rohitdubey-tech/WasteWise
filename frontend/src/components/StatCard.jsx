import { ArrowDownRight, ArrowUpRight, Info } from "lucide-react";

/**
 * KPI tile: title + info hint, a large value, and an optional change chip.
 * `delta` = { value: number (percent), good: boolean, label?: string }.
 */
export default function StatCard({ label, value, info, hint, delta }) {
  const up = delta && delta.value >= 0;
  const Arrow = up ? ArrowUpRight : ArrowDownRight;
  return (
    <div className="stat-card">
      <div className="stat-top">
        <span className="stat-label">{label}</span>
        {info && (
          <span className="stat-info" title={info} aria-label={info}>
            <Info size={15} aria-hidden />
          </span>
        )}
      </div>
      <div className="stat-bottom">
        <div className="stat-value">{value}</div>
        {delta ? (
          <div className="stat-delta">
            <span className={`delta-chip ${delta.good ? "good" : "bad"}`}>
              <Arrow size={12} strokeWidth={2.6} aria-hidden />
              {Math.abs(delta.value).toFixed(1)}%
            </span>
            <span className="muted tiny">{delta.label || "from last week"}</span>
          </div>
        ) : (
          hint && <div className="muted tiny stat-hint">{hint}</div>
        )}
      </div>
      {delta && hint && <div className="muted tiny stat-hint">{hint}</div>}
    </div>
  );
}
