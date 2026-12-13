import { useMemo, useState } from "react";
import { Fuel, Leaf, MapPin, Route as RouteIcon } from "lucide-react";
import BinMap from "../components/BinMap";
import Card from "../components/Card";
import PageHeader from "../components/PageHeader";
import StatCard from "../components/StatCard";
import { Async } from "../components/States";
import SeriesLegend from "../charts/Legend";
import { INK, TRUCK_COLORS, fmt } from "../charts/palette";
import { useApi, useDebounced } from "../hooks/useApi";
import { api } from "../services/api";

export default function RoutePlanner() {
  const zones = useApi(() => api.zones(), []);
  const forecast = useApi(() => api.forecast(), []);
  const [threshold, setThreshold] = useState(75);
  const [trucks, setTrucks] = useState(3);
  const [capacity, setCapacity] = useState(6000);
  const [zone, setZone] = useState("");
  const [trips, setTrips] = useState(1);
  const [shift, setShift] = useState(8);
  const t = useDebounced(threshold, 250);
  const plan = useApi(
    () => api.routes({ threshold_pct: t, trucks, truck_capacity_kg: capacity, zone_id: zone, trips, shift_hours: shift }),
    [t, trucks, capacity, zone, trips, shift],
  );

  // Colour each selected bin by its truck; unselected bins stay grey.
  const mapBins = useMemo(() => {
    if (!forecast.data || !plan.data) return [];
    const assign = {};
    plan.data.trucks.forEach((tr) =>
      tr.stops.forEach((s) => (assign[s.bin_id] = { color: TRUCK_COLORS[tr.truck_id - 1], truck: tr.truck_id, order: s.order })),
    );
    return forecast.data.forecasts
      .filter((b) => !zone || b.zone_id === zone)
      .map((b) => ({
        ...b,
        routeColor: assign[b.bin_id]?.color || INK.muted,
        truckId: assign[b.bin_id]?.truck,
        stopOrder: assign[b.bin_id]?.order,
      }));
  }, [forecast.data, plan.data, zone]);

  const routes = (plan.data?.trucks || []).map((tr) => ({ ...tr, color: TRUCK_COLORS[tr.truck_id - 1] }));

  return (
    <div className="page">
      <PageHeader
        title="Route planner"
        description="Visit only the bins the model expects to be nearly full tomorrow, split across the fleet and ordered to shorten the drive."
      />

      <div className="filters controls">
        <label className="slider">
          <span>
            Collect bins predicted at least <b>{threshold}%</b> full
          </span>
          <input type="range" min={40} max={95} step={5} value={threshold} onChange={(e) => setThreshold(Number(e.target.value))} />
        </label>
        <label>
          <span className="muted small">Trucks</span>
          <select className="input" value={trucks} onChange={(e) => setTrucks(Number(e.target.value))}>
            {[1, 2, 3, 4, 5, 6].map((n) => (
              <option key={n}>{n}</option>
            ))}
          </select>
        </label>
        <label>
          <span className="muted small">Truck capacity</span>
          <select className="input" value={capacity} onChange={(e) => setCapacity(Number(e.target.value))}>
            {[3000, 4500, 6000, 8000, 10000].map((n) => (
              <option key={n} value={n}>
                {n / 1000} t
              </option>
            ))}
          </select>
        </label>
        <label>
          <span className="muted small">Trips per truck</span>
          <select className="input" value={trips} onChange={(e) => setTrips(Number(e.target.value))}>
            {[1, 2, 3].map((n) => (
              <option key={n} value={n}>
                {n}
              </option>
            ))}
          </select>
        </label>
        <label>
          <span className="muted small">Shift</span>
          <select className="input" value={shift} onChange={(e) => setShift(Number(e.target.value))}>
            {[4, 6, 8, 10].map((n) => (
              <option key={n} value={n}>
                {n} h
              </option>
            ))}
          </select>
        </label>
        <label>
          <span className="muted small">Zone</span>
          <select className="input" value={zone} onChange={(e) => setZone(e.target.value)}>
            <option value="">Whole city</option>
            {(zones.data || []).map((z) => (
              <option key={z.zone_id} value={z.zone_id}>
                {z.name}
              </option>
            ))}
          </select>
        </label>
      </div>

      <Async result={plan} height={110}>
        {(p) => (
          <>
            <div className="stat-grid four">
              <StatCard label="Bins to visit" value={`${p.bins_selected} / ${p.bins_total}`} icon={MapPin} hint={`For ${fmt.date(p.forecast_date)}`} />
              <StatCard
                label="Planned distance"
                value={`${p.total_distance_km} km`}
                icon={RouteIcon}
                delta={{ value: -p.distance_saved_pct, good: true, label: "vs visiting every bin" }}
                hint={`${p.baseline_distance_km} km if every bin is visited`}
              />
              <StatCard label="Fuel saved" value={`${p.fuel_saved_l} L`} icon={Fuel} hint="Diesel, per collection day" />
              <StatCard label="CO₂ avoided" value={`${p.co2_saved_kg} kg`} icon={Leaf} hint="Per collection day" />
            </div>
            <div className="badge-row">
              <span className="status-pill">Solver: {p.solver === "or-tools" ? "Google OR-Tools" : "sweep heuristic"}</span>
              <span className="status-pill">
                Distances: {p.distance_source === "road" ? "road network (OSRM)" : "straight line × 1.3"}
              </span>
              <span className="status-pill">Depots: {p.depots.map((d) => d.name).join(", ")}</span>
            </div>
            {p.unassigned_bins.length > 0 && (
              <div className="banner warn">
                {p.unassigned_bins.length} bins don't fit in the fleet's capacity: {p.unassigned_bins.join(", ")}. Add a
                truck or raise capacity.
              </div>
            )}
          </>
        )}
      </Async>

      <div className="grid-2-1">
        <Card
          title="Route map"
          subtitle="Coloured bins are on a route; grey bins are skipped"
          actions={
            routes.length > 0 && (
              <SeriesLegend items={routes.map((r) => ({ key: r.truck_id, label: `Truck ${r.truck_id}`, color: r.color }))} />
            )
          }
        >
          <Async result={forecast} height={480}>
            {() => <BinMap bins={mapBins} valueKey="predicted_fill_pct" routes={routes} depots={plan.data?.depots} height={480} />}
          </Async>
        </Card>
        <Card title="Stops by truck" bodyClass="flush">
          <Async result={plan} height={480}>
            {(p) =>
              p.trucks.length === 0 ? (
                <div className="empty">No bins reach this threshold. Lower it to plan a route.</div>
              ) : (
                <div className="truck-list">
                  {routes.map((tr) => (
                    <div key={tr.truck_id} className="truck">
                      <div className="truck-head">
                        <span className="swatch round" style={{ background: tr.color }} />
                        <strong>Truck {tr.truck_id}</strong>
                        <span className="muted small">
                          {tr.depot} · {tr.stops.length} stops · {tr.distance_km} km · ~{Math.round(tr.duration_min / 6) / 10} h ·{" "}
                          {fmt.kg(tr.load_kg)}
                          {tr.trips > 1 ? ` over ${tr.trips} trips` : ""} ({tr.utilisation_pct}%)
                        </span>
                      </div>
                      <ol className="stops">
                        {tr.stops.map((s) => (
                          <li key={s.bin_id} style={s.collected ? { opacity: 0.55 } : undefined}>
                            <span className="strong">
                              {s.bin_id}
                              {s.collected ? " ✓" : ""}
                            </span>
                            {tr.trips > 1 && <span className="muted tiny">trip {s.trip}</span>}
                            <span className="muted small">{s.zone_name}</span>
                            <span className="num small">{s.predicted_fill_pct.toFixed(0)}%</span>
                          </li>
                        ))}
                      </ol>
                    </div>
                  ))}
                </div>
              )
            }
          </Async>
        </Card>
      </div>
    </div>
  );
}
