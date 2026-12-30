"use client";

import { useRef, useState } from "react";
import type { FormEvent } from "react";
import { ArrowUpRight, Bot, LoaderCircle, Send, ShieldCheck, X } from "lucide-react";

type ChatMessage = Readonly<{
  id: string;
  role: "user" | "assistant";
  text: string;
}>;

type ChatResponseBody = Record<string, unknown>;

function isRecord(value: unknown): value is ChatResponseBody {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}

export function ChatPanel() {
  const [message, setMessage] = useState("");
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [previousInteractionId, setPreviousInteractionId] = useState<string | undefined>();
  const [pending, setPending] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const activeRequest = useRef<AbortController | null>(null);
  const messageSequence = useRef(0);

  function nextMessageId(role: ChatMessage["role"]): string {
    messageSequence.current += 1;
    return `${role}-${messageSequence.current}`;
  }

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();

    const cleanMessage = message.trim();
    if (!cleanMessage || pending) return;

    const controller = new AbortController();
    activeRequest.current = controller;
    setPending(true);
    setError(null);
    setMessages((current) => [
      ...current,
      { id: nextMessageId("user"), role: "user", text: cleanMessage }
    ]);
    setMessage("");

    try {
      const response = await fetch("/api/chat", {
        method: "POST",
        headers: { "content-type": "application/json" },
        body: JSON.stringify({
          message: cleanMessage,
          ...(previousInteractionId ? { previousInteractionId } : {})
        }),
        signal: controller.signal
      });

      const responseBody: unknown = await response.json().catch(() => null);
      const body = isRecord(responseBody) ? responseBody : null;

      if (!response.ok) {
        const serverMessage = typeof body?.error === "string"
          ? body.error
          : "JARVIS could not complete the request.";
        throw new Error(serverMessage);
      }

      const assistantText = typeof body?.text === "string" ? body.text : "";
      const interactionId = typeof body?.interactionId === "string" ? body.interactionId : "";

      if (!assistantText.trim() || !interactionId.trim()) {
        throw new Error("JARVIS returned an incomplete response.");
      }

      setMessages((current) => [
        ...current,
        { id: nextMessageId("assistant"), role: "assistant", text: assistantText }
      ]);
      setPreviousInteractionId(interactionId);
    } catch (caught) {
      if (caught instanceof Error && caught.name === "AbortError") {
        setError("Request cancelled.");
      } else {
        setError(caught instanceof Error ? caught.message : "JARVIS could not complete the request.");
      }
    } finally {
      if (activeRequest.current === controller) {
        activeRequest.current = null;
        setPending(false);
      }
    }
  }

  function cancelRequest() {
    const controller = activeRequest.current;
    if (!controller) return;

    activeRequest.current = null;
    controller.abort();
    setPending(false);
    setError("Request cancelled.");
  }

  return (
    <section className="chat-panel" aria-labelledby="chat-heading">
      <div className="chat-panel__header">
        <div>
          <span className="panel-eyebrow">GEMINI INTERACTIONS</span>
          <h2 id="chat-heading">Talk to JARVIS</h2>
          <p>Text reasoning is ready once the server-side Gemini settings are configured.</p>
        </div>
        <span className="chat-panel__status"><span className="status-dot status-dot--warning" />SETUP REQUIRED</span>
      </div>

      <div className="chat-transcript" role="log" aria-live="polite" aria-relevant="additions text">
        {messages.length === 0 ? (
          <div className="chat-empty-state">
            <span className="chat-empty-state__icon"><Bot size={21} aria-hidden="true" /></span>
            <strong>Start a conversation</strong>
            <p>Ask JARVIS a question. Replies will appear here.</p>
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
            disabled={pending}
            required
          />
          {pending ? (
            <button className="chat-cancel" type="button" onClick={cancelRequest} aria-label="Cancel request">
              <X size={16} aria-hidden="true" />
              Cancel
            </button>
          ) : (
            <button className="chat-submit" type="submit" disabled={!message.trim()}>
              <Send size={15} aria-hidden="true" />
              Send
              <ArrowUpRight size={13} aria-hidden="true" />
            </button>
          )}
        </div>
      </form>

      <p className="chat-privacy-note">
        <ShieldCheck size={13} aria-hidden="true" />
        Messages are sent to Google Gemini. Gemini stores the interaction so JARVIS can continue the conversation.
      </p>
    </section>
  );
}
