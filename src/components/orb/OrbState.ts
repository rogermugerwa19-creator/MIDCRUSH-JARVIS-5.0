export type OrbState = "idle" | "listening" | "thinking" | "speaking" | "error";

export const ORB_STATE_DETAILS: Record<OrbState, { label: string; caption: string }> = {
  idle: { label: "Standby", caption: "Voice link is ready for setup" },
  listening: { label: "Listening", caption: "JARVIS is receiving your voice" },
  thinking: { label: "Thinking", caption: "JARVIS is processing your request" },
  speaking: { label: "Speaking", caption: "JARVIS is responding" },
  error: { label: "Attention", caption: "The voice session needs attention" }
};
