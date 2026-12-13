import { useEffect, useState } from "react";
import { BellRing, Crosshair, RefreshCw, Sigma, Target } from "lucide-react";
import { useAuth } from "../hooks/useAuth";
import Card from "../components/Card";
import PageHeader from "../components/PageHeader";
import StatCard from "../components/StatCard";
import { Async } from "../components/States";
import {
  ActualVsPredicted,
  CalibrationChart,
  DailyTotalChart,
  DriftChart,
  HorizonChart,
  FeatureImportanceChart,
  ModelComparisonChart,
  ResidualHistogram,
} from "../charts/ModelCharts";
import { fmt } from "../charts/palette";
import { useApi } from "../hooks/useApi";
import { api } from "../services/api";

const PIPELINE = [
  ["Data", "One year of daily readings from 120 smart bins in 8 zones, with weather, holidays and local events."],
  ["Cleaning", "Drop duplicate transmissions, remove sensor spikes (>3.5× the bin's rolling median), interpolate gaps."],
  ["Features", "Lags (1, 2, 7, 14 days), rolling means and spread, same-weekday average, calendar, weather, bin and zone attributes."],
  ["Validation", "Time-based split: the last 60 days are held out, so the model is always tested on the future."],
  ["Selection", "Ridge, random forest and gradient boosting compared with naive baselines; lowest test MAE wins."],
  ["Horizons", "A separate model for each of 1–7 days ahead, plus 10th/90th-percentile models for an 80% range, widened on a validation window so it really holds 80%."],
  ["Risk", "Overflow chance comes from the range and the bin's free space; a calibration method is chosen on validation data."],
];

function ModelOps({ onRetrained }) {
  const { user } = useAuth();
  const drift = useApi(() => api.drift(), []);
  const [job, setJob] = useState(null);
  const [error, setError] = useState(null);

  useEffect(() => {
    api.retrainStatus().then(setJob).catch(() => {});
  }, []);
  useEffect(() => {
    if (job?.state !== "running") return undefined;
    const id = setInterval(async () => {
      const s = await api.retrainStatus();
      setJob(s);
      if (s.state === "done") {
        onRetrained();
        drift.reload();
      }
    }, 3000);
    return () => clearInterval(id);
  }, [job?.state, onRetrained, drift]);

  const start = async () => {
    setError(null);
    try {
      setJob(await api.retrain("db"));
    } catch (e) {
      setError(e.message);
    }
  };

  const tone = { healthy: "pill-normal", watch: "pill-moderate", drifting: "pill-critical", no_new_data: "" };
  return (
    <div className="grid-2">
      <Card title="Drift check" subtitle="Next-day error on data that arrived after training, against the test-period error">
        <Async result={drift} height={200}>
          {(d) => (
            <>
              <div className="badge-row mb">
                <span className={`pill ${tone[d.status]}`}>{d.status.replace(/_/g, " ")}</span>
                <span className="muted small">
                  Trained on data to {fmt.date(d.trained_until)} · test MAE {d.baseline_mae_kg.toFixed(1)} kg
                  {d.recent_mae_kg != null && ` · recent ${d.recent_mae_kg.toFixed(1)} kg over ${d.days_evaluated} days`}
                </span>
              </div>
              <p className="muted small" style={{ margin: "0 0 8px" }}>
                {d.message}
              </p>
              {d.daily.length > 0 && <DriftChart data={d.daily} baseline={d.baseline_mae_kg} />}
            </>
          )}
        </Async>
      </Card>
      <Card
        title="Retraining"
        subtitle={job?.schedule_hours ? `Runs automatically every ${job.schedule_hours} h` : "On demand (set RETRAIN_EVERY_HOURS to schedule it)"}
        actions={
          user.role === "admin" && (
            <button className="btn small" onClick={start} disabled={job?.state === "running"}>
              <RefreshCw size={13} className={job?.state === "running" ? "spin" : ""} aria-hidden />
              {job?.state === "running" ? "Retraining…" : "Retrain now"}
            </button>
          )
        }
      >
        {error && <div className="banner error mb">{error}</div>}
        {!job || job.state === "idle" ? (
          <p className="muted small">
            Retraining reads every reading in the database (including new sensor data), re-selects the model and replaces it
            when done, in about 4 minutes. The current model keeps serving until then.
          </p>
        ) : (
          <>
            <div className="badge-row mb">
              <span className={`pill ${job.state === "done" ? "pill-normal" : job.state === "failed" ? "pill-critical" : "pill-moderate"}`}>
                {job.state}
              </span>
              <span className="muted small">
                Started {job.started_at ? new Date(job.started_at).toLocaleTimeString() : "—"} ({job.trigger})
                {job.result && ` · new test MAE ${job.result.mae.toFixed(2)} kg`}
              </span>
            </div>
            {job.error && <div className="banner error mb">{job.error}</div>}
            <div className="retrain-log">{job.log.join("\n") || "Starting…"}</div>
          </>
        )}
      </Card>
    </div>
  );
}

export default function ModelInsights() {
  const metrics = useApi(() => api.modelMetrics(), []);
  const evaluation = useApi(() => api.evaluation(), []);

  return (
    <div className="page">
      <PageHeader title="Model insights" description="How the daily waste forecast is built, and how well it does on data it has never seen." />

      <Async result={metrics} height={110}>
        {(m) => (
          <>
            <div className="stat-grid four">
              <StatCard
                label="Mean absolute error"
                value={`${m.test_metrics.mae.toFixed(1)} kg`}
                icon={Crosshair}
                hint={`per bin per day · baseline ${m.model_comparison.naive_last_week.mae.toFixed(1)} kg`}
              />
              <StatCard label="R²" value={m.test_metrics.r2.toFixed(3)} icon={Sigma} hint={`RMSE ${m.test_metrics.rmse.toFixed(1)} kg`} />
              <StatCard label="Weighted MAPE" value={`${m.test_metrics.wmape}%`} icon={Target} hint="Total error / total waste" />
              <StatCard
                label="Overflow alerts"
                value={`${Math.round(m.overflow_alerts.recall * 100)}% caught`}
                icon={BellRing}
                hint={`${Math.round(m.overflow_alerts.precision * 100)}% of alerts were real overflows`}
              />
            </div>
            <p className="muted small">
              Selected model: <b>{m.selected_model.replace(/_/g, " ")}</b> · trained {new Date(m.trained_at).toLocaleString()} ·{" "}
              {m.train_rows.toLocaleString()} training rows · tested on {m.test_rows.toLocaleString()} bin-days from{" "}
              {fmt.date(m.test_start_date)}
            </p>
          </>
        )}
      </Async>

      <div className="grid-2">
        <Card title="Accuracy by days ahead" subtitle="Mean absolute error on the held-out period; hover for how often the 80% range held">
          <Async result={metrics} height={240}>
            {(m) => <HorizonChart data={m.horizon_metrics} />}
          </Async>
        </Card>
        <Card title="Is the overflow risk honest?" subtitle="When the model says X%, how often did bins really overflow? Points on the dashed line are perfectly calibrated.">
          <Async result={metrics} height={280}>
            {(m) => (
              <>
                <CalibrationChart bins={m.calibration.bins_calibrated} />
                <p className="muted tiny" style={{ margin: "6px 0 0" }}>
                  Calibration used: <b>{m.calibration.method}</b> (picked on validation data) · Brier score{" "}
                  {m.calibration.brier_calibrated} on {m.calibration.rows.toLocaleString()} test bin-days (lower is better)
                </p>
              </>
            )}
          </Async>
        </Card>
      </div>

      <ModelOps onRetrained={() => (metrics.reload(), evaluation.reload())} />

      <div className="grid-2">
        <Card title="Model comparison" subtitle="Mean absolute error on the held-out 60 days (lower is better)">
          <Async result={metrics} height={260}>
            {(m) => <ModelComparisonChart comparison={m.model_comparison} selected={m.selected_model} />}
          </Async>
        </Card>
        <Card title="What drives the forecast" subtitle="Permutation importance: how much MAE rises when a feature is shuffled">
          <Async result={metrics} height={260}>
            {(m) => <FeatureImportanceChart data={m.feature_importance} height={340} />}
          </Async>
        </Card>
      </div>

      <Card title="City total: forecast vs actual" subtitle="Sum of all bin forecasts for each test day">
        <Async result={evaluation} height={260}>
          {(e) => <DailyTotalChart data={e.daily_city_total} />}
        </Async>
      </Card>

      <div className="grid-2">
        <Card title="Actual vs predicted" subtitle="400 random bin-days from the test period; dashed line is a perfect forecast">
          <Async result={evaluation} height={320}>
            {(e) => <ActualVsPredicted data={e.scatter_sample} />}
          </Async>
        </Card>
        <Card title="Error distribution" subtitle="Actual minus predicted, all test bin-days">
          <Async result={evaluation} height={220}>
            {(e) => <ResidualHistogram data={e.residual_histogram} height={300} />}
          </Async>
        </Card>
      </div>

      <div className="grid-2">
        <Card title="Accuracy by zone type" bodyClass="flush">
          <Async result={evaluation} height={200}>
            {(e) => (
              <table className="table">
                <thead>
                  <tr>
                    <th>Zone type</th>
                    <th className="num">MAE</th>
                    <th className="num">wMAPE</th>
                    <th className="num">R²</th>
                    <th className="num">Bin-days</th>
                  </tr>
                </thead>
                <tbody>
                  {Object.entries(e.by_zone_type).map(([k, v]) => (
                    <tr key={k}>
                      <td>{fmt.title(k)}</td>
                      <td className="num">{v.mae.toFixed(1)} kg</td>
                      <td className="num">{v.wmape}%</td>
                      <td className="num">{v.r2.toFixed(3)}</td>
                      <td className="num">{v.rows.toLocaleString()}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            )}
          </Async>
        </Card>
        <Card title="How the model is built">
          <ol className="pipeline">
            {PIPELINE.map(([name, text]) => (
              <li key={name}>
                <strong>{name}</strong>
                <span>{text}</span>
              </li>
            ))}
          </ol>
        </Card>
      </div>
    </div>
  );
}
