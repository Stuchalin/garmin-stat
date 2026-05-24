import { expect, test } from "@playwright/test";
import { emptyAnalytics, stubApi } from "./fixtures";

test("дашборд показывает карточки метрик и рекомендации", async ({ page }) => {
  await stubApi(page);
  await page.goto("/");

  await expect(page.getByTestId("metric-grid")).toBeVisible();
  await expect(page.getByTestId("metric-Сон")).toContainText("82");
  await expect(page.getByTestId("metric-Восстановление")).toContainText("67");
  await expect(page.getByTestId("metric-Нагрузка")).toContainText("180");

  const cards = page.getByTestId("rec-card");
  await expect(cards.first()).toContainText("скачок тренировочной нагрузки");
});

test("пустое состояние без данных", async ({ page }) => {
  await stubApi(page, { analytics: emptyAnalytics });
  await page.goto("/");

  await expect(page.getByTestId("empty-state")).toBeVisible();
  await expect(page.getByTestId("empty-state")).toContainText("garmin-stat sync");
});

test("раскрытие карточки рекомендации показывает детали", async ({ page }) => {
  await stubApi(page);
  await page.goto("/");

  const card = page.getByTestId("rec-card").first();
  await expect(page.getByTestId("rec-detail")).toHaveCount(0);
  await card.click();
  await expect(page.getByTestId("rec-detail").first()).toBeVisible();
});

test("кнопка синхронизации показывает время и запускает синхронизацию", async ({ page }) => {
  await stubApi(page);
  await page.goto("/");

  await expect(page.getByTestId("sync-status")).toContainText("Синхронизация:");
  await page.getByTestId("sync-now").click();
  // после клика статус перезапрашивается — кнопка остаётся доступной
  await expect(page.getByTestId("sync-now")).toBeVisible();
});
