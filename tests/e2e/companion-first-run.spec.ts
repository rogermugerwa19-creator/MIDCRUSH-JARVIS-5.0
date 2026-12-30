import { expect, test } from "@playwright/test";

test("first-run flow pairs the Windows companion, opens Notepad, and records a task", async ({ page }) => {
  const opened: string[] = [];

  await page.route("http://127.0.0.1:8765/**", async (route) => {
    const request = route.request();
    const corsHeaders = {
      "access-control-allow-origin": request.headers().origin ?? "http://127.0.0.1:3000",
      "access-control-allow-methods": "GET, POST",
      "access-control-allow-headers": "content-type, x-jarvis-companion-token"
    };

    if (request.method() === "OPTIONS") {
      await route.fulfill({ status: 204, headers: corsHeaders });
      return;
    }

    if (request.url().endsWith("/v1/health")) {
      await route.fulfill({
        status: 200,
        headers: corsHeaders,
        contentType: "application/json",
        body: JSON.stringify({ status: "ok", companion: "midcrush-jarvis-companion" })
      });
      return;
    }

    if (request.url().endsWith("/v1/apps") && request.method() === "GET") {
      expect(request.headers()["x-jarvis-companion-token"]).toBe("test-pairing-token");
      await route.fulfill({
        status: 200,
        headers: corsHeaders,
        contentType: "application/json",
        body: JSON.stringify({
          apps: [
            { id: "notepad", name: "Notepad", running: false },
            { id: "calculator", name: "Calculator", running: false },
            { id: "browser", name: "Default browser", running: false }
          ]
        })
      });
      return;
    }

    if (request.url().endsWith("/v1/apps/open") && request.method() === "POST") {
      expect(request.headers()["x-jarvis-companion-token"]).toBe("test-pairing-token");
      const payload = request.postDataJSON() as { appId: string };
      opened.push(payload.appId);
      await route.fulfill({
        status: 200,
        headers: corsHeaders,
        contentType: "application/json",
        body: JSON.stringify({ appId: payload.appId, status: "started" })
      });
      return;
    }

    await route.fulfill({ status: 404, headers: corsHeaders });
  });

  await page.goto("/settings");
  await expect(page.getByRole("heading", { name: "Windows companion" })).toBeVisible();
  await expect(page.getByText("Unpaired")).toBeVisible();

  await page.getByRole("textbox", { name: "Companion pairing token" }).fill("test-pairing-token");
  await page.getByRole("button", { name: "Connect" }).click();
  await expect(page.getByText("Connected")).toBeVisible();
  const localStorageValues = await page.evaluate(() => Object.values(localStorage).join("\\n"));
  expect(localStorageValues).not.toContain("test-pairing-token");

  await page.getByRole("button", { name: "Open Notepad" }).click();
  await expect(page.locator(".companion-action-message")).toContainText("Notepad was opened");
  expect(opened).toEqual(["notepad"]);

  await page.getByRole("link", { name: "Tasks" }).click();
  await expect(page.getByRole("heading", { name: "Tasks and approvals" })).toBeVisible();
  await page.getByRole("link", { name: "Settings" }).click();
  await expect(page.getByText("Connected")).toBeVisible();
  await expect(page.getByRole("textbox", { name: "Companion pairing token" })).toHaveValue("test-pairing-token");

  await page.reload();
  await expect(page.getByText("Unpaired")).toBeVisible();
  await expect(page.getByRole("textbox", { name: "Companion pairing token" })).toHaveValue("");

  await page.getByRole("textbox", { name: "Companion pairing token" }).fill("test-pairing-token");
  await page.getByRole("button", { name: "Connect" }).click();
  await expect(page.getByText("Connected")).toBeVisible();
  await page.getByRole("button", { name: "Disconnect" }).click();
  await expect(page.getByText("Unpaired")).toBeVisible();
  await expect(page.getByRole("textbox", { name: "Companion pairing token" })).toHaveValue("");

  await page.goto("/tasks");
  await expect(page.getByRole("heading", { name: "Tasks and approvals" })).toBeVisible();
  await expect(page.getByText("Open Notepad")).toBeVisible();
  await expect(page.getByText("Completed")).toBeVisible();
  await expect(page.getByRole("heading", { name: "Approval center" })).toBeVisible();
});
