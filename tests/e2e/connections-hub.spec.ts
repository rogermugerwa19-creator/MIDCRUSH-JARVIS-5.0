import { expect, test } from "@playwright/test";

test("connections hub distinguishes configured core services from planned providers", async ({ page }) => {
  await page.goto("/connections");

  await expect(page.getByRole("heading", { name: "Connections hub", level: 1 })).toBeVisible();
  await expect(page.getByText("Gemini text", { exact: true })).toBeVisible();
  await expect(page.getByText("Gemini Live voice", { exact: true })).toBeVisible();
  await expect(page.getByText("Windows companion", { exact: true })).toBeVisible();
  await expect(page.getByText("Planned integrations", { exact: true })).toBeVisible();
  await expect(page.getByText("Notion", { exact: true })).toBeVisible();
  await expect(page.getByText("Slack", { exact: true })).toBeVisible();
  await expect(page.getByText("Planned").first()).toBeVisible();

  await page.setViewportSize({ width: 390, height: 844 });
  const width = await page.locator("body").evaluate((node) => node.scrollWidth);
  expect(width).toBeLessThanOrEqual(390);
});
