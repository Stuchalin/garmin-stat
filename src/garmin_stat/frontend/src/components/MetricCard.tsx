import type { Metric } from "../api";

interface Props {
  title: string;
  metric: Metric | undefined;
  unit?: string;
}

export default function MetricCard({ title, metric, unit }: Props) {
  const value = metric?.value;
  return (
    <div className="metric-card" data-testid={`metric-${title}`}>
      <div className="metric-title">{title}</div>
      <div className="metric-value">
        {value == null ? "—" : `${value}${unit ?? ""}`}
      </div>
      {metric?.trend && <div className="metric-trend">тренд: {metric.trend}</div>}
      {metric?.flags?.includes("limited_data") && (
        <div className="metric-flag">мало данных</div>
      )}
      {metric?.flags?.includes("incomplete") && (
        <div className="metric-flag">неполные данные</div>
      )}
    </div>
  );
}
