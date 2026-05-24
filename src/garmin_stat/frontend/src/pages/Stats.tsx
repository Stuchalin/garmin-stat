import { useEffect, useState } from "react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { api, type ActivityItem } from "../api";

interface WeekBucket {
  week: string;
  distance_km: number;
  duration_min: number;
  calories: number;
}

function toWeekly(items: ActivityItem[]): WeekBucket[] {
  const buckets = new Map<string, WeekBucket>();
  for (const a of items) {
    if (!a.start_time) continue;
    const d = new Date(a.start_time);
    const onejan = new Date(d.getFullYear(), 0, 1);
    const week = `${d.getFullYear()}-W${Math.ceil(
      ((d.getTime() - onejan.getTime()) / 86400000 + onejan.getDay() + 1) / 7,
    )}`;
    const b = buckets.get(week) ?? { week, distance_km: 0, duration_min: 0, calories: 0 };
    b.distance_km += (a.distance_m ?? 0) / 1000;
    b.duration_min += (a.duration_s ?? 0) / 60;
    b.calories += a.calories ?? 0;
    buckets.set(week, b);
  }
  return [...buckets.values()].sort((x, y) => x.week.localeCompare(y.week));
}

export default function Stats() {
  const [items, setItems] = useState<ActivityItem[]>([]);
  const [chartItems, setChartItems] = useState<ActivityItem[]>([]);
  const [page, setPage] = useState(1);
  const [total, setTotal] = useState(0);

  // Таблица — постранично; графики строятся по полному окну (30 дней), а не по странице.
  useEffect(() => {
    api.activities(page).then((r) => {
      setItems(r.items);
      setTotal(r.total);
    });
  }, [page]);

  useEffect(() => {
    api.recentActivities(30).then((r) => setChartItems(r.items));
  }, []);

  const weekly = toWeekly(chartItems);
  const pages = Math.max(1, Math.ceil(total / 20));

  return (
    <div className="stats">
      <h1>Статистика активности</h1>

      <h2>Недельный объём</h2>
      <div className="chart" data-testid="weekly-volume-chart" data-points={weekly.length}>
        <ResponsiveContainer width="100%" height={250}>
          <BarChart data={weekly}>
            <CartesianGrid strokeDasharray="3 3" />
            <XAxis dataKey="week" />
            <YAxis />
            <Tooltip />
            <Bar dataKey="distance_km" fill="#3b82f6" name="км" />
          </BarChart>
        </ResponsiveContainer>
      </div>

      <h2>Пульс (средний по активностям)</h2>
      <div className="chart" data-testid="hr-trend-chart">
        <ResponsiveContainer width="100%" height={250}>
          <LineChart data={chartItems.filter((i) => i.avg_hr != null)}>
            <CartesianGrid strokeDasharray="3 3" />
            <XAxis dataKey="start_time" />
            <YAxis />
            <Tooltip />
            <Line dataKey="avg_hr" stroke="#ef4444" name="ср. пульс" />
          </LineChart>
        </ResponsiveContainer>
      </div>

      <h2>Активности</h2>
      <table className="activity-table" data-testid="activity-table">
        <thead>
          <tr>
            <th>Дата</th>
            <th>Тип</th>
            <th>Дистанция, км</th>
            <th>Длит., мин</th>
            <th>Ср. пульс</th>
          </tr>
        </thead>
        <tbody>
          {items.map((a) => (
            <tr key={a.id}>
              <td>{a.start_time ? new Date(a.start_time).toLocaleDateString() : "—"}</td>
              <td>{a.activity_type ?? "—"}</td>
              <td>{a.distance_m != null ? (a.distance_m / 1000).toFixed(1) : "—"}</td>
              <td>{a.duration_s != null ? Math.round(a.duration_s / 60) : "—"}</td>
              <td>{a.avg_hr ?? "—"}</td>
            </tr>
          ))}
        </tbody>
      </table>

      <div className="pagination" data-testid="pagination">
        <button disabled={page <= 1} onClick={() => setPage((p) => p - 1)}>
          Назад
        </button>
        <span>
          {page} / {pages}
        </span>
        <button disabled={page >= pages} onClick={() => setPage((p) => p + 1)}>
          Вперёд
        </button>
      </div>
    </div>
  );
}
