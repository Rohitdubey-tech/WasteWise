import { fmt } from "./palette";

export default function SeriesLegend({ items }) {
  return (
    <div className="legend">
      {items.map(({ key, label, color, dashed }) => (
        <span key={key} className="legend-item">
          <span className={`swatch ${dashed ? "dashed" : ""}`} style={{ background: dashed ? "transparent" : color, borderColor: color }} />
          {label ?? fmt.title(key)}
        </span>
      ))}
    </div>
  );
}
