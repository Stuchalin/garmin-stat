export interface Metric {
  value: number | null;
  flags: string[];
  factors?: Record<string, number>;
  trend?: string;
}

export interface Analytics {
  date: string;
  sleep_score: Metric;
  training_load: Metric;
  recovery: Metric;
  trends: Record<string, { direction: string | null; confidence: number; reason: string | null }>;
}

export interface Recommendation {
  id: number;
  key: string;
  title: string;
  description: string;
  severity: "info" | "warning" | "alert";
  created_at: string;
  metrics: Record<string, unknown>;
}

export interface ActivityItem {
  id: number;
  activity_type: string | null;
  start_time: string | null;
  duration_s: number | null;
  distance_m: number | null;
  avg_hr: number | null;
  calories: number | null;
}

export interface SleepItem {
  date: string;
  total_sleep_s: number | null;
  deep_s: number | null;
  light_s: number | null;
  rem_s: number | null;
  awake_s: number | null;
  quality_score: number | null;
}

export interface SyncStatusData {
  last_synced_at: string | null;
  running: boolean;
  last_result: Record<string, unknown> | null;
}

export interface TrainingFormPoint {
  date: string;
  daily_load: number;
  atl: number;
  ctl: number;
  tsb: number;
}

export interface TrainingForm {
  days: number;
  points: TrainingFormPoint[];
}

const TOKEN_KEY = "garmin_stat_api_token";

// Токен можно передать через URL (?token=...) — он сохраняется в localStorage,
// затем удаляется из адресной строки. Нужен, когда backend запущен с API_TOKEN.
function resolveToken(): string | null {
  try {
    const url = new URL(window.location.href);
    const fromUrl = url.searchParams.get("token");
    if (fromUrl) {
      localStorage.setItem(TOKEN_KEY, fromUrl);
      url.searchParams.delete("token");
      window.history.replaceState({}, "", url.toString());
    }
    return localStorage.getItem(TOKEN_KEY);
  } catch {
    return null;
  }
}

function authHeaders(): Record<string, string> {
  const token = resolveToken();
  return token ? { Authorization: `Bearer ${token}` } : {};
}

async function request(url: string, init: RequestInit = {}): Promise<Response> {
  const merged = { ...init, headers: { ...(init.headers || {}), ...authHeaders() } };
  let res = await fetch(url, merged);
  if (res.status === 401) {
    // API защищён токеном, а он не задан/неверен — запрашиваем у пользователя и повторяем.
    const entered = window.prompt("Требуется API_TOKEN для доступа к API:");
    if (entered) {
      localStorage.setItem(TOKEN_KEY, entered);
      res = await fetch(url, {
        ...init,
        headers: { ...(init.headers || {}), Authorization: `Bearer ${entered}` },
      });
    }
  }
  return res;
}

async function getJSON<T>(url: string): Promise<T> {
  const res = await request(url);
  if (!res.ok) throw new Error(`${url}: ${res.status}`);
  return res.json() as Promise<T>;
}

export const api = {
  analytics: () => getJSON<Analytics>("/api/v1/analytics"),
  trainingForm: (days = 90) =>
    getJSON<TrainingForm>(`/api/v1/analytics/training-form?days=${days}`),
  recommendations: () => getJSON<Recommendation[]>("/api/v1/recommendations"),
  activities: (page = 1) =>
    getJSON<{ items: ActivityItem[]; page: number; page_size: number; total: number }>(
      `/api/v1/stats/activities?page=${page}`,
    ),
  recentActivities: (days = 30) =>
    getJSON<{ items: ActivityItem[]; days: number }>(
      `/api/v1/stats/activities/recent?days=${days}`,
    ),
  sleep: () => getJSON<{ items: SleepItem[] }>("/api/v1/stats/sleep"),
  syncStatus: () => getJSON<SyncStatusData>("/api/v1/sync/status"),
  triggerSync: async () => {
    const res = await request("/api/v1/sync", { method: "POST" });
    return res.json();
  },
};
