import { describe, expect, it } from "vitest";
import { deriveAgentStatuses } from "./agent-state";

describe("JARVIS agent status mapping", () => {
  it("never reports Gemini as ready when its server configuration is absent", () => {
    const agents = deriveAgentStatuses({
      textConfigured: false,
      liveConfigured: false,
      companionState: "unpaired",
      activeTaskCount: 0,
      pendingApprovalCount: 0
    });

    expect(agents).toMatchObject([
      { id: "gemini-brain", status: "Needs setup" },
      { id: "gemini-live", status: "Needs setup" },
      { id: "windows-companion", status: "Not paired" },
      { id: "task-orchestrator", status: "Idle" }
    ]);
  });

  it("reports configured Gemini services accurately without claiming an active session", () => {
    const agents = deriveAgentStatuses({
      textConfigured: true,
      liveConfigured: true,
      companionState: "unpaired",
      activeTaskCount: 0,
      pendingApprovalCount: 0
    });

    expect(agents[0]).toMatchObject({ status: "Configured", detail: "Server configuration present" });
    expect(agents[1]).toMatchObject({ status: "Configured", detail: "Live configuration present" });
  });

  it.each([
    ["connecting", "Connecting"],
    ["connected", "Paired"],
    ["disconnected", "Offline"],
    ["error", "Needs attention"],
    ["unpaired", "Not paired"]
  ] as const)("maps companion state %s to %s", (companionState, expected) => {
    const agents = deriveAgentStatuses({
      textConfigured: false,
      liveConfigured: false,
      companionState,
      activeTaskCount: 0,
      pendingApprovalCount: 0
    });

    expect(agents[2]).toMatchObject({ status: expected });
  });

  it("shows task execution as active when active tasks exist", () => {
    const agents = deriveAgentStatuses({
      textConfigured: true,
      liveConfigured: true,
      companionState: "connected",
      activeTaskCount: 2,
      pendingApprovalCount: 0
    });

    expect(agents[3]).toMatchObject({
      status: "Active",
      detail: "2 tasks in progress"
    });
  });

  it("shows approval work before falling back to idle", () => {
    const agents = deriveAgentStatuses({
      textConfigured: true,
      liveConfigured: true,
      companionState: "connected",
      activeTaskCount: 0,
      pendingApprovalCount: 1
    });

    expect(agents[3]).toMatchObject({
      status: "Awaiting approval",
      detail: "1 action needs your decision"
    });
  });
});
