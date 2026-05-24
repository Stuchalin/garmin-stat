import { expect, test } from "@playwright/test";
import { analyticsWithData, recommendations } from "./fixtures";

test("SPA передаёт API_TOKEN в защищённом режиме", async ({ page }) => {
  // токен заранее сохранён в localStorage (как после ?token=... или ручного ввода)
  await page.addInitScript(() => localStorage.setItem("garmin_stat_api_token", "secret"));

  // backend требует токен: 401 без корректного Authorization, иначе данные
  await page.route("**/api/v1/**", (route) => {
    const auth = route.request().headers()["authorization"];
    if (auth !== "Bearer secret") {
      return route.fulfill({ status: 401, json: { detail: "unauthorized" } });
    }
    const url = route.request().url();
    if (url.includes("/analytics")) return route.fulfill({ json: analyticsWithData });
    if (url.includes("/recommendations")) return route.fulfill({ json: recommendations });
    if (url.includes("/sync/status"))
      return route.fulfill({ json: { last_synced_at: null, running: false, last_result: null } });
    return route.fulfill({ json: {} });
  });

  await page.goto("/");

  // дашборд загрузил данные => SPA приложил токен и прошёл авторизацию
  await expect(page.getByTestId("metric-Сон")).toContainText("82");
});
