import { useState } from "react";
import type { Recommendation } from "../api";

const SEVERITY_CLASS: Record<string, string> = {
  alert: "sev-alert",
  warning: "sev-warning",
  info: "sev-info",
};

function Card({ rec }: { rec: Recommendation }) {
  const [open, setOpen] = useState(false);
  return (
    <div
      className={`rec-card ${SEVERITY_CLASS[rec.severity] ?? ""}`}
      data-testid="rec-card"
      onClick={() => setOpen((v) => !v)}
    >
      <div className="rec-title">{rec.title}</div>
      {open && (
        <div className="rec-detail" data-testid="rec-detail">
          <p>{rec.description}</p>
          <pre>{JSON.stringify(rec.metrics, null, 2)}</pre>
        </div>
      )}
    </div>
  );
}

export default function RecommendationsPanel({
  recommendations,
  limit,
}: {
  recommendations: Recommendation[];
  limit?: number;
}) {
  const items = limit ? recommendations.slice(0, limit) : recommendations;
  if (items.length === 0) {
    return <div className="empty" data-testid="recs-empty">Нет рекомендаций</div>;
  }
  return (
    <div className="recs-panel" data-testid="recs-panel">
      {items.map((r) => (
        <Card key={r.id} rec={r} />
      ))}
    </div>
  );
}
