import { useEffect, useRef } from 'react';
import type { AccentTheme, OrbState } from '../types/jarvis';

interface ParticleOrbProps {
  size?: number;
  state?: OrbState;
  audioLevel?: number;
  accent?: AccentTheme;
  showRings?: boolean;
}

const ACCENT_RGB: Record<AccentTheme, [number, number, number]> = {
  magenta: [236, 72, 153],
  cyan: [34, 211, 238],
  emerald: [16, 185, 129],
};

interface Point3D {
  x: number;
  y: number;
  z: number;
  phase: number;
}

function createFibonacciSphere(count: number): Point3D[] {
  const pts: Point3D[] = [];
  const golden = Math.PI * (3 - Math.sqrt(5));
  for (let i = 0; i < count; i++) {
    const y = 1 - (i / (count - 1)) * 2;
    const radius = Math.sqrt(Math.max(0, 1 - y * y));
    const theta = golden * i;
    pts.push({
      x: Math.cos(theta) * radius,
      y,
      z: Math.sin(theta) * radius,
      phase: i * 0.37,
    });
  }
  return pts;
}

export function ParticleOrb({
  size = 180,
  state = 'idle',
  audioLevel = 0,
  accent = 'magenta',
  showRings = true,
}: ParticleOrbProps) {
  const canvasRef = useRef<HTMLCanvasElement | null>(null);
  const stateRef = useRef(state);
  const audioRef = useRef(audioLevel);
  const accentRef = useRef(accent);
  stateRef.current = state;
  audioRef.current = audioLevel;
  accentRef.current = accent;

  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas) return;
    const ctx = canvas.getContext('2d');
    if (!ctx) return;

    const dpr = Math.min(window.devicePixelRatio || 1, 2);
    canvas.width = size * dpr;
    canvas.height = size * dpr;
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);

    const particleCount = size < 50 ? 52 : size < 120 ? 110 : 210;
    const points = createFibonacciSphere(particleCount);
    let angle = 0;
    let t = 0;
    let raf = 0;

    const draw = () => {
      const st = stateRef.current;
      const lvl = audioRef.current;
      const [r, g, b] = ACCENT_RGB[accentRef.current] || ACCENT_RGB.magenta;
      const speedMult = st === 'thinking' ? 2.4 : st === 'working' ? 2.0 : st === 'speaking' ? 1.7 : st === 'listening' ? 1.35 : 0.7;

      t += 0.02;
      angle += 0.008 * speedMult;

      ctx.clearRect(0, 0, size, size);
      const cx = size / 2;
      const cy = size / 2;
      const breathe = 1 + Math.sin(t * (st === 'speaking' ? 5 : 1.8)) * 0.035 + lvl * 0.14;
      const baseR = size * (showRings ? 0.27 : 0.36) * breathe;

      // Ambient outer glow
      const outerGrad = ctx.createRadialGradient(cx, cy, baseR * 0.15, cx, cy, size * 0.48);
      outerGrad.addColorStop(0, `rgba(${r}, ${g}, ${b}, ${0.42 + lvl * 0.25})`);
      outerGrad.addColorStop(0.45, `rgba(${r}, ${g}, ${b}, ${0.14 + lvl * 0.1})`);
      outerGrad.addColorStop(1, `rgba(${r}, ${g}, ${b}, 0)`);
      ctx.fillStyle = outerGrad;
      ctx.beginPath();
      ctx.arc(cx, cy, size * 0.48, 0, Math.PI * 2);
      ctx.fill();

      // Tilted elliptical orbital rings (behind sphere)
      if (showRings && size >= 60) {
        const ringConfigs = [
          { rx: baseR * 1.48, ry: baseR * 0.44, tilt: -0.26 + Math.sin(t * 0.4) * 0.05, alpha: 0.42, dash: [6, 5] },
          { rx: baseR * 1.66, ry: baseR * 0.56, tilt: 0.34 - Math.cos(t * 0.3) * 0.05, alpha: 0.24, dash: [] },
        ];
        ringConfigs.forEach((ring, idx) => {
          ctx.save();
          ctx.translate(cx, cy);
          ctx.rotate(ring.tilt + angle * (idx === 0 ? 0.18 : -0.12));
          ctx.beginPath();
          ctx.ellipse(0, 0, ring.rx, ring.ry, 0, 0, Math.PI * 2);
          ctx.strokeStyle = `rgba(${r}, ${g}, ${b}, ${ring.alpha + lvl * 0.2})`;
          ctx.lineWidth = size > 150 ? 1.2 : 0.9;
          ctx.setLineDash(ring.dash);
          ctx.stroke();
          ctx.setLineDash([]);

          // Orbiting tracer dot
          const tracerAngle = t * (idx === 0 ? 1.25 : -0.95) * speedMult;
          const tx = Math.cos(tracerAngle) * ring.rx;
          const ty = Math.sin(tracerAngle) * ring.ry;
          ctx.beginPath();
          ctx.arc(tx, ty, size > 150 ? 3 : 2, 0, Math.PI * 2);
          ctx.fillStyle = `rgba(255, 255, 255, 0.92)`;
          ctx.fill();
          ctx.restore();
        });
      }

      // Soft luminous inner core sphere
      const coreGrad = ctx.createRadialGradient(cx - baseR * 0.2, cy - baseR * 0.2, 2, cx, cy, baseR);
      coreGrad.addColorStop(0, `rgba(255, 240, 248, ${0.42 + lvl * 0.2})`);
      coreGrad.addColorStop(0.55, `rgba(${r}, ${g}, ${b}, 0.28)`);
      coreGrad.addColorStop(1, `rgba(${r}, ${g}, ${b}, 0.05)`);
      ctx.fillStyle = coreGrad;
      ctx.beginPath();
      ctx.arc(cx, cy, baseR * 0.92, 0, Math.PI * 2);
      ctx.fill();

      // 3D rotated Fibonacci particles sorted back-to-front
      const cosY = Math.cos(angle);
      const sinY = Math.sin(angle);
      const cosX = Math.cos(0.32 + Math.sin(t * 0.35) * 0.12);
      const sinX = Math.sin(0.32 + Math.sin(t * 0.35) * 0.12);

      const projected = points.map((p) => {
        const wobble = st === 'speaking' || lvl > 0.05 ? 1 + Math.sin(t * 7 + p.phase) * (0.04 + lvl * 0.16) : 1;
        const px = p.x * wobble;
        const py = p.y * wobble;
        const pz = p.z * wobble;

        const rx = px * cosY - pz * sinY;
        const rz1 = px * sinY + pz * cosY;
        const ry = py * cosX - rz1 * sinX;
        const rz = py * sinX + rz1 * cosX;

        const depth = (rz + 1.8) / 2.8;
        return {
          sx: cx + rx * baseR,
          sy: cy + ry * baseR,
          z: rz,
          alpha: Math.max(0.14, Math.min(1, depth * 0.95)),
          r: (size < 50 ? 0.9 : 1.15) + depth * (size > 150 ? 1.8 : 1.1),
        };
      });

      projected.sort((a, bPt) => a.z - bPt.z);

      for (const pt of projected) {
        ctx.beginPath();
        ctx.arc(pt.sx, pt.sy, pt.r, 0, Math.PI * 2);
        const whiteMix = pt.z > 0.45 ? 0.55 : 0.12;
        const cr = Math.round(r + (255 - r) * whiteMix);
        const cg = Math.round(g + (255 - g) * whiteMix);
        const cb = Math.round(b + (255 - b) * whiteMix);
        ctx.fillStyle = `rgba(${cr}, ${cg}, ${cb}, ${pt.alpha})`;
        ctx.fill();
      }

      raf = requestAnimationFrame(draw);
    };

    raf = requestAnimationFrame(draw);
    return () => cancelAnimationFrame(raf);
  }, [size, showRings]);

  return (
    <canvas
      ref={canvasRef}
      style={{
        width: size,
        height: size,
        display: 'block',
        flexShrink: 0,
      }}
      aria-label={`JARVIS particle orb (${state})`}
    />
  );
}
