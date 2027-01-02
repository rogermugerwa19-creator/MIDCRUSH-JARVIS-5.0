import { useCallback, useEffect, useRef, useState } from 'react';
import type { OrbState } from '../types/jarvis';

export interface VoiceTranscriptEntry {
  id: string;
  role: 'user' | 'assistant';
  text: string;
  time: number;
}

/**
 * Manages live audio capture, RMS level metering for the 3D Particle Orb,
 * and browser SpeechRecognition / SpeechSynthesis fallback when Gemini Live /
 * OpenAI Realtime keys aren't active.
 */
export function useVoiceSession(onUtterance?: (text: string) => Promise<string | void>) {
  const [active, setActive] = useState(false);
  const [muted, setMuted] = useState(false);
  const [orbState, setOrbState] = useState<OrbState>('idle');
  const [audioLevel, setAudioLevel] = useState(0);
  const [transcript, setTranscript] = useState<VoiceTranscriptEntry[]>([]);
  const [error, setError] = useState<string | null>(null);

  const streamRef = useRef<MediaStream | null>(null);
  const ctxRef = useRef<AudioContext | null>(null);
  const rafRef = useRef<number | null>(null);
  const recRef = useRef<any>(null);
  const mutedRef = useRef(muted);
  mutedRef.current = muted;

  const stop = useCallback(() => {
    if (rafRef.current) cancelAnimationFrame(rafRef.current);
    rafRef.current = null;
    try {
      recRef.current?.stop();
    } catch {
      /* noop */
    }
    recRef.current = null;
    streamRef.current?.getTracks().forEach((t) => t.stop());
    streamRef.current = null;
    ctxRef.current?.close().catch(() => {});
    ctxRef.current = null;
    if ('speechSynthesis' in window) window.speechSynthesis.cancel();
    setActive(false);
    setOrbState('idle');
    setAudioLevel(0);
  }, []);

  const speak = useCallback((text: string) => {
    if (!('speechSynthesis' in window)) return;
    window.speechSynthesis.cancel();
    const clean = text.replace(/\*\*/g, '').replace(/`/g, '');
    const utter = new SpeechSynthesisUtterance(clean);
    utter.rate = 1.02;
    utter.pitch = 1.0;
    utter.onstart = () => setOrbState('speaking');
    utter.onend = () => setOrbState('listening');
    window.speechSynthesis.speak(utter);
  }, []);

  const sendSimulatedVoice = useCallback(
    async (text: string) => {
      if (!text.trim()) return;
      setTranscript((prev) => [...prev, { id: `u_${Date.now()}`, role: 'user', text, time: Date.now() }]);
      setOrbState('thinking');
      try {
        const reply = await onUtterance?.(text);
        if (reply) {
          setTranscript((prev) => [...prev, { id: `a_${Date.now()}`, role: 'assistant', text: reply, time: Date.now() }]);
          if (active) speak(reply);
          else setOrbState('idle');
        } else {
          setOrbState(active ? 'listening' : 'idle');
        }
      } catch (e) {
        setError(String(e));
        setOrbState(active ? 'listening' : 'idle');
      }
    },
    [active, onUtterance, speak]
  );

  const start = useCallback(async () => {
    setError(null);
    setActive(true);
    setOrbState('listening');

    // Attempt real microphone level capture
    try {
      if (navigator.mediaDevices?.getUserMedia) {
        const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
        streamRef.current = stream;
        const audioCtx = new AudioContext();
        ctxRef.current = audioCtx;
        const source = audioCtx.createMediaStreamSource(stream);
        const analyser = audioCtx.createAnalyser();
        analyser.fftSize = 256;
        source.connect(analyser);
        const data = new Uint8Array(analyser.frequencyBinCount);

        const tick = () => {
          analyser.getByteFrequencyData(data);
          let sum = 0;
          for (let i = 0; i < data.length; i++) sum += data[i];
          const avg = mutedRef.current ? 0 : Math.min(1, sum / (data.length * 140));
          setAudioLevel(avg);
          rafRef.current = requestAnimationFrame(tick);
        };
        tick();
      }
    } catch {
      // Graceful fallback when mic is unavailable (e.g. headless browser)
      setError('Microphone unavailable — using live simulation & typed voice commands.');
    }

    // Optional browser SpeechRecognition for hands-free local testing
    const SR = (window as any).SpeechRecognition || (window as any).webkitSpeechRecognition;
    if (SR) {
      try {
        const rec = new SR();
        rec.continuous = true;
        rec.interimResults = false;
        rec.lang = 'en-US';
        rec.onresult = (ev: any) => {
          const result = ev.results[ev.results.length - 1];
          if (result?.isFinal && !mutedRef.current) {
            const heard = String(result[0]?.transcript || '').trim();
            if (heard) void sendSimulatedVoice(heard);
          }
        };
        rec.start();
        recRef.current = rec;
      } catch {
        /* fallback silently */
      }
    }
  }, [sendSimulatedVoice]);

  useEffect(() => () => stop(), [stop]);

  return {
    active,
    muted,
    setMuted,
    orbState,
    setOrbState,
    audioLevel,
    transcript,
    error,
    start,
    stop,
    speak,
    sendSimulatedVoice,
  };
}
