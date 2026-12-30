import { expect, test } from "@playwright/test";

test("workflow builder creates and persists a safe draft without enabling execution", async ({ page }) => {
  await page.goto("/workflows");
  await expect(page.getByRole("heading", { name: "Workflow builder" })).toBeVisible();

  await page.getByRole("button", { name: "Create workflow" }).click();
  await expect(page.getByText("New workflow", { exact: true }).first()).toBeVisible();

  await page.getByLabel("Workflow name").fill("Morning setup");
  await expect(page.getByDisplayValue("Morning setup")).toBeVisible();

  await page.getByLabel("Add workflow step").selectOption("request_approval");
  await page.getByRole("button", { name: "Add step" }).click();
  await expect(page.locator(".workflow-step").filter({ hasText: "Request approval" })).toBeVisible();

  await page.getByLabel("Add workflow step").selectOption("open_supported_app");
  await page.getByLabel("Supported app").selectOption("notepad");
  await page.getByRole("button", { name: "Add step" }).click();
  await expect(page.locator(".workflow-step").filter({ hasText: "Open Notepad" })).toBeVisible();

  await expect(page.getByText("Draft · not executable")).toBeVisible();
  await expect(page.getByRole("button", { name: "Run workflow" })).toBeDisabled();

  await page.getByRole("link", { name: "Tasks" }).click();
  await page.getByRole("link", { name: "Workflows" }).click();
  await expect(page.getByText("Morning setup", { exact: true })).toBeVisible();

  await page.reload();
  await expect(page.getByText("Morning setup", { exact: true })).toBeVisible();
});
