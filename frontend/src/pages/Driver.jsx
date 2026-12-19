import { useMemo, useState } from "react";
import { CheckCircle2, Navigation, RotateCcw, Truck } from "lucide-react";
import BinMap from "../components/BinMap";
import Card from "../components/Card";
import PageHeader from "../components/PageHeader";
import StatCard from "../components/StatCard";
import { Async } from "../components/States";
import { INK, TRUCK_COLORS, fmt } from "../charts/palette";
import { useAuth } from "../hooks/useAuth";
import { useApi } from "../hooks/useApi";
import { api } from "../services/api";

const mapsLink = (s) => `https://www.google.com/maps/dir/?api=1&destination=${s.lat},${s.lon}`;

export default function Driver() {
  const { user } = useAuth();
  const isDriver = user.role === "driver";
  const [pick, setPick] = useState(null);
  const [busy, setBusy] = useState(null);
  const [error, setError] = useState(null);
  const plan = useApi(() => api.routes(), []);
  const date = plan.data?.forecast_date;
  const events = useApi(() => (date ? api.collections(date) : Promise.resolve([])), [date]);

  // Drivers with an assigned truck see only that truck; others (staff, or new crew
  // accounts without a truck yet) choose one.
  const fixedTruck = isDriver && user.truck_id ? user.truck_id : null;
  const truckId = fixedTruck || pick || plan.data?.trucks[0]?.truck_id;
  const truck = plan.data?.trucks.find((t) => t.truck_id === truckId);
  const eventFor = useMemo(() => Object.fromEntries((events.data || []).map((e) => [e.bin_id, e])), [events.data]);

  const stops = (truck?.stops || []).map((s) => ({ ...s, collected: Boolean(eventFor[s.bin_id]) }));
  const done = stops.filter((s) => s.collected).length;
  const next = stops.find((s) => !s.collected);
  const color = TRUCK_COLORS[(truckId || 1) - 1];

  const act = async (stop, undo) => {
    setBusy(stop.bin_id);
    setError(null);
    try {
      if (undo) await api.undoCollect(eventFor[stop.bin_id].id);
      else await api.collect({ bin_id: stop.bin_id, date, truck_id: truckId });
      events.reload();
    } catch (e) {
      setError(e.message);
    } finally {
      setBusy(null);
    }
  };

  return (
    <div className="page">
      <PageHeader
        description={
          date
            ? `Stops for ${new Date(`${date}T00:00:00`).toDateString()}, in driving order. Tap a stop when the bin is emptied.`
            : "Loading today's route…"
        }
      >
        {!fixedTruck && plan.data && (
          <div className="segmented" role="group" aria-label="Truck">
            {plan.data.trucks.map((t) => (
              <button key={t.truck_id} className={t.truck_id === truckId ? "active" : ""} onClick={() => setPick(t.truck_id)}>
                Truck {t.truck_id}
              </button>
            ))}
          </div>
        )}
      </PageHeader>
      {error && <div className="banner error">{error}</div>}

      <Async result={plan} height={200}>
        {(p) =>
          !truck ? (
            <Card>
              <div className="empty">
                <Truck size={22} aria-hidden />
                <div>
                  No route for Truck {truckId ?? "—"} on {fmt.date(p.forecast_date)}. The planner sent {p.trucks.length} truck
                  {p.trucks.length === 1 ? "" : "s"} out.
                </div>
              </div>
            </Card>
          ) : (
            <>
              <div className="stat-grid four">
                <StatCard label="Progress" value={`${done} / ${stops.length}`} hint={`${stops.length - done} stops left`} />
                <StatCard label="Distance" value={`${truck.distance_km} km`} hint={`About ${Math.round(truck.duration_min / 6) / 10} h incl. stops`} />
                <StatCard label="Expected load" value={fmt.kg(truck.load_kg)} hint={`${truck.trips} trip${truck.trips > 1 ? "s" : ""} · ${truck.utilisation_pct}% of capacity`} />
                <StatCard label="Depot" value={truck.depot.split(" ")[0]} hint={truck.depot} />
              </div>
              <div className="driver-progress" aria-label={`${done} of ${stops.length} stops done`}>
                <div style={{ width: `${stops.length ? (100 * done) / stops.length : 0}%` }} />
              </div>
              <div className="grid-1-1">
                <Card title={`Truck ${truck.truck_id} stops`} subtitle={next ? `Next: ${next.bin_id} · ${next.zone_name}` : "All stops done"} bodyClass="flush">
                  <ol className="stop-list">
                    {stops.map((s) => (
                      <li key={s.bin_id} className={`stop-row ${s.collected ? "done" : ""} ${next?.bin_id === s.bin_id ? "next" : ""}`}>
                        <span className="stop-num">{s.collected ? <CheckCircle2 size={16} aria-label="Collected" /> : s.order}</span>
                        <div>
                          <div className="strong">
                            {s.bin_id}
                            {s.trip > 1 && <span className="muted tiny"> · trip {s.trip}</span>}
                          </div>
                          <div className="muted small">
                            {s.zone_name} · {s.predicted_fill_pct.toFixed(0)}% full · ~{Math.round(s.load_kg)} kg
                            {s.collected && eventFor[s.bin_id]?.user_name ? ` · by ${eventFor[s.bin_id].user_name}` : ""}
                          </div>
                        </div>
                        <div className="stop-actions">
                          {!s.collected && (
                            <a className="icon-btn" href={mapsLink(s)} target="_blank" rel="noreferrer" aria-label={`Directions to ${s.bin_id}`}>
                              <Navigation size={15} aria-hidden />
                            </a>
                          )}
                          {s.collected ? (
                            <button className="btn btn-ghost small" onClick={() => act(s, true)} disabled={busy === s.bin_id}>
                              <RotateCcw size={13} aria-hidden /> Undo
                            </button>
                          ) : (
                            <button className="btn btn-lg" onClick={() => act(s, false)} disabled={busy === s.bin_id}>
                              {busy === s.bin_id ? "Saving…" : "Collected"}
                            </button>
                          )}
                        </div>
                      </li>
                    ))}
                  </ol>
                </Card>
                <Card title="Route map">
                  <BinMap
                    bins={stops.map((s) => ({
                      ...s, waste_type: "", capacity_kg: Math.round(s.load_kg), predicted_fill_pct: s.predicted_fill_pct,
                      routeColor: s.collected ? INK.muted : color, truckId: truck.truck_id, stopOrder: s.order,
                    }))}
                    valueKey="predicted_fill_pct"
                    routes={[{ ...truck, color }]}
                    depots={p.depots.filter((d) => d.name === truck.depot)}
                    selectedId={next?.bin_id}
                    height={560}
                  />
                </Card>
              </div>
            </>
          )
        }
      </Async>
    </div>
  );
}
