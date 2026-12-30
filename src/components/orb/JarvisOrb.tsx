import { ORB_STATE_DETAILS, type OrbState } from "./OrbState";

export function JarvisOrb({ state }: Readonly<{ state: OrbState }>) {
  const details = ORB_STATE_DETAILS[state];
  return (
    <div className={`jarvis-orb jarvis-orb--${state}`}>
      <div className="orb-visual" data-state={state} role="img" aria-label={`JARVIS orb ${details.label.toLowerCase()}`}>
        <span className="orb-ring orb-ring--outer" />
        <span className="orb-ring orb-ring--middle" />
        <span className="orb-ring orb-ring--inner" />
        <span className="orb-core" />
        <span className="orb-core-glint" />
      </div>
      <div className="orb-readout">
        <span className="orb-readout__eyebrow">JARVIS CORE</span>
        <strong>{details.label}</strong>
        <span className="orb-readout__caption">{details.caption}</span>
      </div>
    </div>
  );
}
