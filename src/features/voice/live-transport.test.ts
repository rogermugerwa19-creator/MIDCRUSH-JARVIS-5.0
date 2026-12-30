import { describe, expect, it } from "vitest";
import { createLiveConnectParameters } from "./live-transport";

describe("Gemini Live WebRTC connection parameters", () => {
  it("passes the WebRTC transport without putting the API version in the request body", () => {
    const transport = { kind: "test-webrtc-transport" };
    const parameters = createLiveConnectParameters(transport);

    expect(parameters).toEqual({ transport });
    expect(parameters).not.toHaveProperty("api_version");
  });
});
