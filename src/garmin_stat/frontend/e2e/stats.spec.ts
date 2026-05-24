import { expect, test } from "@playwright/test";
import { recentAcrossWeeks, sampleActivities, stubApi } from "./fixtures";

test("страница статистики рисует графики и таблицу с пагинацией", async ({ page }) => {
  await stubApi(page, { activities: sampleActivities });
  await page.goto("/stats");

  await expect(page.getByTestId("weekly-volume-chart")).toBeVisible();
  await expect(page.getByTestId("hr-trend-chart")).toBeVisible();

  // таблица показывает 20 строк на первой странице (всего 25)
  const rows = page.locator('[data-testid="activity-table"] tbody tr');
  await expect(rows).toHaveCount(20);

  // пагинация: переход на 2-ю страницу -> 5 строк
  await page.getByTestId("pagination").getByText("Вперёд").click();
  await expect(rows).toHaveCount(5);
});

test("графики строятся по полному recent-датасету, а не по странице таблицы", async ({ page }) => {
  // Таблица (page 1) — 20 активностей в ОДНОЙ неделе; recent — 4 активности в 4 РАЗНЫХ неделях.
  // Если бы график строился по странице таблицы, недель было бы 1; по recent — 4.
  const tablePage = Array.from({ length: 20 }, (_, i) => ({
    id: i + 1,
    activity_type: "running",
    start_time: `2026-05-${String(4 + (i % 3)).padStart(2, "0")}T07:00:00`, // 4-6 мая, одна неделя
    duration_s: 3600,
    distance_m: 10000,
    avg_hr: 150,
    calories: 600,
  }));
  await stubApi(page, { activities: tablePage, recent: recentAcrossWeeks });
  await page.goto("/stats");

  const chart = page.getByTestId("weekly-volume-chart");
  await expect(chart).toBeVisible();
  // 4 недели из recent, а не 1 из страницы таблицы
  await expect(chart).toHaveAttribute("data-points", "4");
});
