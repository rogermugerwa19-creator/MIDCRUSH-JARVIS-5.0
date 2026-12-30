import { expect, test } from "@playwright/test";

test("Gemini asks for confirmation before opening a paired Windows app", async ({ page }) => {
  const companionActions: string[] = [];
  const apiBodies: Array<Record<string, unknown>> = [];

  await page.route("http://127.0.0.1:8765/**", async (route) => {
    const request = route.request();
    const cors = {
      "access-control-allow-origin": request.headers().origin ?? "http://127.0.0.1:3000",
      "access-control-allow-methods": "GET, POST",
      "access-control-allow-headers": "content-type, x-jarvis-companion-token"
    };

    if (request.method() === "OPTIONS") {
      await route.fulfill({ status: 204, headers: cors });
      return;
    }

    if (request.url().endsWith("/v1/health")) {
      await route.fulfill({
        status: 200,
        headers: cors,
        contentType: "application/json",
        body: JSON.stringify({ status: "ok", companion: "midcrush-jarvis-companion" })
      });
      return;
    }

    if (request.url().endsWith("/v1/apps") && request.method() === "GET") {
      expect(request.headers()["x-jarvis-companion-token"]).toBe("browser-session-token");
      await route.fulfill({
        status: 200,
        headers: cors,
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
      expect(request.headers()["x-jarvis-companion-token"]).toBe("browser-session-token");
      const body = request.postDataJSON() as { appId: string };
      companionActions.push(body.appId);
      await route.fulfill({
        status: 200,
        headers: cors,
        contentType: "application/json",
        body: JSON.stringify({ appId: body.appId, status: "started" })
      });
      return;
    }

    await route.fulfill({ status: 404, headers: cors });
  });

  await page.route("**/api/chat", async (route) => {
    const body = route.request().postDataJSON() as Record<string, unknown>;
    apiBodies.push(body);
    expect(body).not.toHaveProperty("companionToken");
    expect(JSON.stringify(body)).not.toContain("browser-session-token");

    if ("message" in body) {
      await route.fulfill({
        status: 200,
        contentType: "application/json",
        body: JSON.stringify({
          text: "",
          interactionId: "interaction_pending_123",
          pendingActions: [{
            callId: "call_open_notepad_123",
            name: "open_supported_app",
            arguments: { appId: "notepad" }
          }]
        })
      });
      return;
    }

    await route.fulfill({
      status: 200,
      contentType: "application/json",
      body: JSON.stringify({
        text: "Notepad is now open.",
        interactionId: "interaction_final_123"
      })
    });
  });

  await page.goto("/settings");
  await expect(page.getByRole("heading", { name: "Windows companion" })).toBeVisible();
  await page.getByRole("textbox", { name: "Companion pairing token" }).fill("browser-session-token");
  await page.getByRole("button", { name: "Connect" }).click();
  await expect(page.getByText("Connected")).toBeVisible();

  await page.getByRole("link", { name: "Overview" }).click();
  await page.getByLabel("Message JARVIS").fill("Please open Notepad.");
  await page.getByRole("button", { name: "Send" }).click();

  const confirmButton = page.getByRole("button", { name: "Confirm & open Notepad" });
  await expect(confirmButton).toBeVisible();
  expect(companionActions).toEqual([]);

  await confirmButton.click();
  await expect(page.getByText("Notepad is now open.")).toBeVisible();
  expect(companionActions).toEqual(["notepad"]);
  expect(apiBodies).toHaveLength(2);
  expect(apiBodies[1]).toMatchObject({
    previousInteractionId: "interaction_pending_123",
    functionResults: [{
      name: "open_supported_app",
      callId: "call_open_notepad_123",
      result: "Notepad was opened successfully."
    }]
  });

  await page.getByRole("link", { name: "Tasks" }).click();
  await expect(page.getByText("Please open Notepad.")).toBeVisible();
  await expect(page.getByText("Completed").first()).toBeVisible();
});
