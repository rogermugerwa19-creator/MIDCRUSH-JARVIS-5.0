"use client";

import { useEffect, useState } from "react";
import { CheckCircle2, Circle, Laptop, Link2, LoaderCircle, Unplug } from "lucide-react";
import {
  checkCompanionStatus,
  openCompanionApp,
  type CompanionApp,
  type CompanionState
} from "./companion-client";
import type { AppId } from "./types";
import { useTaskContext } from "../tasks/TaskProvider";

const statusLabels: Record<CompanionState, string> = {
  unpaired: "Unpaired",
  connecting: "Connecting",
  connected: "Connected",
  disconnected: "Not reachable",
  error: "Needs attention"
};

export function CompanionSettings() {
  const [tokenInput, setTokenInput] = useState("");
  const { companionToken: token, setCompanionToken: setToken, companionState: status, setCompanionState: setStatus, storageReady, createTask, transitionTask, appendTaskEvent } = useTaskContext();
  const [message, setMessage] = useState("Checking the local Windows companion…");
  const [apps, setApps] = useState<CompanionApp[]>([]);
  const [busyApp, setBusyApp] = useState<AppId | null>(null);
  const [lastAction, setLastAction] = useState("");

  useEffect(() => {
    let active = true;
    void checkCompanionStatus({ token }).then((result) => {
      if (!active) return;
      setStatus(result.state);
      setMessage(result.message);
      setApps(result.apps);
    });
    return () => {
      active = false;
    };
  }, [token, setStatus]);

  async function connect() {
    const candidate = tokenInput.trim();
    if (!candidate) return;
    setStatus("connecting");
    setMessage("Checking the pairing token…");
    const result = await checkCompanionStatus({ token: candidate });
    setStatus(result.state);
    setMessage(result.message);
    setApps(result.apps);
    if (result.state === "connected") {
      setToken(candidate);
    } else {
      setToken("");
      setLastAction("");
    }
  }

  function disconnect() {
    setToken("");
    setTokenInput("");
    setApps([]);
    setStatus("unpaired");
    setMessage("The pairing token was cleared from this dashboard session.");
    setLastAction("");
  }

  async function openApp(app: CompanionApp) {
    const appId = app.id as AppId;
    const task = createTask(`Open ${app.name}`);
    transitionTask(task.id, "running");
    appendTaskEvent(task.id, "Sending an allowlisted app request to the local companion.");
    setBusyApp(appId);
    setLastAction("");

    try {
      const result = await openCompanionApp({ appId, token });
      const detail = result.status === "already_running"
        ? `${app.name} is already running.`
        : `${app.name} was opened by the Windows companion.`;
      appendTaskEvent(task.id, detail);
      transitionTask(task.id, "completed", detail);
      setLastAction(detail);
    } catch (error) {
      const detail = error instanceof Error
        ? error.message
        : "The companion could not open the selected app.";
      appendTaskEvent(task.id, detail);
      transitionTask(task.id, "failed", detail);
      setLastAction(detail);
    } finally {
      setBusyApp(null);
    }
  }

  return (
    <section className="companion-settings panel-card" aria-labelledby="companion-settings-heading">
      <div className="panel-heading">
        <div>
          <span className="panel-eyebrow">LOCAL WINDOWS BRIDGE</span>
          <h2 id="companion-settings-heading">Windows companion</h2>
        </div>
        <span className={`companion-state-pill companion-state-pill--${status}`}>
          {status === "connected"
            ? <CheckCircle2 size={13} aria-hidden="true" />
            : status === "connecting"
              ? <LoaderCircle size={13} aria-hidden="true" />
              : <Circle size={11} aria-hidden="true" />}
          {statusLabels[status]}
        </span>
      </div>

      <p className="companion-settings__description">
        Pair this dashboard with the local Windows service. The token stays in dashboard memory while you move between pages; it is cleared on refresh or when you disconnect.
      </p>

      <div className="companion-pairing-row">
        <label className="companion-pairing-field">
          <span>One-time pairing token</span>
          <input
            type="password"
            autoComplete="off"
            value={tokenInput || token}
            onChange={(event) => setTokenInput(event.target.value)}
            placeholder="Paste the token shown by the Windows companion"
            aria-label="Companion pairing token"
          />
        </label>
        <button
          type="button"
          className="companion-button companion-button--primary"
          onClick={() => void connect()}
          disabled={!token.trim() || status === "connecting"}
        >
          {status === "connecting" ? "Checking…" : "Connect"}
          <Link2 size={14} aria-hidden="true" />
        </button>
      </div>

      <div className="companion-settings__footer">
        <p role={status === "error" ? "alert" : "status"}>{message}</p>
        {status === "connected" && (
          <button type="button" className="companion-button companion-button--quiet" onClick={disconnect}>
            <Unplug size={14} aria-hidden="true" />
            Disconnect
          </button>
        )}
      </div>

      {status === "connected" && (
        <div className="companion-apps" aria-labelledby="companion-apps-heading">
          <div className="companion-apps__heading">
            <div>
              <span className="panel-eyebrow">ALLOWLISTED APPLICATIONS</span>
              <h3 id="companion-apps-heading">Available on this PC</h3>
            </div>
            <Laptop size={17} aria-hidden="true" />
          </div>
          {apps.map((app) => (
            <div className="companion-app-row" key={app.id}>
              <span>
                <strong>{app.name}</strong>
                <small>{app.running ? "Currently running" : "Not running"}</small>
              </span>
              <button
                type="button"
                className="companion-button"
                onClick={() => void openApp(app)}
                disabled={busyApp !== null || !storageReady}
              >
                {busyApp === app.id ? "Opening…" : app.running ? "Already running" : `Open ${app.name}`}
              </button>
            </div>
          ))}
        </div>
      )}

      {lastAction && <p className="companion-action-message" role="status">{lastAction}</p>}
      <p className="companion-settings__note">
        Only Notepad, Calculator, and the default browser are available in this first release. JARVIS cannot submit shell commands or arbitrary executable paths to this service.
      </p>
    </section>
  );
}
