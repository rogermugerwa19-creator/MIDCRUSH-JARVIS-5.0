export type AgentCompanionState =
  | "unpaired"
  | "connecting"
  | "connected"
  | "disconnected"
  | "error";

export type AgentStatus =
  | "Configured"
  | "Needs setup"
  | "Paired"
  | "Not paired"
  | "Connecting"
  | "Offline"
  | "Needs attention"
  | "Active"
  | "Awaiting approval"
  | "Idle";

export type AgentModuleId =
  | "gemini-brain"
  | "gemini-live"
  | "windows-companion"
  | "task-orchestrator";

export type AgentModuleStatus = Readonly<{
  id: AgentModuleId;
  name: string;
  role: string;
  status: AgentStatus;
  detail: string;
}>;

export type AgentStatusInput = Readonly<{
  textConfigured: boolean;
  liveConfigured: boolean;
  companionState: AgentCompanionState;
  activeTaskCount: number;
  pendingApprovalCount: number;
}>;

function countLabel(count: number, singular: string, plural: string): string {
  return `${count} ${count === 1 ? singular : plural}`;
}

function companionStatus(state: AgentCompanionState): Pick<AgentModuleStatus, "status" | "detail"> {
  switch (state) {
    case "connected":
      return { status: "Paired", detail: "Windows companion authenticated" };
    case "connecting":
      return { status: "Connecting", detail: "Checking the local Windows service" };
    case "disconnected":
      return { status: "Offline", detail: "Local Windows companion is unreachable" };
    case "error":
      return { status: "Needs attention", detail: "Pairing or companion check failed" };
    case "unpaired":
    default:
      return { status: "Not paired", detail: "Pair this dashboard in Settings" };
  }
}

export function deriveAgentStatuses(input: AgentStatusInput): AgentModuleStatus[] {
  const taskStatus: Pick<AgentModuleStatus, "status" | "detail"> =
    input.pendingApprovalCount > 0
      ? {
          status: "Awaiting approval",
          detail: `${countLabel(input.pendingApprovalCount, "action needs", "actions need")} your decision`
        }
      : input.activeTaskCount > 0
        ? {
            status: "Active",
            detail: `${countLabel(input.activeTaskCount, "task", "tasks")} in progress`
          }
        : {
            status: "Idle",
            detail: "No active tasks"
          };

  return [
    {
      id: "gemini-brain",
      name: "Gemini reasoning",
      role: "AI brain · Gemini Interactions",
      status: input.textConfigured ? "Configured" : "Needs setup",
      detail: input.textConfigured ? "Server configuration present" : "Add GEMINI_API_KEY and GEMINI_TEXT_MODEL"
    },
    {
      id: "gemini-live",
      name: "Gemini Live voice",
      role: "Real-time voice engine",
      status: input.liveConfigured ? "Configured" : "Needs setup",
      detail: input.liveConfigured ? "Live configuration present" : "Configure the Gemini Live model and API key"
    },
    {
      id: "windows-companion",
      name: "Windows companion",
      role: "Local desktop bridge",
      ...companionStatus(input.companionState)
    },
    {
      id: "task-orchestrator",
      name: "Task orchestrator",
      role: "Tasks · approvals · activity",
      ...taskStatus
    }
  ];
}
