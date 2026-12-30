"use client";

import Link from "next/link";
import { useState } from "react";
import { CheckCircle2, LoaderCircle, Mic, MicOff, PhoneOff, ShieldCheck, X } from "lucide-react";
import { JarvisOrb } from "@/components/orb/JarvisOrb";
import type { OrbState } from "@/components/orb/OrbState";
import { useGeminiLive } from "@/features/voice/useGeminiLive";
import { useTaskContext } from "@/features/tasks/TaskProvider";
import { openCompanionApp } from "@/features/companion/companion-client";
import type { AppId } from "@/features/companion/types";

const statusCopy = {
  idle: "Voice interface is ready",
  requesting_permission: "Waiting for microphone permission…",
  connecting: "Connecting to Gemini Live…",
  listening: "Listening for your voice…",
  thinking: "JARVIS is thinking…",
  speaking: "JARVIS is speaking…",
  disconnected: "Voice session disconnected",
  error: "Voice session needs attention"
} as const;

const APP_LABELS: Record<AppId, string> = {
  notepad: "Notepad",
  calculator: "Calculator",
  browser: "your default browser"
};

function toOrbState(status: keyof typeof statusCopy): OrbState {
  switch (status) {
    case "listening":
      return "listening";
    case "thinking":
    case "connecting":
    case "requesting_permission":
      return "thinking";
    case "speaking":
      return "speaking";
    case "error":
      return "error";
    default:
      return "idle";
  }
}

export function VoiceControls() {
  const voice = useGeminiLive();
  const {
    companionToken,
    companionState,
    createTask,
    transitionTask,
    appendTaskEvent
  } = useTaskContext();
  const [actionBusy, setActionBusy] = useState(false);
  const [actionError, setActionError] = useState<string | null>(null);

  const active = (
    voice.status === "requesting_permission" ||
    voice.status === "connecting" ||
    voice.status === "listening" ||
    voice.status === "thinking" ||
    voice.status === "speaking"
  );

  async function confirmVoiceAction(): Promise<void> {
    const action = voice.pendingAction;
    if (!action || actionBusy) return;

    if (companionState !== "connected" || !companionToken.trim()) {
      setActionError("Pair the Windows companion in Settings first, then restart voice before requesting this app action.");
      return;
    }

    setActionBusy(true);
    setActionError(null);
    const appName = APP_LABELS[action.arguments.appId];
    const task = createTask(`Voice: Open ${appName}`);
    appendTaskEvent(task.id, "You confirmed the desktop action requested by Gemini Live.");
    transitionTask(task.id, "running", "The browser is contacting the paired Windows companion.");

    try {
      const opened = await openCompanionApp({
        appId: action.arguments.appId,
        token: companionToken
      });
      const result = opened.status === "already_running"
        ? `${appName} was already running.`
        : `${appName} was opened successfully.`;

      appendTaskEvent(task.id, result);
      await voice.respondToPendingAction(result);
      transitionTask(task.id, "completed", "The companion confirmed the app action.");
    } catch (caught) {
      const message = caught instanceof Error
        ? caught.message
        : "The Windows companion could not complete this action.";
      appendTaskEvent(task.id, message);
      transitionTask(task.id, "failed", "The app action did not complete.");

      try {
        await voice.respondToPendingAction(message, true);
      } catch {
        setActionError("The app action failed, and the voice session could not receive the error result. Restart voice before trying again.");
      }

      setActionError(message);
    } finally {
      setActionBusy(false);
    }
  }

  async function declineVoiceAction(): Promise<void> {
    if (!voice.pendingAction || actionBusy) return;
    setActionBusy(true);
    setActionError(null);
    try {
      await voice.respondToPendingAction("The user declined this action. No application was opened.");
    } catch (caught) {
      setActionError(caught instanceof Error ? caught.message : "The voice session could not receive the cancellation.");
    } finally {
      setActionBusy(false);
    }
  }

  return (
    <div className="voice-controls">
      <JarvisOrb state={toOrbState(voice.status)} />
      <div className="voice-controls__status" role="status" aria-live="polite">
        <span className={`voice-status-dot voice-status-dot--${voice.status}`} aria-hidden="true" />
        <strong>{statusCopy[voice.status]}</strong>
      </div>

      <div className="voice-controls__actions">
        {!active ? (
          <button className="voice-button voice-button--start" type="button" onClick={() => void voice.start()}>
            <Mic size={15} aria-hidden="true" />
            {voice.status === "disconnected" || voice.status === "error" ? "Reconnect voice" : "Start voice"}
          </button>
        ) : (
          <>
            <button className="voice-button voice-button--secondary" type="button" onClick={() => voice.setMuted(!voice.muted)}>
              {voice.muted ? <MicOff size={15} aria-hidden="true" /> : <Mic size={15} aria-hidden="true" />}
              {voice.muted ? "Unmute" : "Mute"}
            </button>
            <button className="voice-button voice-button--stop" type="button" onClick={() => void voice.stop()}>
              <PhoneOff size={15} aria-hidden="true" />
              Stop
            </button>
          </>
        )}
      </div>

      <div className="voice-caption" aria-live="polite">
        {voice.transcript ? (
          <>
            <span className="voice-caption__source">{voice.transcriptSource === "user" ? "YOU" : "JARVIS"}</span>
            <p>{voice.transcript}</p>
          </>
        ) : (
          <p>{active ? "Your live conversation will appear here." : "Use Start voice to begin a real-time conversation."}</p>
        )}
      </div>

      {voice.pendingAction && (
        <section className="voice-action-confirmation" aria-labelledby="voice-action-heading">
          <div className="voice-action-confirmation__eyebrow">
            <ShieldCheck size={14} aria-hidden="true" />
            VOICE ACTION · AWAITING CONFIRMATION
          </div>
          <h3 id="voice-action-heading">Open {APP_LABELS[voice.pendingAction.arguments.appId]}?</h3>
          <p>JARVIS heard a request to open an app. Nothing has opened yet. Confirm here to let the paired Windows companion proceed.</p>
          {companionState === "connected" && companionToken.trim() ? (
            <button
              className="voice-button voice-button--start"
              type="button"
              onClick={() => void confirmVoiceAction()}
              disabled={actionBusy}
            >
              {actionBusy ? <LoaderCircle size={14} className="voice-connection-spinner" /> : <CheckCircle2 size={14} />}
              Confirm &amp; open {voice.pendingAction.arguments.appId === "browser" ? "default browser" : APP_LABELS[voice.pendingAction.arguments.appId]}
            </button>
          ) : (
            <div className="voice-action-confirmation__pairing">
              <span>Pair the Windows companion in Settings first, then start voice again.</span>
              <Link href="/settings">Open Settings</Link>
            </div>
          )}
          <button className="voice-button voice-button--secondary" type="button" onClick={() => void declineVoiceAction()} disabled={actionBusy}>
            <X size={14} aria-hidden="true" />
            Decline
          </button>
        </section>
      )}

      {voice.error && <p className="voice-error" role="alert">{voice.error}</p>}
      {actionError && <p className="voice-error" role="alert">{actionError}</p>}
      {active && <LoaderCircle className="voice-connection-spinner" size={13} aria-hidden="true" />}
      <audio ref={voice.audioRef} className="voice-audio-output" autoPlay playsInline />
    </div>
  );
}
