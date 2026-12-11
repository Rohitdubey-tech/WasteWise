// Chart colours. Categorical slots come from the validated palette (light and
// dark steps of the same hues), assigned in a fixed order and tied to the
// entity: a waste type or zone type always keeps its colour. Single-series
// charts use the brand green. Status colours are reserved for bin state and
// always appear with a text label.
//
// The exported objects are updated in place by applyTheme(); the layout
// remounts pages on a theme change so every chart re-reads them.

const THEMES = {
  dark: {
    brand: "#6cc47a",
    brandDim: "#3d7a48",
    brandStart: "#3f8f4d",
    onBrand: "#0c1a0f",
    series: ["#338ced", "#e76624", "#00a888", "#d28e05", "#e24d8b", "#0aac23", "#9887ef", "#eb6263"],
    ink: { primary: "#efefef", secondary: "#9c9c9c", grid: "#2b2b2b", axis: "#474747", surface: "#1c1c1c", track: "#2a2a2a", gaugeTrack: "#3a3a3a", muted: "#6b6b6b" },
  },
  light: {
    brand: "#2e9d4c",
    brandDim: "#a6d6b0",
    brandStart: "#7cc48d",
    onBrand: "#ffffff",
    series: ["#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac", "#008a17", "#6a4ce2", "#ec4647"],
    ink: { primary: "#191919", secondary: "#666666", grid: "#e7e7e7", axis: "#c2c2c2", surface: "#ffffff", track: "#eef0ec", gaugeTrack: "#e3e6e1", muted: "#b8b8b8" },
  },
};

export const SERIES = [...THEMES.dark.series];
export const INK = { ...THEMES.dark.ink, onBrand: THEMES.dark.onBrand };
export const THEME = { brand: THEMES.dark.brand, brandDim: THEMES.dark.brandDim, brandStart: THEMES.dark.brandStart, name: "dark" };
// Kept as live getters so existing imports (BRAND, BRAND_DIM) follow the theme.
export let BRAND = THEME.brand;
export let BRAND_DIM = THEME.brandDim;

export const WASTE_TYPES = ["general", "recyclable", "organic"];
export const WASTE_COLORS = {};
export const ZONE_TYPES = ["commercial", "market", "residential", "institutional", "industrial", "mixed"];
export const ZONE_COLORS = {};
export const TRUCK_COLORS = SERIES;

function sync() {
  WASTE_TYPES.forEach((k, i) => (WASTE_COLORS[k] = SERIES[i]));
  ZONE_TYPES.forEach((k, i) => (ZONE_COLORS[k] = SERIES[i]));
}
sync();

export function applyTheme(name) {
  const t = THEMES[name] || THEMES.dark;
  SERIES.splice(0, SERIES.length, ...t.series);
  Object.assign(INK, t.ink, { onBrand: t.onBrand });
  Object.assign(THEME, { brand: t.brand, brandDim: t.brandDim, brandStart: t.brandStart, name });
  BRAND = t.brand;
  BRAND_DIM = t.brandDim;
  sync();
}

export const STATUS = {
  normal: { color: "#0aac23", label: "Normal" },
  moderate: { color: "#fbb315", label: "Moderate" },
  high: { color: "#f18a59", label: "High" },
  critical: { color: "#dc3c3d", label: "Critical" },
};

export const axisProps = {
  get stroke() {
    return INK.axis;
  },
  get tick() {
    return { fill: INK.secondary, fontSize: 12 };
  },
  tickLine: false,
};

export const cursorFill = {
  get fill() {
    return THEME.name === "light" ? "rgba(11,11,11,0.04)" : "rgba(255,255,255,0.04)";
  },
};

export const fmt = {
  kg: (v) => (v >= 1000 ? `${(v / 1000).toFixed(1)} t` : `${Math.round(v)} kg`),
  num: (v) => Number(v).toLocaleString(undefined, { maximumFractionDigits: 1 }),
  pct: (v) => `${Number(v).toFixed(0)}%`,
  title: (s) => (s ? s.charAt(0).toUpperCase() + s.slice(1) : s),
  date: (s) => new Date(`${s}T00:00:00`).toLocaleDateString(undefined, { month: "short", day: "numeric" }),
};
