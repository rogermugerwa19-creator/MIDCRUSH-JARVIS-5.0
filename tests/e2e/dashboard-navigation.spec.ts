import { expect, test } from "@playwright/test";

const destinations = [
  { label: "Overview", path: "/", heading: "Your command center" },
  { label: "Agents", path: "/agents", heading: "Agent control room" },
  { label: "Workflows", path: "/workflows", heading: "Workflow builder" },
  { label: "Connections", path: "/connections", heading: "Connections hub" },
  { label: "Tasks", path: "/tasks", heading: "Tasks" },
  { label: "History", path: "/history", heading: "History" },
  { label: "Settings", path: "/settings", heading: "Settings" }
];

test("dashboard navigation loads all destinations and stays usable at narrow widths", async ({ page }) => {
  for (const destination of destinations) {
    await page.goto(destination.path);
    await expect(page.getByRole("navigation", { name: "Primary navigation" })).toBeVisible();
    await expect(page.getByRole("heading", { name: destination.heading, level: 1 })).toBeVisible();
    const activeLink = page.getByRole("link", { name: destination.label });
    await expect(activeLink).toBeVisible();
    await expect(activeLink).toHaveAttribute("aria-current", "page");
    if (destination.path !== "/") {
      await expect(page.getByRole("link", { name: "Overview" })).not.toHaveAttribute("aria-current", "page");
    }
  }

  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto("/");
  await expect(page.getByRole("heading", { name: "Your command center", level: 1 })).toBeVisible();
  const pageWidth = await page.locator("body").evaluate((element) => element.scrollWidth);
  expect(pageWidth).toBeLessThanOrEqual(390);
});

test("dashboard navigation supports the light theme switch", async ({ page }) => {
  await page.goto("/");
  const themeSwitch = page.getByRole("checkbox", { name: "Use light theme" });
  await themeSwitch.check();
  await expect(themeSwitch).toBeChecked();
  const pageBackground = await page.evaluate(() =>
    getComputedStyle(document.documentElement).getPropertyValue("--page-bg").trim()
  );
  expect(pageBackground).toBe("#f2f5fb");
});
