import { useEffect, useState } from "react";

// Original illustration: a few city blocks, smart bins showing their fill
// level, and a collection truck driving the planned route past the full ones.
const BINS = [
  { x: 118, y: 92, fill: 0.92, status: "critical", label: "92%" },
  { x: 300, y: 70, fill: 0.81, status: "high", label: "81%" },
  { x: 404, y: 178, fill: 0.95, status: "critical", label: "95%" },
  { x: 214, y: 236, fill: 0.58, status: "moderate", label: "58%" },
  { x: 92, y: 300, fill: 0.88, status: "high", label: "88%" },
  { x: 356, y: 318, fill: 0.24, status: "normal", label: "24%", skipped: true },
  { x: 446, y: 64, fill: 0.31, status: "normal", label: "31%", skipped: true },
];
const STATUS = { critical: "#dc3c3d", high: "#f18a59", moderate: "#fbb315", normal: "#0aac23" };
const ROUTE = "M 250 380 L 250 300 L 150 300 L 150 120 L 300 120 L 300 160 L 420 160 L 420 230 L 250 230 L 250 300";

function Bin({ x, y, fill, status, label, skipped }) {
  const h = 30;
  return (
    <g transform={`translate(${x - 13} ${y - 18})`} opacity={skipped ? 0.45 : 1}>
      <rect x="-3" y="-5" width="32" height="5" rx="2" fill="var(--ink-2)" />
      <rect x="0" y="1" width="26" height={h} rx="4" fill="var(--card)" stroke="var(--ink-2)" strokeWidth="1.5" />
      <rect x="3" y={1 + 3 + (h - 6) * (1 - fill)} width="20" height={(h - 6) * fill} rx="2" fill={STATUS[status]} />
      <rect x="-6" y="38" width="38" height="16" rx="8" fill="var(--card)" stroke="var(--line-2)" />
      <text x="13" y="49.5" textAnchor="middle" fontSize="10" fontWeight="700" fill="var(--ink)">
        {label}
      </text>
    </g>
  );
}

export default function CityIllustration() {
  const [motion, setMotion] = useState(true);
  useEffect(() => {
    setMotion(!window.matchMedia?.("(prefers-reduced-motion: reduce)").matches);
  }, []);
  return (
    <svg viewBox="0 0 520 420" className="city-art" role="img" aria-label="Smart bins across city blocks, with a collection truck following a route past the full ones">
      <defs>
        <pattern id="ww-grid" width="26" height="26" patternUnits="userSpaceOnUse">
          <path d="M 26 0 L 0 0 0 26" fill="none" stroke="var(--line)" strokeWidth="1" />
        </pattern>
      </defs>
      <rect width="520" height="420" rx="22" fill="url(#ww-grid)" />
      {/* city blocks */}
      {[
        [30, 30, 100, 70], [170, 30, 110, 70], [320, 20, 80, 120], [430, 90, 70, 50],
        [30, 140, 100, 140], [170, 140, 110, 70], [300, 190, 100, 20], [440, 250, 60, 120],
        [170, 250, 60, 30], [290, 250, 130, 50], [30, 330, 200, 60], [290, 340, 130, 50],
      ].map(([x, y, w, h], i) => (
        <rect key={i} x={x} y={y} width={w} height={h} rx="8" fill="var(--city-block)" />
      ))}
      {/* planned route */}
      <path d={ROUTE} fill="none" stroke="var(--brand)" strokeWidth="5" strokeLinecap="round" strokeLinejoin="round" opacity="0.25" />
      <path d={ROUTE} fill="none" stroke="var(--brand)" strokeWidth="2.5" strokeDasharray="8 7" strokeLinecap="round" strokeLinejoin="round" />
      {/* depot */}
      <g transform="translate(236 366)">
        <rect width="28" height="28" rx="7" fill="var(--brand)" />
        <text x="14" y="19" textAnchor="middle" fontSize="13" fontWeight="800" fill="var(--brand-ink)">
          D
        </text>
      </g>
      {BINS.map((b) => (
        <Bin key={`${b.x}-${b.y}`} {...b} />
      ))}
      {/* truck */}
      <g>
        <g transform="translate(-16 -11)">
          <rect x="0" y="2" width="22" height="16" rx="3" fill="var(--brand)" />
          <rect x="22" y="7" width="10" height="11" rx="2" fill="var(--brand)" />
          <rect x="24" y="9" width="6" height="4" rx="1" fill="var(--card)" />
          <circle cx="8" cy="19" r="3.2" fill="var(--ink)" />
          <circle cx="26" cy="19" r="3.2" fill="var(--ink)" />
        </g>
        {motion ? (
          <animateMotion dur="14s" repeatCount="indefinite" rotate="auto" path={ROUTE} />
        ) : (
          <animateTransform attributeName="transform" type="translate" values="150 210" dur="1s" fill="freeze" />
        )}
      </g>
    </svg>
  );
}
