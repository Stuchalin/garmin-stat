import { expect, test } from "@playwright/test";
import { stubApi } from "./fixtures";

test.use({ viewport: { width: 375, height: 800 } });

test("на 375px нет горизонтальной прокрутки и метрики идут вертикально", async ({ page }) => {
  await stubApi(page);
  await page.goto("/");

  await expect(page.getByTestId("metric-grid")).toBeVisible();

  // нет горизонтальной прокрутки
  const hasHScroll = await page.evaluate(
    () => document.documentElement.scrollWidth > document.documentElement.clientWidth + 1,
  );
  expect(hasHScroll).toBe(false);

  // карточки уложены в один столбец (одинаковый left)
  const lefts = await page
    .getByTestId(/^metric-/)
    .evaluateAll((els) => els.map((e) => Math.round(e.getBoundingClientRect().left)));
  expect(new Set(lefts).size).toBe(1);
});
