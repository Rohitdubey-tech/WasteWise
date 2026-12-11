import { useEffect } from "react";
import { CircleMarker, MapContainer, Marker, Polyline, TileLayer, Tooltip, useMap } from "react-leaflet";
import L from "leaflet";
import "leaflet/dist/leaflet.css";
import { INK, STATUS, fmt } from "../charts/palette";
import { statusFor } from "./FillBar";

const depotIcon = L.divIcon({
  className: "depot-icon",
  html: '<div class="depot-pin">D</div>',
  iconSize: [26, 26],
  iconAnchor: [13, 13],
});

/** Re-fit the view whenever the set of bins on the map changes. */
function FitBounds({ points }) {
  const map = useMap();
  const key = points.map((p) => p.join(",")).join("|");
  useEffect(() => {
    if (points.length) map.fitBounds(points, { padding: [24, 24], maxZoom: 15 });
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [key, map]);
  return null;
}

/**
 * City map of bins coloured by fill status. `valueKey` picks which fill value
 * drives the colour (current or predicted). Optional `routes` draws truck paths.
 */
export default function BinMap(props) {
  const depotList = props.depots || (props.depot ? [props.depot] : []);
  return <BinMapInner {...props} depotList={depotList} />;
}

function BinMapInner({
  bins = [],
  valueKey = "fill_level_pct",
  height = 420,
  routes = [],
  depot,
  depots,
  onSelect,
  selectedId,
  depotList,
}) {
  const center = bins.length
    ? [bins.reduce((s, b) => s + b.lat, 0) / bins.length, bins.reduce((s, b) => s + b.lon, 0) / bins.length]
    : [12.9716, 77.5946];

  return (
    <div className="map-wrap" style={{ height }}>
      <MapContainer center={center} zoom={13} scrollWheelZoom={false} style={{ height: "100%", width: "100%" }}>
        <TileLayer
          attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors'
          url="https://tile.openstreetmap.org/{z}/{x}/{y}.png"
        />
        <FitBounds points={[...bins.map((b) => [b.lat, b.lon]), ...depotList.map((d) => [d.lat, d.lon])]} />
        {routes.map((r) => (
          <Polyline
            key={r.truck_id}
            positions={r.path}
            pathOptions={{ color: r.color, weight: 3, opacity: 0.85 }}
          />
        ))}
        {bins.map((b) => {
          const value = b[valueKey] ?? 0;
          const status = statusFor(value);
          const selected = b.bin_id === selectedId;
          return (
            <CircleMarker
              key={b.bin_id}
              center={[b.lat, b.lon]}
              radius={selected ? 10 : 7}
              pathOptions={{
                color: selected ? INK.primary : INK.surface,
                weight: selected ? 3 : 2,
                fillColor: b.routeColor || STATUS[status].color,
                fillOpacity: 0.95,
              }}
              eventHandlers={onSelect ? { click: () => onSelect(b.bin_id) } : undefined}
            >
              <Tooltip direction="top" offset={[0, -6]}>
                <div className="map-tip">
                  <strong>{b.bin_id}</strong> · {b.zone_name}
                  <div>
                    {fmt.title(b.waste_type)} · {b.capacity_kg} kg bin
                  </div>
                  <div>
                    {valueKey === "predicted_fill_pct" ? "Predicted fill" : "Fill"}: <b>{value.toFixed(0)}%</b> (
                    {STATUS[status].label})
                  </div>
                  {b.stopOrder && <div>Truck {b.truckId}, stop {b.stopOrder}</div>}
                </div>
              </Tooltip>
            </CircleMarker>
          );
        })}
        {depotList.map((d) => (
          <Marker key={d.name} position={[d.lat, d.lon]} icon={depotIcon}>
            <Tooltip direction="top">{d.name}</Tooltip>
          </Marker>
        ))}
      </MapContainer>
    </div>
  );
}

export function StatusLegend() {
  return (
    <div className="legend">
      {Object.entries(STATUS).map(([k, s]) => (
        <span key={k} className="legend-item">
          <span className="swatch round" style={{ background: s.color }} />
          {s.label}
        </span>
      ))}
    </div>
  );
}
