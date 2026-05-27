import { useEffect, useState } from "react";
import {
  Bar,
  CartesianGrid,
  ComposedChart,
  Legend,
  Line,
  ReferenceLine,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { api, type TrainingFormPoint } from "../api";

type LoadState = "loading" | "error" | "loaded";

function isEmptySeries(points: TrainingFormPoint[]): boolean {
  return points.every((p) => p.daily_load === 0 && p.atl === 0 && p.ctl === 0 && p.tsb === 0);
}

export default function TrainingForm() {
  const [points, setPoints] = useState<TrainingFormPoint[]>([]);
  const [state, setState] = useState<LoadState>("loading");

  useEffect(() => {
    let cancelled = false;
    api
      .trainingForm(90)
      .then((r) => {
        if (cancelled) return;
        setPoints(r.points);
        setState("loaded");
      })
      .catch(() => {
        if (cancelled) return;
        setState("error");
      });
    return () => {
      cancelled = true;
    };
  }, []);

  if (state === "loading") {
    return (
      <div className="empty-state" data-testid="training-form-loading">
        <h2>Загрузка формы</h2>
        <p>Получаем ряд ATL / CTL / TSB.</p>
      </div>
    );
  }

  if (state === "error") {
    return (
      <div className="empty-state" data-testid="training-form-error">
        <h2>Не удалось загрузить форму</h2>
        <p>Проверьте доступность API и токен доступа.</p>
      </div>
    );
  }

  if (isEmptySeries(points)) {
    return (
      <div className="empty-state" data-testid="training-form-empty">
        <h2>Нет тренировочной нагрузки</h2>
        <p>После синхронизации активностей здесь появится график ATL / CTL / TSB.</p>
      </div>
    );
  }

  return (
    <div className="training-form">
      <h1>Форма</h1>
      <h2>ATL / CTL / TSB</h2>
      <div className="chart" data-testid="training-form-chart" data-points={points.length}>
        <ResponsiveContainer width="100%" height={320}>
          <ComposedChart data={points}>
            <CartesianGrid strokeDasharray="3 3" />
            <XAxis dataKey="date" />
            <YAxis yAxisId="load" />
            <YAxis yAxisId="form" orientation="right" />
            <Tooltip />
            <Legend />
            <ReferenceLine yAxisId="form" y={0} stroke="#94a3b8" strokeDasharray="4 4" />
            <Line
              yAxisId="load"
              type="monotone"
              dataKey="ctl"
              stroke="#10b981"
              name="Фитнес (CTL)"
              dot={false}
            />
            <Line
              yAxisId="load"
              type="monotone"
              dataKey="atl"
              stroke="#ef4444"
              name="Усталость (ATL)"
              dot={false}
            />
            <Bar yAxisId="form" dataKey="tsb" fill="#3b82f6" name="Форма (TSB)" />
          </ComposedChart>
        </ResponsiveContainer>
      </div>
    </div>
  );
}
