import { expect, test } from "@playwright/test";

test("Agents overview reflects real Gemini configuration and Windows pairing state", async ({ page }) => {
  await page.goto("/agents");

  await expect(page.getByRole("heading", { name: "Agent control room", level: 1 })).toBeVisible();
  await expect(page.getByText("Gemini reasoning", { exact: true }).first()).toBeVisible();
  await expect(page.getByText("Gemini Live voice", { exact: true }).first()).toBeVisible();
  await expect(page.getByText("Windows companion", { exact: true }).first()).toBeVisible();
  await expect(page.getByText("Task orchestrator", { exact: true }).first()).toBeVisible();
  await expect(page.getByText("Needs setup").first()).toBeVisible();
  await expect(page.getByText("Not paired")).toBeVisible();
  await expect(page.getByText("Idle", { exact: true }).first()).toBeVisible();
  await expect(page.getByRole("img", { name: "Agent activity graph" })).toBeVisible();

  await page.setViewportSize({ width: 390, height: 844 });
  const width = await page.locator("body").evaluate((node) => node.scrollWidth);
  expect(width).toBeLessThanOrEqual(390);
});
