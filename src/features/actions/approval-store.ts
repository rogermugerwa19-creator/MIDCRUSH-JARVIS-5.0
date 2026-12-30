import { classifyActionRisk, isActionAllowed, type ActionRisk } from "../../lib/actions/policy";

export type ApprovalStatus = "pending" | "approved" | "rejected" | "dismissed" | "timed_out" | "blocked" | "not_required";
export type ApprovalRequest = Readonly<{
  id: string;
  actionId: string;
  description: string;
  target: string;
  risk: ActionRisk;
  status: ApprovalStatus;
  createdAt: number;
  expiresAt: number | null;
}>;
type RequestApprovalInput = Readonly<{ actionId: string; description: string; target: string }>;
type ApprovalStoreOptions = Readonly<{ now?: () => number; timeoutMs?: number; createId?: () => string }>;

function defaultId(): string {
  if (typeof crypto !== "undefined" && "randomUUID" in crypto) return crypto.randomUUID();
  return `approval-${Date.now()}-${Math.random().toString(36).slice(2)}`;
}
function cloneRequest(request: ApprovalRequest): ApprovalRequest { return { ...request }; }

export function createApprovalStore(options: ApprovalStoreOptions = {}) {
  const now = options.now ?? Date.now;
  const timeoutMs = options.timeoutMs ?? 60_000;
  const createId = options.createId ?? defaultId;
  let requests: ApprovalRequest[] = [];
  let snapshot: readonly ApprovalRequest[] = requests;
  const listeners = new Set<() => void>();

  function publish(): void {
    snapshot = requests;
    for (const listener of listeners) listener();
  }
  function update(id: string, status: ApprovalStatus): boolean {
    const index = requests.findIndex((item) => item.id === id);
    if (index < 0 || requests[index].status !== "pending") return false;
    requests[index] = { ...requests[index], status };
    publish();
    return true;
  }
  function expirePending(): number {
    const currentTime = now();
    let expired = 0;
    requests = requests.map((request) => {
      if (request.status === "pending" && request.expiresAt !== null && currentTime >= request.expiresAt) {
        expired += 1;
        return { ...request, status: "timed_out" };
      }
      return request;
    });
    if (expired) publish();
    return expired;
  }
  function requestApproval(input: RequestApprovalInput): ApprovalRequest {
    const risk = classifyActionRisk(input.actionId);
    const createdAt = now();
    const status: ApprovalStatus = risk === "unknown" ? "blocked" : risk === "sensitive" ? "pending" : "not_required";
    const request: ApprovalRequest = {
      id: createId(),
      actionId: input.actionId,
      description: input.description.trim(),
      target: input.target.trim(),
      risk,
      status,
      createdAt,
      expiresAt: status === "pending" ? createdAt + timeoutMs : null
    };
    requests = [...requests, request];
    publish();
    return cloneRequest(request);
  }
  function approve(id: string): boolean {
    expirePending();
    const request = requests.find((item) => item.id === id);
    if (!request || request.status !== "pending") return false;
    if (request.risk === "unknown" || !isActionAllowed(request.actionId, true)) return false;
    return update(id, "approved");
  }
  function canExecute(actionId: string, approvalId?: string): boolean {
    const risk = classifyActionRisk(actionId);
    if (risk === "unknown") return false;
    if (risk !== "sensitive") return isActionAllowed(actionId, false);
    expirePending();
    if (!approvalId) return false;
    const request = requests.find((item) => item.id === approvalId);
    return Boolean(request && request.actionId === actionId && request.status === "approved" && isActionAllowed(actionId, true));
  }

  return {
    subscribe(listener: () => void) { listeners.add(listener); return () => listeners.delete(listener); },
    getSnapshot(): readonly ApprovalRequest[] { return snapshot; },
    requestApproval,
    getRequest: (id: string) => {
      const item = requests.find((request) => request.id === id);
      return item ? cloneRequest(item) : undefined;
    },
    listRequests: () => requests.map(cloneRequest),
    approve,
    reject: (id: string) => update(id, "rejected"),
    dismiss: (id: string) => update(id, "dismissed"),
    expirePending,
    canExecute
  };
}
