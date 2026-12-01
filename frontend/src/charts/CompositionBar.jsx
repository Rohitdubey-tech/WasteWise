import { WASTE_COLORS, WASTE_TYPES, fmt } from "./palette";

/** A single 100% segmented bar with direct labels: share of each waste stream. */
export default function CompositionBar({ data }) {
  const rows = WASTE_TYPES.map((k) => data.find((d) => d.waste_type === k)).filter(Boolean);
  return (
    <div className="composition">
      <div className="composition-bar" role="img" aria-label="Waste composition">
        {rows.map((r) => (
          <div
            key={r.waste_type}
            className="composition-seg"
            style={{ width: `${r.share_pct}%`, background: WASTE_COLORS[r.waste_type] }}
            title={`${fmt.title(r.waste_type)}: ${r.share_pct}% (${fmt.kg(r.waste_kg)})`}
          />
        ))}
      </div>
      <div className="composition-labels">
        {rows.map((r) => (
          <div key={r.waste_type} className="composition-label">
            <span className="swatch" style={{ background: WASTE_COLORS[r.waste_type] }} />
            <div>
              <div className="strong">{r.share_pct}%</div>
              <div className="muted small">
                {fmt.title(r.waste_type)} · {fmt.kg(r.waste_kg)}
              </div>
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}
