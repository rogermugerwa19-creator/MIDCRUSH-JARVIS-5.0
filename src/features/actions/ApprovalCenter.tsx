"use client";

import { ShieldCheck } from "lucide-react";
import { useTaskContext } from "../tasks/TaskProvider";
import { ApprovalDialog } from "./ApprovalDialog";

export function ApprovalCenter() {
  const {
    approvals,
    approveApproval,
    rejectApproval,
    dismissApproval
  } = useTaskContext();

  const activeRequest = approvals.find((request) =>
    request.status === "pending" || request.status === "blocked"
  );

  return (
    <section className="approval-center panel-card" aria-labelledby="approval-center-heading">
      <div className="panel-heading">
        <div>
          <span className="panel-eyebrow">ACTION SAFETY</span>
          <h2 id="approval-center-heading">Approval center</h2>
        </div>
        <ShieldCheck size={18} className="panel-heading-icon" aria-hidden="true" />
      </div>
      {activeRequest ? (
        <ApprovalDialog
          request={activeRequest}
          onApprove={(id) => { approveApproval(id); }}
          onReject={(id) => { rejectApproval(id); }}
          onDismiss={(id) => { dismissApproval(id); }}
        />
      ) : (
        <div className="empty-state empty-state--compact">
          <span className="empty-state-icon"><ShieldCheck size={19} aria-hidden="true" /></span>
          <strong>No pending approvals</strong>
          <p>Sensitive actions will pause here until you review the action and its destination.</p>
        </div>
      )}
    </section>
  );
}
