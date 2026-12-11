import { useId } from "react";
import { INK, THEME } from "../charts/palette";

/** Semicircle gauge: `value` of `max`, with the figure in the middle. */
export default function Gauge({ value, max, label, display }) {
  const id = useId();
  const pct = max ? Math.max(0, Math.min(1, value / max)) : 0;
  // Arc from left to right across the top half of a circle (r = 80).
  const arc = "M 20 100 A 80 80 0 0 1 180 100";
  const ticks = Array.from({ length: 25 }, (_, i) => {
    const a = Math.PI - (i / 24) * Math.PI;
    return { x1: 100 + 58 * Math.cos(a), y1: 100 - 58 * Math.sin(a), x2: 100 + 64 * Math.cos(a), y2: 100 - 64 * Math.sin(a) };
  });
  return (
    <div className="gauge">
      <svg viewBox="0 0 200 112" role="img" aria-label={`${display ?? value} ${label}`}>
        <defs>
          <linearGradient id={id} x1="0" x2="1" y1="0" y2="0">
            <stop offset="0%" stopColor={THEME.brandStart} />
            <stop offset="100%" stopColor={THEME.brand} />
          </linearGradient>
        </defs>
        <path d={arc} fill="none" stroke={INK.gaugeTrack} strokeWidth="22" strokeLinecap="round" />
        <path
          d={arc}
          fill="none"
          stroke={`url(#${id})`}
          strokeWidth="22"
          strokeLinecap="round"
          pathLength="100"
          strokeDasharray={`${pct * 100} 100`}
        />
        {ticks.map((t, i) => (
          <line key={i} {...t} stroke={THEME.name === "light" ? "rgba(0,0,0,0.08)" : "rgba(255,255,255,0.12)"} strokeWidth="1.2" />
        ))}
      </svg>
      <div className="gauge-center">
        <div className="gauge-value">{display ?? value}</div>
        <div className="gauge-label">{label}</div>
      </div>
    </div>
  );
}
