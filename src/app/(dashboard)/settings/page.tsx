import { CompanionSettings } from "@/features/companion/CompanionSettings";

export default function SettingsPage() {
  return (
    <div className="workspace-page">
      <header className="page-heading">
        <div>
          <span className="page-eyebrow">JARVIS / PREFERENCES</span>
          <h1>Settings</h1>
          <p>Configure the assistant, voice experience, and local Windows companion.</p>
        </div>
        <span className="workspace-badge">LOCAL SETUP</span>
      </header>
      <CompanionSettings />
      <section className="workspace-empty-card settings-placeholder">
        <h2>Gemini configuration</h2>
        <p>The Gemini API key and text/Live model settings remain server-side in the local environment file. They are not displayed or stored in the browser.</p>
      </section>
    </div>
  );
}
