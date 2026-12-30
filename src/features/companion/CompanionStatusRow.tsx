"use client";

import { Monitor } from "lucide-react";
import { useTaskContext } from "@/features/tasks/TaskProvider";

const labels = {
  unpaired: "Not paired",
  connecting: "Connecting",
  connected: "Connected",
  disconnected: "Not reachable",
  error: "Needs attention"
} as const;

export function CompanionStatusRow() {
  const { companionState } = useTaskContext();

  return (
    <div className="module-row">
      <span className="module-icon"><Monitor size={17} strokeWidth={1.8} aria-hidden="true" /></span>
      <span className="module-copy">
        <strong>Windows companion</strong>
        <small>Desktop bridge</small>
      </span>
      <span className={`module-state module-state--${companionState}`}>{labels[companionState]}</span>
    </div>
  );
}
