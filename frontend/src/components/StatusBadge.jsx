import { AlertOctagon, AlertTriangle, CheckCircle2, CircleDot } from "lucide-react";
import { STATUS } from "../charts/palette";

const ICONS = { normal: CheckCircle2, moderate: CircleDot, high: AlertTriangle, critical: AlertOctagon };

// Status is never colour alone: every badge carries an icon and a label.
export default function StatusBadge({ status }) {
  const s = STATUS[status] || STATUS.normal;
  const Icon = ICONS[status] || CircleDot;
  return (
    <span className={`badge status-${status}`}>
      <Icon size={13} strokeWidth={2.4} color={s.color} aria-hidden />
      {s.label}
    </span>
  );
}

const ACTION_TONE = {
  "Collect today": "critical",
  "Collect within 24h": "high",
  Monitor: "moderate",
  "No action": "normal",
};

export function ActionBadge({ action }) {
  const tone = ACTION_TONE[action] || "normal";
  return <span className={`pill pill-${tone}`}>{action}</span>;
}
