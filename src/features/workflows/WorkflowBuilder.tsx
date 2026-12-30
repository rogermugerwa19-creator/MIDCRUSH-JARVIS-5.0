"use client";

import { useEffect, useRef, useState } from "react";
import { ArrowDown, ArrowUp, CirclePlus, GitBranch, Play, Trash2, Workflow } from "lucide-react";
import { createWorkflowStore } from "./workflow-store";
import type { WorkflowStore } from "./workflow-store";
import type { WorkflowDraft, WorkflowStep } from "./workflow-schema";

type StepType = "ask_gemini" | "request_approval" | "open_supported_app";
type AppId = "notepad" | "calculator" | "browser";

const STEP_LABELS: Record<WorkflowStep["type"], string> = {
  ask_gemini: "Ask Gemini",
  request_approval: "Request approval",
  open_supported_app: "Open supported app",
  finish: "Finish"
};

const APP_LABELS: Record<AppId, string> = {
  notepad: "Notepad",
  calculator: "Calculator",
  browser: "Default browser"
};

function describeStep(step: WorkflowStep): string {
  return step.type === "open_supported_app"
    ? `Open ${APP_LABELS[step.appId]}`
    : STEP_LABELS[step.type];
}

export function WorkflowBuilder() {
  const storeRef = useRef<WorkflowStore | null>(null);
  const [workflows, setWorkflows] = useState<WorkflowDraft[]>([]);
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [nameInput, setNameInput] = useState("");
  const [stepType, setStepType] = useState<StepType>("ask_gemini");
  const [appId, setAppId] = useState<AppId>("notepad");
  const [ready, setReady] = useState(false);

  function refresh(nextSelectedId?: string | null) {
    const store = storeRef.current;
    if (!store) return;
    const next = store.listWorkflows();
    setWorkflows(next);
    if (nextSelectedId !== undefined) {
      setSelectedId(nextSelectedId);
    } else if (!next.some((workflow) => workflow.id === selectedId)) {
      setSelectedId(next[0]?.id ?? null);
    }
  }

  useEffect(() => {
    const store = createWorkflowStore();
    storeRef.current = store;
    const saved = store.listWorkflows();
    setWorkflows(saved);
    setSelectedId(saved[0]?.id ?? null);
    setNameInput(saved[0]?.name ?? "");
    setReady(true);
  }, []);

  const selected = workflows.find((workflow) => workflow.id === selectedId) ?? null;

  function createWorkflow() {
    const draft = storeRef.current?.createWorkflow();
    if (!draft) return;
    setNameInput(draft.name);
    refresh(draft.id);
  }

  function selectWorkflow(id: string) {
    setSelectedId(id);
    setNameInput(storeRef.current?.getWorkflow(id)?.name ?? "");
  }

  function saveName() {
    if (!selected || !storeRef.current) return;
    storeRef.current.renameWorkflow(selected.id, nameInput);
    refresh(selected.id);
    setNameInput(storeRef.current.getWorkflow(selected.id)?.name ?? selected.name);
  }

  function addStep() {
    if (!selected || !storeRef.current) return;
    const definition = stepType === "open_supported_app"
      ? { type: "open_supported_app" as const, appId }
      : { type: stepType };
    if (storeRef.current.addStep(selected.id, definition)) refresh(selected.id);
  }

  function removeStep(stepId: string) {
    if (selected && storeRef.current?.removeStep(selected.id, stepId)) refresh(selected.id);
  }

  function moveStep(fromIndex: number, toIndex: number) {
    if (selected && storeRef.current?.moveStep(selected.id, fromIndex, toIndex)) refresh(selected.id);
  }

  function deleteWorkflow() {
    if (!selected || !storeRef.current) return;
    storeRef.current.deleteWorkflow(selected.id);
    const remaining = storeRef.current.listWorkflows();
    setWorkflows(remaining);
    setSelectedId(remaining[0]?.id ?? null);
    setNameInput(remaining[0]?.name ?? "");
  }

  return (
    <div className="workflow-builder">
      <header className="page-heading">
        <div>
          <span className="page-eyebrow">JARVIS / WORKFLOWS</span>
          <h1>Workflow builder</h1>
          <p>Arrange safe steps into reusable drafts. Execution stays disabled until the workflow engine is ready.</p>
        </div>
        <span className="workspace-badge">DRAFT MODE</span>
      </header>

      <div className="workflow-builder__toolbar">
        <div className="workflow-builder__toolbar-copy">
          <Workflow size={17} aria-hidden="true" />
          <span>Manual trigger · local draft storage</span>
        </div>
        <button type="button" className="workflow-primary-button" onClick={createWorkflow} disabled={!ready}>
          <CirclePlus size={15} aria-hidden="true" />
          Create workflow
        </button>
      </div>

      <div className="workflow-builder__layout">
        <aside className="workflow-list panel-card" aria-label="Saved workflows">
          <div className="panel-heading">
            <div><span className="panel-eyebrow">MY WORKFLOWS</span><h2>Draft library</h2></div>
            <span className="panel-indicator">{workflows.length} DRAFTS</span>
          </div>
          {workflows.length === 0 ? (
            <div className="workflow-list__empty">
              <GitBranch size={20} aria-hidden="true" />
              <strong>No workflow drafts yet</strong>
              <p>Create a draft to start arranging your first routine.</p>
            </div>
          ) : (
            <div className="workflow-list__items">
              {workflows.map((workflow) => (
                <button
                  key={workflow.id}
                  type="button"
                  className={`workflow-list__item${workflow.id === selectedId ? " workflow-list__item--selected" : ""}`}
                  onClick={() => selectWorkflow(workflow.id)}
                  aria-pressed={workflow.id === selectedId}
                >
                  <Workflow size={15} aria-hidden="true" />
                  <span><strong>{workflow.name}</strong><small>Manual · {workflow.steps.length} steps</small></span>
                </button>
              ))}
            </div>
          )}
        </aside>

        <section className="workflow-canvas panel-card" aria-label="Workflow draft canvas">
          {selected ? (
            <>
              <div className="workflow-canvas__header">
                <div>
                  <span className="panel-eyebrow">WORKFLOW CANVAS · MANUAL TRIGGER</span>
                  <label className="workflow-name-label" htmlFor="workflow-name">Workflow name</label>
                  <input
                    id="workflow-name"
                    className="workflow-name-input"
                    value={nameInput}
                    maxLength={64}
                    onChange={(event) => setNameInput(event.target.value)}
                    onBlur={saveName}
                  />
                </div>
                <span className="workflow-draft-badge">Draft · not executable</span>
              </div>

              <div className="workflow-step-list">
                <div className="workflow-trigger"><span className="workflow-step__number">01</span><strong>Manual trigger</strong><small>Started by you</small></div>
                {selected.steps.map((step, index) => (
                  <article className={`workflow-step workflow-step--${step.type}`} key={step.id}>
                    <span className="workflow-step__number">{String(index + 2).padStart(2, "0")}</span>
                    <span className="workflow-step__copy">
                      <strong>{describeStep(step)}</strong>
                      <small>{step.type === "ask_gemini"
                        ? "Send the request to your Gemini assistant"
                        : step.type === "request_approval"
                          ? "Pause and wait for your decision"
                          : step.type === "open_supported_app"
                            ? "Requires a separate confirmation before the paired PC opens the app"
                            : "End this workflow draft"}</small>
                    </span>
                    {step.type !== "finish" && (
                      <span className="workflow-step__controls">
                        <button type="button" aria-label="Move step up" onClick={() => moveStep(index, index - 1)} disabled={index === 0}>
                          <ArrowUp size={14} aria-hidden="true" />
                        </button>
                        <button type="button" aria-label="Move step down" onClick={() => moveStep(index, index + 1)} disabled={index >= selected.steps.length - 2}>
                          <ArrowDown size={14} aria-hidden="true" />
                        </button>
                        <button type="button" aria-label="Delete step" onClick={() => removeStep(step.id)}>
                          <Trash2 size={14} aria-hidden="true" />
                        </button>
                      </span>
                    )}
                  </article>
                ))}
              </div>

              <div className="workflow-add-step">
                <div className="workflow-add-step__fields">
                  <label>
                    <span>Add workflow step</span>
                    <select value={stepType} onChange={(event) => setStepType(event.target.value as StepType)}>
                      <option value="ask_gemini">Ask Gemini</option>
                      <option value="request_approval">Request approval</option>
                      <option value="open_supported_app">Open supported app</option>
                    </select>
                  </label>
                  {stepType === "open_supported_app" && (
                    <label>
                      <span>Supported app</span>
                      <select value={appId} onChange={(event) => setAppId(event.target.value as AppId)}>
                        <option value="notepad">Notepad</option>
                        <option value="calculator">Calculator</option>
                        <option value="browser">Default browser</option>
                      </select>
                    </label>
                  )}
                </div>
                <button type="button" className="workflow-secondary-button" onClick={addStep}>
                  <CirclePlus size={14} aria-hidden="true" />
                  Add step
                </button>
              </div>
              <div className="workflow-canvas__footer">
                <button type="button" className="workflow-delete-button" onClick={deleteWorkflow}>Delete draft</button>
                <button type="button" className="workflow-run-button" disabled>
                  <Play size={14} aria-hidden="true" />
                  Run workflow
                </button>
              </div>
            </>
          ) : (
            <div className="workflow-canvas__empty">
              <span className="workspace-empty-icon"><Workflow size={27} aria-hidden="true" /></span>
              <h2>{ready ? "Build your first workflow" : "Loading workflow drafts…"}</h2>
              <p>Start with a manual trigger, add Gemini and approval steps, and finish with a supported app action if needed.</p>
              <button type="button" className="workflow-primary-button" onClick={createWorkflow} disabled={!ready}>
                <CirclePlus size={15} aria-hidden="true" />Create workflow
              </button>
            </div>
          )}
        </section>
      </div>
      <p className="workflow-builder__note">Drafts are stored locally on this browser. No workflow runs in the background, and app-opening steps still require your separate confirmation.</p>
    </div>
  );
}
