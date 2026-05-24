import { useEffect, useState } from "react";
import { api, type Analytics, type Recommendation } from "../api";
import MetricCard from "../components/MetricCard";
import RecommendationsPanel from "../components/RecommendationsPanel";

export default function Dashboard() {
  const [analytics, setAnalytics] = useState<Analytics | null>(null);
  const [recs, setRecs] = useState<Recommendation[]>([]);
  const [loaded, setLoaded] = useState(false);

  useEffect(() => {
    Promise.all([api.analytics(), api.recommendations()])
      .then(([a, r]) => {
        setAnalytics(a);
        setRecs(r);
      })
      .catch(() => {})
      .finally(() => setLoaded(true));
  }, []);

  const hasData = analytics && analytics.sleep_score.value != null;

  if (loaded && !hasData) {
    return (
      <div className="empty-state" data-testid="empty-state">
        <h2>Нет данных</h2>
        <p>Запустите <code>garmin-stat sync</code> или нажмите «Синхронизировать сейчас».</p>
      </div>
    );
  }

  return (
    <div className="dashboard">
      <h1>Дашборд</h1>
      <section className="metric-grid" data-testid="metric-grid">
        <MetricCard title="Сон" metric={analytics?.sleep_score} />
        <MetricCard title="Восстановление" metric={analytics?.recovery} />
        <MetricCard title="Нагрузка" metric={analytics?.training_load} />
      </section>
      <h2>Рекомендации</h2>
      <RecommendationsPanel recommendations={recs} limit={3} />
    </div>
  );
}
