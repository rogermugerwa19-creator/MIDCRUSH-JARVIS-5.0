import { describe, expect, it, vi } from "vitest";
import {
  checkCompanionStatus,
  openCompanionApp
} from "./companion-client";

function jsonResponse(body: unknown, status = 200): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { "content-type": "application/json" }
  });
}

describe("companion client", () => {
  it("reports connected after the health and authenticated app checks succeed", async () => {
    const fetcher = vi.fn()
      .mockResolvedValueOnce(jsonResponse({
        status: "ok",
        companion: "midcrush-jarvis-companion"
      }))
      .mockResolvedValueOnce(jsonResponse({
        apps: [{ id: "notepad", name: "Notepad", running: false }]
      }));

    const result = await checkCompanionStatus({
      token: "valid-pairing-token",
      fetcher
    });

    expect(result.state).toBe("connected");
    expect(result.apps).toEqual([
      { id: "notepad", name: "Notepad", running: false }
    ]);
    expect(fetcher).toHaveBeenCalledTimes(2);
    expect(fetcher.mock.calls[1]?.[1]?.headers).toEqual({
      "x-jarvis-companion-token": "valid-pairing-token"
    });
  });

  it("reports disconnected when the local companion cannot be reached", async () => {
    const fetcher = vi.fn().mockRejectedValue(new TypeError("Failed to fetch"));

    const result = await checkCompanionStatus({
      token: "valid-pairing-token",
      fetcher
    });

    expect(result.state).toBe("disconnected");
    expect(result.apps).toEqual([]);
    expect(fetcher).toHaveBeenCalledTimes(1);
  });

  it("reports unpaired when the companion is online but no token was entered", async () => {
    const fetcher = vi.fn().mockResolvedValueOnce(jsonResponse({
      status: "ok",
      companion: "midcrush-jarvis-companion"
    }));

    const result = await checkCompanionStatus({ token: "", fetcher });

    expect(result.state).toBe("unpaired");
    expect(result.apps).toEqual([]);
    expect(fetcher).toHaveBeenCalledTimes(1);
  });

  it("reports a rejected token when the authenticated apps endpoint returns 401", async () => {
    const fetcher = vi.fn()
      .mockResolvedValueOnce(jsonResponse({
        status: "ok",
        companion: "midcrush-jarvis-companion"
      }))
      .mockResolvedValueOnce(jsonResponse({ detail: "Invalid token" }, 401));

    const result = await checkCompanionStatus({
      token: "incorrect-token",
      fetcher
    });

    expect(result.state).toBe("error");
    expect(result.apps).toEqual([]);
    expect(result.message.toLowerCase()).toContain("pairing");
  });

  it("opens only an app ID through the companion JSON endpoint", async () => {
    const fetcher = vi.fn().mockResolvedValueOnce(jsonResponse({
      appId: "notepad",
      status: "started"
    }));

    const result = await openCompanionApp({
      appId: "notepad",
      token: "valid-pairing-token",
      fetcher
    });

    expect(result).toEqual({ appId: "notepad", status: "started" });
    expect(fetcher).toHaveBeenCalledWith(
      "http://127.0.0.1:8765/v1/apps/open",
      expect.objectContaining({
        method: "POST",
        headers: {
          "content-type": "application/json",
          "x-jarvis-companion-token": "valid-pairing-token"
        },
        body: JSON.stringify({ appId: "notepad" })
      })
    );
  });

  it("refuses non-loopback companion base URLs", async () => {
    const fetcher = vi.fn();

    await expect(checkCompanionStatus({
      token: "valid-pairing-token",
      baseUrl: "https://remote.example",
      fetcher
    })).rejects.toThrow(/loopback/i);

    expect(fetcher).not.toHaveBeenCalled();
  });
});
