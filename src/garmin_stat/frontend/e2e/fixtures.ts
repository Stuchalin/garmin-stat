import type { Page } from "@playwright/test";

export const analyticsWithData = {
  date: "2026-05-24",
  sleep_score: { value: 82, flags: [], factors: {} },
  recovery: { value: 67, flags: [], factors: { sleep: 82 } },
  training_load: { value: 180, flags: [], factors: {}, trend: "stable" },
  trends: {
    sleep_duration: { direction: "stable", confidence: 0.4, reason: null },
    resting_hr: { direction: "decreasing", confidence: 0.3, reason: null },
    activity_volume: { direction: "increasing", confidence: 0.2, reason: null },
  },
};

export const emptyAnalytics = {
  date: "2026-05-24",
  sleep_score: { value: null, flags: ["incomplete"], factors: {} },
  recovery: { value: null, flags: ["incomplete"], factors: {} },
  training_load: { value: null, flags: ["incomplete"], factors: {}, trend: "stable" },
  trends: {},
};

export const recommendations = [
  {
    id: 1,
    key: "training_spike",
    title: "Обнаружен скачок тренировочной нагрузки",
    description: "Нагрузка за 7 дней превышает 120% от среднего.",
    severity: "alert",
    created_at: "2026-05-24T10:00:00",
    metrics: { training_load_7d: 220 },
  },
  {
    id: 2,
    key: "sleep_deficit",
    title: "Увеличьте длительность сна",
    description: "Средний сон 6.2 ч ниже целевых 7 ч.",
    severity: "warning",
    created_at: "2026-05-24T10:00:00",
    metrics: { avg_sleep_hours_7d: 6.2 },
  },
];

export const sampleActivities = Array.from({ length: 25 }, (_, i) => ({
  id: i + 1,
  activity_type: "running",
  start_time: `2026-05-${String((i % 28) + 1).padStart(2, "0")}T07:00:00`,
  duration_s: 3600,
  distance_m: 10000,
  avg_hr: 150,
  calories: 600,
}));

// Активности по 4 разным неделям — для проверки графиков по полному окну (recent).
export const recentAcrossWeeks = [
  { id: 101, activity_type: "running", start_time: "2026-05-04T07:00:00", duration_s: 3600, distance_m: 10000, avg_hr: 150, calories: 600 },
  { id: 102, activity_type: "running", start_time: "2026-05-11T07:00:00", duration_s: 3600, distance_m: 11000, avg_hr: 152, calories: 620 },
  { id: 103, activity_type: "running", start_time: "2026-05-18T07:00:00", duration_s: 3600, distance_m: 12000, avg_hr: 148, calories: 640 },
  { id: 104, activity_type: "running", start_time: "2026-05-25T07:00:00", duration_s: 3600, distance_m: 9000, avg_hr: 151, calories: 580 },
];

export const sampleSleep = [
  // полная запись
  { date: "2026-05-20", total_sleep_s: 27000, deep_s: 6000, light_s: 15000, rem_s: 6000, awake_s: 600, quality_score: 82 },
  // ночь без данных — устройство не носилось
  { date: "2026-05-21", total_sleep_s: null, deep_s: null, light_s: null, rem_s: null, awake_s: null, quality_score: null },
  // полная запись
  { date: "2026-05-22", total_sleep_s: 25200, deep_s: 5000, light_s: 14000, rem_s: 5200, awake_s: 500, quality_score: 78 },
  // запись с длительностью, но без разбивки по фазам (deep=null) — НЕ должна стать нулями
  { date: "2026-05-23", total_sleep_s: 24000, deep_s: null, light_s: null, rem_s: null, awake_s: null, quality_score: null },
];

export const sampleTrainingForm = {
  days: 90,
  points: [
    { date: "2026-05-22", daily_load: 0, atl: 20.4, ctl: 23.1, tsb: 2.7 },
    { date: "2026-05-23", daily_load: 180, atl: 43.2, ctl: 28.7, tsb: -14.5 },
    { date: "2026-05-24", daily_load: 0, atl: 37.0, ctl: 27.7, tsb: -9.3 },
  ],
};

export const warmupOnlyTrainingForm = {
  days: 90,
  points: [
    { date: "2026-05-22", daily_load: 0, atl: 8.1, ctl: 16.2, tsb: 8.1 },
    { date: "2026-05-23", daily_load: 0, atl: 6.9, ctl: 15.6, tsb: 8.7 },
    { date: "2026-05-24", daily_load: 0, atl: 5.9, ctl: 15.1, tsb: 9.2 },
  ],
};

export const emptyTrainingForm = {
  days: 90,
  points: [
    { date: "2026-05-22", daily_load: 0, atl: 0, ctl: 0, tsb: 0 },
    { date: "2026-05-23", daily_load: 0, atl: 0, ctl: 0, tsb: 0 },
    { date: "2026-05-24", daily_load: 0, atl: 0, ctl: 0, tsb: 0 },
  ],
};

export async function stubApi(
  page: Page,
  opts: {
    analytics?: unknown;
    recommendations?: unknown;
    sync?: unknown;
    activities?: unknown[];
    recent?: unknown[];
    sleep?: unknown[];
    trainingForm?: unknown;
    trainingFormStatus?: number;
  } = {},
) {
  const analytics = opts.analytics ?? analyticsWithData;
  const recs = opts.recommendations ?? recommendations;
  const sync = opts.sync ?? { last_synced_at: "2026-05-24T09:00:00", running: false, last_result: null };
  const activities = opts.activities ?? [];
  // recent (для графиков) по умолчанию совпадает с таблицей, но может задаваться отдельно
  const recent = opts.recent ?? activities;
  const sleep = opts.sleep ?? [];
  const trainingForm = opts.trainingForm ?? sampleTrainingForm;

  await page.route("**/api/v1/analytics/training-form**", (r) => {
    if (opts.trainingFormStatus) {
      return r.fulfill({ status: opts.trainingFormStatus, json: { detail: "error" } });
    }
    return r.fulfill({ json: trainingForm });
  });
  await page.route("**/api/v1/analytics", (r) => r.fulfill({ json: analytics }));
  await page.route("**/api/v1/recommendations", (r) => r.fulfill({ json: recs }));
  await page.route("**/api/v1/sync/status", (r) => r.fulfill({ json: sync }));
  await page.route("**/api/v1/sync", (r) => r.fulfill({ json: { status: "started", job_id: "x" } }));

  await page.route("**/api/v1/stats/activities/recent**", (r) =>
    r.fulfill({ json: { items: recent, days: 30 } }),
  );
  await page.route("**/api/v1/stats/activities?**", (r) => {
    const url = new URL(r.request().url());
    const pageNum = Number(url.searchParams.get("page") ?? "1");
    const start = (pageNum - 1) * 20;
    r.fulfill({
      json: {
        items: activities.slice(start, start + 20),
        total: activities.length,
        page: pageNum,
        page_size: 20,
      },
    });
  });
  await page.route("**/api/v1/stats/sleep", (r) => r.fulfill({ json: { items: sleep } }));
}
