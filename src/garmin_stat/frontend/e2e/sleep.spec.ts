import { expect, test } from "@playwright/test";
import { sampleSleep, stubApi } from "./fixtures";

test("страница сна рисует все три графика", async ({ page }) => {
  await stubApi(page, { sleep: sampleSleep });
  await page.goto("/sleep");

  await expect(page.getByTestId("sleep-duration-chart")).toBeVisible();
  await expect(page.getByTestId("sleep-stages-chart")).toBeVisible();
  await expect(page.getByTestId("sleep-quality-chart")).toBeVisible();
});

test("ночи без данных и null-фазы не превращаются в нули на графиках", async ({ page }) => {
  // sampleSleep: 2 полных ночи, 1 ночь без данных (total=null), 1 ночь с длительностью но без фаз.
  await stubApi(page, { sleep: sampleSleep });
  await page.goto("/sleep");

  // Длительность: 3 ночи с total (ночь без данных исключена)
  await expect(page.getByTestId("sleep-duration-chart")).toHaveAttribute("data-points", "3");

  // Фазы: только 2 ночи с ПОЛНЫМИ фазами — ночь с deep=null НЕ добавлена как 0
  await expect(page.getByTestId("sleep-stages-chart")).toHaveAttribute("data-points", "2");

  // Качество: 2 ночи с оценкой
  await expect(page.getByTestId("sleep-quality-chart")).toHaveAttribute("data-points", "2");
});
