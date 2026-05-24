import { useEffect, useState } from "react";
import {
  Area,
  AreaChart,
  CartesianGrid,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { api, type SleepItem } from "../api";

export default function Sleep() {
  const [items, setItems] = useState<SleepItem[]>([]);

  useEffect(() => {
    api.sleep().then((r) => setItems(r.items));
  }, []);

  // Дни без данных сна исключаем из графиков, а не показываем как 0 часов.
  const durationData = items
    .filter((s) => s.total_sleep_s != null)
    .map((s) => ({ date: s.date, hours: +((s.total_sleep_s as number) / 3600).toFixed(2) }));

  // В стековую диаграмму фаз попадают только записи с ПОЛНЫМИ фазами —
  // отсутствующая фаза не превращается в 0.
  const stageData = items
    .filter(
      (s) => s.deep_s != null && s.light_s != null && s.rem_s != null && s.awake_s != null,
    )
    .map((s) => ({
      date: s.date,
      deep: (s.deep_s as number) / 3600,
      light: (s.light_s as number) / 3600,
      rem: (s.rem_s as number) / 3600,
      awake: (s.awake_s as number) / 3600,
    }));

  const qualityData = items
    .filter((s) => s.quality_score != null)
    .map((s) => ({ date: s.date, quality: s.quality_score }));

  return (
    <div className="sleep">
      <h1>Сон</h1>

      <h2>Длительность сна (часы)</h2>
      <div className="chart" data-testid="sleep-duration-chart" data-points={durationData.length}>
        <ResponsiveContainer width="100%" height={250}>
          <LineChart data={durationData}>
            <CartesianGrid strokeDasharray="3 3" />
            <XAxis dataKey="date" />
            <YAxis />
            <Tooltip />
            <Line dataKey="hours" stroke="#6366f1" name="часы" />
          </LineChart>
        </ResponsiveContainer>
      </div>

      <h2>Фазы сна</h2>
      <div className="chart" data-testid="sleep-stages-chart" data-points={stageData.length}>
        <ResponsiveContainer width="100%" height={250}>
          <AreaChart data={stageData}>
            <CartesianGrid strokeDasharray="3 3" />
            <XAxis dataKey="date" />
            <YAxis />
            <Tooltip />
            <Area dataKey="deep" stackId="1" stroke="#1e3a8a" fill="#1e3a8a" name="глубокий" />
            <Area dataKey="rem" stackId="1" stroke="#7c3aed" fill="#7c3aed" name="REM" />
            <Area dataKey="light" stackId="1" stroke="#60a5fa" fill="#60a5fa" name="лёгкий" />
            <Area dataKey="awake" stackId="1" stroke="#f59e0b" fill="#f59e0b" name="бодрств." />
          </AreaChart>
        </ResponsiveContainer>
      </div>

      <h2>Оценка качества сна</h2>
      <div className="chart" data-testid="sleep-quality-chart" data-points={qualityData.length}>
        <ResponsiveContainer width="100%" height={250}>
          <LineChart data={qualityData}>
            <CartesianGrid strokeDasharray="3 3" />
            <XAxis dataKey="date" />
            <YAxis domain={[0, 100]} />
            <Tooltip />
            <Line dataKey="quality" stroke="#10b981" name="оценка" />
          </LineChart>
        </ResponsiveContainer>
      </div>
    </div>
  );
}
