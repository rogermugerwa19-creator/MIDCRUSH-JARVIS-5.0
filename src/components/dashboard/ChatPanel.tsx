"use client";

import Link from "next/link";
import { useRef, useState } from "react";
import type { FormEvent } from "react";
import { ArrowUpRight, Bot, CheckCircle2, LoaderCircle, Send, ShieldCheck, X } from "lucide-react";
import { PendingDesktopActionsSchema } from "@/lib/contracts/chat";
import type { PendingDesktopAction } from "@/lib/contracts/chat";
import { openCompanionApp } from "@/features/companion/companion-client";
import { useTaskContext } from "@/features/tasks/TaskProvider";

type ChatMessage = Readonly<{ id: string; role: "user" | "assistant"; text: string }>;
type ChatResponseBody = Record<string, unknown>;
type ActionOutcome = "completed" | "failed" | "cancelled";

const APP_LABELS: Record<PendingDesktopAction["arguments"]["appId"], string> = {
  notepad: "Notepad",
  calculator: "Calculator",
  browser: "your default browser"
};

function isRecord(value: unknown): value is ChatResponseBody {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}

function readPendingAction(value: unknown): PendingDesktopAction | null {
  const parsed = PendingDesktopActionsSchema.safeParse(value ?? []);
  return parsed.success ? parsed.data[0] ?? null : null;
}

async function postChatRequest(body: Record<string, unknown>, signal?: AbortSignal): Promise<ChatResponseBody> {
  const response = await fetch("/api/chat", {
    method: "POST",
    headers: { "content-type": "application/json" },
    body: JSON.stringify(body),
    signal,
    cache: "no-store"
  });
  const raw: unknown = await response.json().catch(() => null);
  const result = isRecord(raw) ? raw : null;
  if (!response.ok) {
    throw new Error(typeof result?.error === "string" ? result.error : "JARVIS could not complete the request.");
  }
  if (!result || typeof result.text !== "string" || typeof result.interactionId !== "string" || !result.interactionId.trim()) {
    throw new Error("JARVIS returned an incomplete response.");
  }
  return result;
}

export function ChatPanel() {
  const {
    companionToken,
    companionState,
    createTask,
    transitionTask,
    appendTaskEvent,
    cancelTask
  } = useTaskContext();

  const [message, setMessage] = useState("");
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [previousInteractionId, setPreviousInteractionId] = useState<string | undefined>();
  const [pendingAction, setPendingAction] = useState<PendingDesktopAction | null>(null);
  const [pendingTaskId, setPendingTaskId] = useState<string | null>(null);
  const [pending, setPending] = useState(false);
  const [actionBusy, setActionBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const activeRequest = useRef<AbortController | null>(null);
  const activeTaskId = useRef<string | null>(null);
  const sequence = useRef(0);

  function nextId(role: ChatMessage["role"]): string {
    sequence.current += 1;
    return `${role}-${sequence.current}`;
  }

  function appendAssistantText(text: string): void {
    const clean = text.trim();
    if (clean) setMessages((current) => [...current, { id: nextId("assistant"), role: "assistant", text: clean }]);
  }

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const clean = message.trim();
    if (!clean || pending || actionBusy || pendingAction) return;

    const task = createTask(clean);
    activeTaskId.current = task.id;
    appendTaskEvent(task.id, "Sent to Gemini for reasoning.");
    transitionTask(task.id, "running", "Gemini is processing the request.");

    const controller = new AbortController();
    activeRequest.current = controller;
    setPending(true);
    setError(null);
    setMessages((current) => [...current, { id: nextId("user"), role: "user", text: clean }]);
    setMessage("");

    try {
      const body = await postChatRequest({
        message: clean,
        ...(previousInteractionId ? { previousInteractionId } : {})
      }, controller.signal);

      setPreviousInteractionId(body.interactionId as string);
      appendAssistantText(body.text as string);

      const action = readPendingAction(body.pendingActions);
      if (action) {
        setPendingAction(action);
        setPendingTaskId(task.id);
        transitionTask(task.id, "awaiting_approval", `JARVIS requested confirmation to open ${APP_LABELS[action.arguments.appId]}.`);
      } else {
        if (!(body.text as string).trim()) throw new Error("JARVIS returned no reply or supported action.");
        appendTaskEvent(task.id, "Gemini returned a response.");
        transitionTask(task.id, "completed", "JARVIS replied successfully.");
      }
    } catch (caught) {
      if (caught instanceof Error && caught.name === "AbortError") {
        setError("Request cancelled.");
        cancelTask(task.id);
      } else {
        setError(caught instanceof Error ? caught.message : "JARVIS could not complete the request.");
        transitionTask(task.id, "failed", "The Gemini request did not complete.");
      }
    } finally {
      if (activeRequest.current === controller) {
        activeRequest.current = null;
        activeTaskId.current = null;
        setPending(false);
      }
    }
  }

  async function sendActionResult(action: PendingDesktopAction, result: string, outcome: ActionOutcome): Promise<void> {
    const taskId = pendingTaskId;
    if (!taskId || !previousInteractionId) {
      setError("The conversation context expired. Ask JARVIS to repeat the app request.");
      setPendingAction(null);
      setPendingTaskId(null);
      return;
    }

    try {
      const body = await postChatRequest({
        previousInteractionId,
        functionResults: [{ name: action.name, callId: action.callId, result }]
      });
      setPreviousInteractionId(body.interactionId as string);
      appendAssistantText(body.text as string);

      const nextAction = readPendingAction(body.pendingActions);
      if (nextAction) {
        setPendingAction(nextAction);
        transitionTask(taskId, "awaiting_approval", `JARVIS requested another confirmation to open ${APP_LABELS[nextAction.arguments.appId]}.`);
      } else {
        setPendingAction(null);
        setPendingTaskId(null);
        if (outcome === "cancelled") cancelTask(taskId);
        else transitionTask(taskId, outcome, result);
      }
    } catch (caught) {
      setPendingAction(null);
      setPendingTaskId(null);
      setError(caught instanceof Error
        ? `The local action result was recorded, but Gemini could not finish the reply: ${caught.message}`
        : "The local action result was recorded, but Gemini could not finish the reply.");
      if (outcome === "cancelled") cancelTask(taskId);
      else transitionTask(taskId, outcome, result);
    }
  }

  async function confirmDesktopAction(): Promise<void> {
    const action = pendingAction;
    const taskId = pendingTaskId;
    if (!action || !taskId || actionBusy) return;
    if (companionState !== "connected" || !companionToken.trim()) {
      setError("Pair your Windows companion in Settings before confirming this action.");
      return;
    }

    setActionBusy(true);
    setError(null);
    transitionTask(taskId, "running", "You confirmed this app-opening request.");

    let outcome: ActionOutcome = "failed";
    let result = "The Windows companion did not confirm that the application was opened.";
    try {
      const opened = await openCompanionApp({ appId: action.arguments.appId, token: companionToken });
      outcome = "completed";
      result = opened.status === "already_running"
        ? `${APP_LABELS[action.arguments.appId]} was already running.`
        : `${APP_LABELS[action.arguments.appId]} was opened successfully.`;
      appendTaskEvent(taskId, result);
    } catch (caught) {
      result = caught instanceof Error
        ? `The Windows companion could not open ${APP_LABELS[action.arguments.appId]}: ${caught.message}`
        : "The Windows companion could not open the selected application.";
      appendTaskEvent(taskId, result);
    }

    try {
      await sendActionResult(action, result, outcome);
    } finally {
      setActionBusy(false);
    }
  }

  async function cancelDesktopAction(): Promise<void> {
    const action = pendingAction;
    const taskId = pendingTaskId;
    if (!action || !taskId || actionBusy) return;
    setActionBusy(true);
    setError(null);
    const result = "The user cancelled this request. No application was opened.";
    appendTaskEvent(taskId, result);
    try {
      await sendActionResult(action, result, "cancelled");
    } finally {
      setActionBusy(false);
    }
  }

  function cancelRequest() {
    const controller = activeRequest.current;
    if (!controller) return;
    activeRequest.current = null;
    const taskId = activeTaskId.current;
    activeTaskId.current = null;
    if (taskId) {
      appendTaskEvent(taskId, "The user cancelled the Gemini request.");
      cancelTask(taskId);
    }
    controller.abort();
    setPending(false);
    setError("Request cancelled.");
  }

  const appLabel = pendingAction ? APP_LABELS[pendingAction.arguments.appId] : "";

  return (
    <section className="chat-panel" aria-labelledby="chat-heading">
      <div className="chat-panel__header">
        <div>
          <span className="panel-eyebrow">GEMINI INTERACTIONS</span>
          <h2 id="chat-heading">Talk to JARVIS</h2>
          <p>Ask questions or request an allowlisted Windows action. JARVIS always asks before opening an app.</p>
        </div>
        <span className="chat-panel__status">
          <span className={`status-dot ${companionState === "connected" ? "" : "status-dot--warning"}`} />
          {companionState === "connected" ? "COMPANION PAIRED" : "TEXT MODE"}
        </span>
      </div>

      <div className="chat-transcript" role="log" aria-live="polite" aria-relevant="additions text">
        {messages.length === 0 ? (
          <div className="chat-empty-state">
            <span className="chat-empty-state__icon"><Bot size={21} aria-hidden="true" /></span>
            <strong>JARVIS is ready</strong>
            <p>Ask a question, or ask JARVIS to open Notepad, Calculator, or your default browser.</p>
          </div>
        ) : messages.map((item) => (
          <article className={`chat-message chat-message--${item.role}`} key={item.id}>
            <span className="chat-message__role">{item.role === "user" ? "YOU" : "JARVIS"}</span>
            <p>{item.text}</p>
          </article>
        ))}
        {pending && (
          <div className="chat-pending" role="status">
            <LoaderCircle size={15} className="chat-pending__spinner" aria-hidden="true" />
            JARVIS is thinking…
          </div>
        )}
      </div>

      {pendingAction && (
        <section className="chat-action-confirmation" aria-labelledby="chat-action-heading">
          <div className="chat-action-confirmation__eyebrow"><ShieldCheck size={14} aria-hidden="true" /> AWAITING YOUR CONFIRMATION</div>
          <h3 id="chat-action-heading">Open {appLabel} on this PC?</h3>
          <p>Nothing has opened yet. JARVIS is proposing one allowlisted app launch; you choose whether it proceeds.</p>
          {companionState === "connected" && companionToken.trim() ? (
            <button
              type="button"
              className="chat-submit"
              onClick={() => void confirmDesktopAction()}
              disabled={actionBusy}
            >
              {actionBusy ? <LoaderCircle size={15} className="chat-pending__spinner" /> : <CheckCircle2 size={15} />}
              Confirm &amp; open {pendingAction.arguments.appId === "browser" ? "default browser" : appLabel}
            </button>
          ) : (
            <div className="chat-action-confirmation__pairing">
              <span>Pair the Windows companion before confirming this action.</span>
              <Link href="/settings">Open Settings</Link>
            </div>
          )}
          <button type="button" className="chat-cancel" onClick={() => void cancelDesktopAction()} disabled={actionBusy}>
            <X size={14} aria-hidden="true" /> Cancel action
          </button>
        </section>
      )}

      {error && <p className="chat-error" role="alert">{error}</p>}

      <form className="chat-form" onSubmit={handleSubmit}>
        <label className="chat-form__label" htmlFor="jarvis-message">Message JARVIS</label>
        <div className="chat-form__row">
          <textarea
            id="jarvis-message"
            value={message}
            onChange={(event) => setMessage(event.target.value)}
            placeholder="Ask JARVIS anything…"
            rows={2}
            maxLength={4_000}
            disabled={pending || actionBusy || pendingAction !== null}
            required
          />
          {pending ? (
            <button className="chat-cancel" type="button" onClick={cancelRequest} aria-label="Cancel request">
              <X size={16} aria-hidden="true" /> Cancel
            </button>
          ) : (
            <button className="chat-submit" type="submit" disabled={!message.trim() || actionBusy || pendingAction !== null}>
              <Send size={15} aria-hidden="true" /> Send <ArrowUpRight size={13} aria-hidden="true" />
            </button>
          )}
        </div>
      </form>

      <p className="chat-privacy-note">
        <ShieldCheck size={13} aria-hidden="true" />
        Messages and text conversation state are processed and retained by Google Gemini. The pairing token stays in browser memory and is sent only to the local Windows companion, never to Gemini.
      </p>
    </section>
  );
}
