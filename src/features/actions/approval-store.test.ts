import { describe, expect, it } from "vitest";
import { createApprovalStore } from "./approval-store";

describe("approval store", () => {
  it("creates pending approval requests for registered sensitive actions", () => {
    const store = createApprovalStore({ now: () => 100, createId: () => "approval-1" });
    const request = store.requestApproval({
      actionId: "send_message",
      description: "Send a message to the selected contact.",
      target: "Selected contact"
    });

    expect(request.status).toBe("pending");
    expect(request.risk).toBe("sensitive");
    expect(store.canExecute("send_message", request.id)).toBe(false);
  });

  it("approves a pending request once", () => {
    const store = createApprovalStore({ now: () => 100, createId: () => "approval-2" });
    const request = store.requestApproval({
      actionId: "delete_file",
      description: "Delete the selected file.",
      target: "C:/example/report.txt"
    });

    expect(store.approve(request.id)).toBe(true);
    expect(store.getRequest(request.id)?.status).toBe("approved");
    expect(store.approve(request.id)).toBe(false);
    expect(store.canExecute("delete_file", request.id)).toBe(true);
  });

  it("rejects and dismisses without allowing execution", () => {
    const store = createApprovalStore({ now: () => 100 });
    const rejected = store.requestApproval({
      actionId: "send_message",
      description: "Send a message.",
      target: "Contact"
    });
    const dismissed = store.requestApproval({
      actionId: "delete_file",
      description: "Delete a file.",
      target: "File"
    });

    expect(store.reject(rejected.id)).toBe(true);
    expect(store.dismiss(dismissed.id)).toBe(true);
    expect(store.canExecute("send_message", rejected.id)).toBe(false);
    expect(store.canExecute("delete_file", dismissed.id)).toBe(false);
  });

  it("times out pending approval requests", () => {
    let now = 100;
    const store = createApprovalStore({
      now: () => now,
      timeoutMs: 50,
      createId: () => "approval-timeout"
    });
    const request = store.requestApproval({
      actionId: "send_message",
      description: "Send a message.",
      target: "Contact"
    });

    now = 151;
    expect(store.expirePending()).toBe(1);
    expect(store.getRequest(request.id)?.status).toBe("timed_out");
    expect(store.approve(request.id)).toBe(false);
  });

  it("always blocks unknown tools even when asked to approve them", () => {
    const store = createApprovalStore({ now: () => 100, createId: () => "approval-unknown" });
    const request = store.requestApproval({
      actionId: "run_powershell",
      description: "Run an unregistered command.",
      target: "This computer"
    });

    expect(request.status).toBe("blocked");
    expect(request.risk).toBe("unknown");
    expect(store.approve(request.id)).toBe(false);
    expect(store.canExecute("run_powershell", request.id)).toBe(false);
  });

  it("does not require an approval record for registered read-only and low-risk actions", () => {
    const store = createApprovalStore({ now: () => 100 });

    expect(store.canExecute("list_supported_apps")).toBe(true);
    expect(store.canExecute("open_supported_app")).toBe(true);
  });
});
