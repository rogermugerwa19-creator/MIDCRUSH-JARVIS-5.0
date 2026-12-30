"use client";

import { LoaderCircle, Mic, MicOff, PhoneOff } from "lucide-react";
import { JarvisOrb } from "@/components/orb/JarvisOrb";
import type { OrbState } from "@/components/orb/OrbState";
import { useGeminiLive } from "@/features/voice/useGeminiLive";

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
  const active = (
    voice.status === "requesting_permission" ||
    voice.status === "connecting" ||
    voice.status === "listening" ||
    voice.status === "thinking" ||
    voice.status === "speaking"
  );

  return (
    <div className="voice-controls">
      <JarvisOrb state={toOrbState(voice.status)} />
      <div className="voice-controls__status" role="status" aria-live="polite">
        <span className={`voice-status-dot voice-status-dot--${voice.status}`} aria-hidden="true" />
        <strong>{statusCopy[voice.status]}</strong>
      </div>

      <div className="voice-controls__actions">
        {!active ? (
          <button
            className="voice-button voice-button--start"
            type="button"
            onClick={() => void voice.start()}
          >
            <Mic size={15} aria-hidden="true" />
            {voice.status === "disconnected" || voice.status === "error" ? "Reconnect voice" : "Start voice"}
          </button>
        ) : (
          <>
            <button
              className="voice-button voice-button--secondary"
              type="button"
              onClick={() => voice.setMuted(!voice.muted)}
            >
              {voice.muted ? <MicOff size={15} aria-hidden="true" /> : <Mic size={15} aria-hidden="true" />}
              {voice.muted ? "Unmute" : "Mute"}
            </button>
            <button
              className="voice-button voice-button--stop"
              type="button"
              onClick={() => void voice.stop()}
            >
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

      {voice.error && <p className="voice-error" role="alert">{voice.error}</p>}

      {active && <LoaderCircle className="voice-connection-spinner" size={13} aria-hidden="true" />}
      <audio ref={voice.audioRef} className="voice-audio-output" autoPlay playsInline />
    </div>
  );
}
