import { expect, test } from "@playwright/test";
import {
  emptyTrainingForm,
  sampleTrainingForm,
  stubApi,
  warmupOnlyTrainingForm,
} from "./fixtures";

test("страница формы рисует график ATL CTL TSB", async ({ page }) => {
  await stubApi(page, { trainingForm: sampleTrainingForm });
  await page.goto("/training");

  await expect(page.getByTestId("training-form-chart")).toBeVisible();
  await expect(page.getByTestId("training-form-chart")).toHaveAttribute("data-points", "3");
  await expect(page.getByTestId("training-form-empty")).toHaveCount(0);
});

test("warmup-only ряд показывает график, а не пустое состояние", async ({ page }) => {
  await stubApi(page, { trainingForm: warmupOnlyTrainingForm });
  await page.goto("/training");

  await expect(page.getByTestId("training-form-chart")).toBeVisible();
  await expect(page.getByTestId("training-form-empty")).toHaveCount(0);
});

test("полностью нулевой ряд показывает пустое состояние", async ({ page }) => {
  await stubApi(page, { trainingForm: emptyTrainingForm });
  await page.goto("/training");

  await expect(page.getByTestId("training-form-empty")).toBeVisible();
  await expect(page.getByTestId("training-form-chart")).toHaveCount(0);
});

test("ошибка загрузки формы не маскируется под пустое состояние", async ({ page }) => {
  await stubApi(page, { trainingFormStatus: 500 });
  await page.goto("/training");

  await expect(page.getByTestId("training-form-error")).toBeVisible();
  await expect(page.getByTestId("training-form-empty")).toHaveCount(0);
});
