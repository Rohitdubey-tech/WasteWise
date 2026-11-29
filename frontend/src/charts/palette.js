// Chart colours for the dark theme. Categorical slots use the dark-surface
// steps of the validated palette, assigned in a fixed order and tied to the
// entity (a waste type or zone type always keeps its colour). Single-series
// charts use the brand green. Status colours are reserved for bin state and
// always appear with a text label.

export const BRAND = "#6cc47a";
export const BRAND_DIM = "#3d7a48";

export const SERIES = ["#338ced", "#e76624", "#00a888", "#d28e05", "#e24d8b", "#0aac23", "#9887ef", "#eb6263"];

export const WASTE_TYPES = ["general", "recyclable", "organic"];
export const WASTE_COLORS = { general: SERIES[0], recyclable: SERIES[1], organic: SERIES[2] };

export const ZONE_TYPES = ["commercial", "market", "residential", "institutional", "industrial", "mixed"];
export const ZONE_COLORS = Object.fromEntries(ZONE_TYPES.map((z, i) => [z, SERIES[i]]));

export const STATUS = {
  normal: { color: "#0aac23", label: "Normal" },
  moderate: { color: "#fbb315", label: "Moderate" },
  high: { color: "#f18a59", label: "High" },
  critical: { color: "#dc3c3d", label: "Critical" },
};

export const TRUCK_COLORS = SERIES;

export const INK = {
  primary: "#efefef",
  secondary: "#9c9c9c",
  grid: "#2b2b2b",
  axis: "#474747",
  surface: "#1c1c1c",
  track: "#2a2a2a",
};

export const axisProps = {
  stroke: INK.axis,
  tick: { fill: INK.secondary, fontSize: 12 },
  tickLine: false,
};

export const cursorFill = { fill: "rgba(255,255,255,0.04)" };

export const fmt = {
  kg: (v) => (v >= 1000 ? `${(v / 1000).toFixed(1)} t` : `${Math.round(v)} kg`),
  num: (v) => Number(v).toLocaleString(undefined, { maximumFractionDigits: 1 }),
  pct: (v) => `${Number(v).toFixed(0)}%`,
  title: (s) => (s ? s.charAt(0).toUpperCase() + s.slice(1) : s),
  date: (s) => new Date(`${s}T00:00:00`).toLocaleDateString(undefined, { month: "short", day: "numeric" }),
};
