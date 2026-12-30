import { expect, test } from "@playwright/test";

test("voice waits for an explicit start and displays a clear Gemini setup error", async ({ page }) => {
  await page.addInitScript(() => {
    const browserWindow = window as typeof window & { __jarvisMediaRequests?: number };
    browserWindow.__jarvisMediaRequests = 0;

    Object.defineProperty(navigator, "mediaDevices", {
      configurable: true,
      value: {
        getUserMedia: async () => {
          browserWindow.__jarvisMediaRequests = (browserWindow.__jarvisMediaRequests ?? 0) + 1;
          const track = {
            enabled: true,
            stop: () => undefined
          };
          return {
            getTracks: () => [track],
            getAudioTracks: () => [track]
          };
        }
      }
    });
  });

  let sessionRequests = 0;
  await page.route("**/api/live/session", async (route) => {
    sessionRequests += 1;
    await route.fulfill({
      status: 503,
      contentType: "application/json",
      body: JSON.stringify({
        error: "Gemini Live is not configured on this server."
      })
    });
  });

  await page.goto("/");

  const startButton = page.getByRole("button", { name: "Start voice" });
  await expect(startButton).toBeVisible();
  expect(sessionRequests).toBe(0);

  const mediaRequestsBeforeStart = await page.evaluate(() => {
    const browserWindow = window as typeof window & { __jarvisMediaRequests?: number };
    return browserWindow.__jarvisMediaRequests;
  });
  expect(mediaRequestsBeforeStart).toBe(0);

  await startButton.click();

  await expect(page.getByRole("alert")).toContainText("Gemini Live is not configured");
  await expect(page.getByRole("button", { name: "Reconnect voice" })).toBeVisible();

  const mediaRequestsAfterStart = await page.evaluate(() => {
    const browserWindow = window as typeof window & { __jarvisMediaRequests?: number };
    return browserWindow.__jarvisMediaRequests;
  });

  expect(mediaRequestsAfterStart).toBe(1);
  expect(sessionRequests).toBe(1);
});
