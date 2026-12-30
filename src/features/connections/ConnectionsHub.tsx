"use client";

import { useTaskContext } from "@/features/tasks/TaskProvider";

type ConnectionsHubProps = Readonly<{
  geminiTextConfigured: boolean;
  geminiLiveConfigured: boolean;
}>;

type ConnectionCardProps = Readonly<{
  title: string;
  eyebrow: string;
  status: string;
  detail: string;
  statusTone: "ready" | "warning" | "offline" | "planned";
}>;

function ConnectionCard({ title, eyebrow, status, detail, statusTone }: ConnectionCardProps) {
  return (
    <article className={`connection-card connection-card--${statusTone}`}>
      <div className="connection-card__top">
        <span className="connection-card__eyebrow">{eyebrow}</span>
        <span className={`connection-card__status connection-card__status--${statusTone}`}>{status}</span>
      </div>
      <h3>{title}</h3>
      <p>{detail}</p>
    </article>
  );
}

export function ConnectionsHub({ geminiTextConfigured, geminiLiveConfigured }: ConnectionsHubProps) {
  const { companionState } = useTaskContext();

  const companionStatus = companionState === "connected"
    ? { status: "Paired", tone: "ready" as const, detail: "The local Windows companion authenticated successfully." }
    : companionState === "connecting"
      ? { status: "Connecting", tone: "warning" as const, detail: "Checking the local Windows service." }
      : companionState === "disconnected"
        ? { status: "Offline", tone: "offline" as const, detail: "The paired Windows companion is unreachable." }
        : companionState === "error"
          ? { status: "Needs attention", tone: "offline" as const, detail: "The companion pairing check failed." }
          : { status: "Not paired", tone: "warning" as const, detail: "Pair your Windows companion in Settings to enable local app actions." };

  const planned = [
    { title: "Google Workspace", detail: "Calendar, Drive, Gmail and Docs connectors are not configured in JARVIS yet." },
    { title: "Slack", detail: "Workspace messages and channels will require a dedicated connector and authorization." },
    { title: "Notion", detail: "Pages and databases will require a dedicated connector and authorization." },
    { title: "GitHub", detail: "Repository operations from JARVIS will require their own scoped integration." }
  ];

  return (
    <div className="connections-hub">
      <header className="page-heading">
        <div>
          <span className="page-eyebrow">JARVIS / CONNECTIONS</span>
          <h1>Connections hub</h1>
          <p>Manage the services JARVIS can use. Only configured services and paired devices are shown as available.</p>
        </div>
        <span className="workspace-badge">ACCESS OVERVIEW</span>
      </header>

      <section className="connections-section" aria-labelledby="core-connections-heading">
        <div className="connections-section__heading">
          <div><span className="panel-eyebrow">CORE INTELLIGENCE</span><h2 id="core-connections-heading">JARVIS core</h2></div>
          <span className="panel-indicator">3 SERVICES</span>
        </div>
        <div className="connections-grid">
          <ConnectionCard
            title="Gemini text"
            eyebrow="REASONING ENGINE"
            status={geminiTextConfigured ? "Configured" : "Needs setup"}
            statusTone={geminiTextConfigured ? "ready" : "warning"}
            detail={geminiTextConfigured
              ? "Server-side API key and text model are configured. This does not guarantee the next API request will succeed."
              : "Add GEMINI_API_KEY and GEMINI_TEXT_MODEL to the server environment."}
          />
          <ConnectionCard
            title="Gemini Live voice"
            eyebrow="REAL-TIME VOICE"
            status={geminiLiveConfigured ? "Configured" : "Needs setup"}
            statusTone={geminiLiveConfigured ? "ready" : "warning"}
            detail={geminiLiveConfigured
              ? "Server-side Live session configuration is present. Start a voice session to test the real connection."
              : "Configure the Gemini API key and Live model to enable voice sessions."}
          />
          <ConnectionCard
            title="Windows companion"
            eyebrow="LOCAL COMPUTER"
            status={companionStatus.status}
            statusTone={companionStatus.tone}
            detail={companionStatus.detail}
          />
        </div>
      </section>

      <section className="connections-section" aria-labelledby="planned-connections-heading">
        <div className="connections-section__heading">
          <div><span className="panel-eyebrow">EXPAND JARVIS</span><h2 id="planned-connections-heading">Planned integrations</h2></div>
          <span className="panel-indicator">NOT CONNECTED</span>
        </div>
        <p className="connections-section__intro">
          These providers are shown as future integration targets only. They do not have credentials, permissions, or working connectors in this build yet.
        </p>
        <div className="connections-grid connections-grid--planned">
          {planned.map((provider) => (
            <ConnectionCard
              key={provider.title}
              title={provider.title}
              eyebrow="FUTURE CONNECTOR"
              status="Planned"
              statusTone="planned"
              detail={provider.detail}
            />
          ))}
        </div>
      </section>

      <section className="connection-security-note">
        <span className="connection-security-note__mark">i</span>
        <p>JARVIS never displays API keys or pairing tokens here. The Gemini key stays on the server; the Windows companion token stays in the current browser session and is sent only to the local companion.</p>
      </section>
    </div>
  );
}
