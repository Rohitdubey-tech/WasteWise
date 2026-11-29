import { AlertCircle, Loader2 } from "lucide-react";

export function Loading({ label = "Loading…", height = 160 }) {
  return (
    <div className="state" style={{ minHeight: height }}>
      <Loader2 className="spin" size={20} aria-hidden />
      <span>{label}</span>
    </div>
  );
}

export function ErrorState({ error, onRetry, height = 160 }) {
  return (
    <div className="state error" style={{ minHeight: height }}>
      <AlertCircle size={20} aria-hidden />
      <div>
        <strong>Couldn't load this data.</strong>
        <div className="muted small">{error?.message || String(error)}</div>
        {onRetry && (
          <button className="btn btn-ghost small" onClick={onRetry}>
            Try again
          </button>
        )}
      </div>
    </div>
  );
}

/** Render children(data) once loaded, or a loading / error state. */
export function Async({ result, height, children }) {
  if (result.loading && !result.data) return <Loading height={height} />;
  if (result.error) return <ErrorState error={result.error} onRetry={result.reload} height={height} />;
  return children(result.data);
}
