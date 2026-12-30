export type ActionRisk = "read" | "low" | "sensitive" | "unknown";

const ACTION_RISK_REGISTRY = {
  get_system_status: "read",
  list_supported_apps: "read",
  open_supported_app: "low",
  send_message: "sensitive",
  delete_file: "sensitive"
} as const satisfies Record<string, Exclude<ActionRisk, "unknown">>;

/**
 * This registry classifies possible actions; it does not execute them.
 * Unknown actions are never promoted to an allowed action by model output.
 */
export function classifyActionRisk(actionName: string): ActionRisk {
  if (!Object.hasOwn(ACTION_RISK_REGISTRY, actionName)) {
    return "unknown";
  }

  return ACTION_RISK_REGISTRY[actionName as keyof typeof ACTION_RISK_REGISTRY];
}

export function isActionAllowed(actionName: string, approved: boolean): boolean {
  const risk = classifyActionRisk(actionName);

  if (risk === "unknown") {
    return false;
  }

  if (risk === "sensitive") {
    return approved;
  }

  return true;
}
