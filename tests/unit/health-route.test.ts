import { describe, expect, it } from "vitest";
import { GET } from "../../src/app/api/health/route";

describe("GET /api/health", () => {
  it("returns the JARVIS web application health payload", async () => {
    const response = await GET();
    expect(response.status).toBe(200);
    await expect(response.json()).resolves.toEqual({
      status: "ok",
      app: "midcrush-jarvis-5.0"
    });
  });
});
