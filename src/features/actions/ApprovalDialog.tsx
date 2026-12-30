"use client";

import { AlertTriangle, Check, ShieldCheck, X } from "lucide-react";
import type { ApprovalRequest } from "./approval-store";

type ApprovalDialogProps = Readonly<{
  request: ApprovalRequest | null;
  onApprove: (id: string) => void;
  onReject: (id: string) => void;
  onDismiss: (id: string) => void;
}>;

export function ApprovalDialog({
  request,
  onApprove,
  onReject,
  onDismiss
}: ApprovalDialogProps) {
  if (!request) return null;

  const blocked = request.status === "blocked" || request.risk === "unknown";

  return (
    <section
      className="approval-dialog"
      role="dialog"
      aria-modal="false"
      aria-labelledby="approval-dialog-heading"
      aria-describedby="approval-dialog-description"
    >
      <div className="approval-dialog__heading">
        <span className="approval-dialog__icon">
          {blocked ? <AlertTriangle size={19} aria-hidden="true" /> : <ShieldCheck size={19} aria-hidden="true" />}
        </span>
        <div>
          <span className="panel-eyebrow">{blocked ? "ACTION BLOCKED" : "USER APPROVAL REQUIRED"}</span>
          <h3 id="approval-dialog-heading">{blocked ? "Unregistered action refused" : "Review this action"}</h3>
        </div>
      </div>

      <p id="approval-dialog-description" className="approval-dialog__description">
        {request.description}
      </p>

      <dl className="approval-details">
        <div>
          <dt>Action</dt>
          <dd>{request.actionId}</dd>
        </div>
        <div>
          <dt>Where it will happen</dt>
          <dd>{request.target || "No destination supplied"}</dd>
        </div>
        <div>
          <dt>Risk level</dt>
          <dd>{request.risk}</dd>
        </div>
      </dl>

      {blocked ? (
        <p className="approval-dialog__blocked">
          JARVIS cannot run an action that is not registered in the application. Approval cannot override this rule.
        </p>
      ) : (
        <p className="approval-dialog__notice">
          Nothing happens until you approve. Rejecting or dismissing keeps the action blocked.
        </p>
      )}

      <div className="approval-dialog__actions">
        {blocked ? (
          <button type="button" className="companion-button companion-button--quiet" onClick={() => onDismiss(request.id)}>
            <X size={14} aria-hidden="true" />
            Dismiss
          </button>
        ) : (
          <>
            <button type="button" className="companion-button companion-button--danger" onClick={() => onReject(request.id)}>
              <X size={14} aria-hidden="true" />
              Reject
            </button>
            <button type="button" className="companion-button companion-button--primary" onClick={() => onApprove(request.id)}>
              <Check size={14} aria-hidden="true" />
              Approve action
            </button>
          </>
        )}
      </div>
    </section>
  );
}
