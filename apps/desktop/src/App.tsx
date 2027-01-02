import { useCallback, useEffect, useState } from 'react';
import { ActivityDrawer } from './components/ActivityDrawer';
import { ApprovalBanner } from './components/ApprovalBanner';
import { OverviewModal } from './components/OverviewModal';
import { Sidebar } from './components/Sidebar';
import { useVoiceSession } from './hooks/useVoiceSession';
import { api, createEventSocket } from './services/api';
import type {
  ActivityItem,
  AgentInfo,
  ApprovalItem,
  ConnectorApp,
  ConversationItem,
  FileItem,
  JarvisSettings,
  McpServerItem,
  MessageItem,
  MetricsSummary,
  NavTab,
  NetworkSnapshot,
  PreservedCapabilities,
  SystemTelemetry,
  ThemeMode,
  WorkflowItem,
  WorkflowRunItem,
} from './types/jarvis';
import { AccountView } from './views/AccountView';
import { AssistantView } from './views/AssistantView';
import { ConnectionsView } from './views/ConnectionsView';
import { DashboardView } from './views/DashboardView';
import { FilesView } from './views/FilesView';
import { NetworkView } from './views/NetworkView';
import { TalkView } from './views/TalkView';
import { WorkflowsView } from './views/WorkflowsView';

const DEFAULT_SETTINGS: JarvisSettings = {
  theme_mode: 'hybrid',
  accent: 'magenta',
  voice_engine: 'gemini_live',
  voice_model: 'gemini-3.1-flash-live-preview',
  voice_name: 'Kore',
  wake_word_enabled: false,
  ask_before_publishing: true,
  poll_interval_seconds: 30,
  supabase_sync_enabled: false,
  composio_enabled: false,
  browserbase_enabled: false,
  os_permission_mode: 'ask_per_app',
  user_greeting_name: 'Operator',
};

const DEFAULT_AGENTS: AgentInfo[] = [
  { id: 'image', title: 'Image agent', description: '', role: 'Visuals, prompts & media assets', icon: 'image', tools: [], status: 'ready', current_task: '' },
  { id: 'copywriter', title: 'Copywriter', description: '', role: 'Emails, captions & executive briefs', icon: 'pen', tools: [], status: 'ready', current_task: '' },
  { id: 'researcher', title: 'Research agent', description: '', role: 'Deep web search & verified reports', icon: 'search', tools: [], status: 'ready', current_task: '' },
  { id: 'publisher', title: 'Publisher', description: '', role: 'Cross-app publishing with approvals', icon: 'send', tools: [], status: 'ready', current_task: '' },
  { id: 'general', title: 'Assistant agent', description: '', role: 'Voice, Windows OS & task coordination', icon: 'sparkles', tools: [], status: 'ready', current_task: '' },
];

const DEFAULT_NETWORK: NetworkSnapshot = {
  live: true,
  active_links: 6,
  total_links: 13,
  total_catalog_apps: 153,
  total_connected_apps: 6,
  nodes: [],
  last_synced_at: Date.now() / 1000,
};

const LIGHT_IN_HYBRID: Set<NavTab> = new Set(['workflows', 'connections', 'files']);

export default function App() {
  const [activeTab, setActiveTab] = useState<NavTab>('network');
  const [showOverview, setShowOverview] = useState(true);
  const [showActivity, setShowActivity] = useState(false);
  const [engineOnline, setEngineOnline] = useState(false);

  const [settings, setSettings] = useState<JarvisSettings>(DEFAULT_SETTINGS);
  const [agents, setAgents] = useState<AgentInfo[]>(DEFAULT_AGENTS);
  const [network, setNetwork] = useState<NetworkSnapshot>(DEFAULT_NETWORK);
  const [apps, setApps] = useState<ConnectorApp[]>([]);
  const [categories, setCategories] = useState<string[]>([]);
  const [mcpServers, setMcpServers] = useState<McpServerItem[]>([]);
  const [metrics, setMetrics] = useState<MetricsSummary>({
    conversations: 1,
    messages: 1,
    workflows: 3,
    workflow_runs: 0,
    files: 0,
    pending_approvals: 0,
    mcp_servers: 0,
    active_connections: 6,
  });
  const [telemetry, setTelemetry] = useState<SystemTelemetry>({
    os: 'Windows',
    os_release: '11',
    machine: 'x86_64',
    python: '3.12',
    cpu_percent: 0,
    ram_percent: 0,
    ram_used_gb: 0,
    ram_total_gb: 0,
    disk_percent: 0,
    psutil_available: false,
    windows_native: true,
    timestamp: Date.now() / 1000,
  });
  const [capabilities, setCapabilities] = useState<PreservedCapabilities>({
    actions_count: 28,
    actions: [],
    plugins_count: 17,
    plugins: [],
    providers: [],
    features: {},
  });
  const [approvals, setApprovals] = useState<ApprovalItem[]>([]);
  const [activityItems, setActivityItems] = useState<ActivityItem[]>([]);
  const [workflows, setWorkflows] = useState<WorkflowItem[]>([]);
  const [runs, setRuns] = useState<WorkflowRunItem[]>([]);
  const [files, setFiles] = useState<FileItem[]>([]);
  const [conversations, setConversations] = useState<ConversationItem[]>([]);
  const [activeConvId, setActiveConvId] = useState<string>('conv_welcome');
  const [messages, setMessages] = useState<MessageItem[]>([]);
  const [selectedAgentId, setSelectedAgentId] = useState<string>('general');
  const [pulsingNodeId, setPulsingNodeId] = useState<string | null>(null);
  const [activeWorkflowNodeId, setActiveWorkflowNodeId] = useState<string | null>(null);
  const [errorToast, setErrorToast] = useState<string | null>(null);

  const reportError = useCallback((label: string, err: unknown) => {
    const msg = err instanceof Error ? err.message : String(err);
    setErrorToast(`${label}: ${msg}`);
  }, []);

  const handleVoiceUtterance = useCallback(
    async (text: string) => {
      try {
        const res = await api.chat(activeConvId, text, selectedAgentId);
        setMessages((prev) => [...prev, res.user, res.assistant]);
        return res.assistant.content;
      } catch {
        return 'Engine bridge is offline. Start engine/run_bridge.py to execute live commands.';
      }
    },
    [activeConvId, selectedAgentId]
  );

  const voice = useVoiceSession(handleVoiceUtterance);

  // Apply accent CSS variable set
  useEffect(() => {
    document.documentElement.setAttribute('data-accent', settings.accent);
  }, [settings.accent]);

  const loadAll = useCallback(async () => {
    try {
      const ov = await api.overview();
      setEngineOnline(true);
      setAgents(ov.agents);
      setNetwork(ov.network);
      setMetrics(ov.metrics);
      setTelemetry(ov.telemetry);
      setCapabilities(ov.capabilities);
      setApprovals(ov.pending_approvals);
      setSettings((prev) => ({
        ...prev,
        ...ov.settings,
        theme_mode: (ov.settings.theme_mode as ThemeMode) || 'hybrid',
      }));

      const [connRes, wfRes, fileRes, convRes, actRes] = await Promise.all([
        api.connections(),
        api.workflows(),
        api.files(),
        api.conversations(),
        api.activity(60),
      ]);
      setApps(connRes.apps);
      setCategories(connRes.categories);
      setMcpServers(connRes.mcp_servers);
      setWorkflows(wfRes.workflows);
      setRuns(wfRes.runs);
      setFiles(fileRes);
      setConversations(convRes);
      setActivityItems(actRes);

      if (convRes.length > 0) {
        const cid = convRes[0].id;
        setActiveConvId(cid);
        setMessages(await api.messages(cid));
      }
    } catch {
      setEngineOnline(false);
    }
  }, []);

  useEffect(() => {
    void loadAll();
    const disconnectWs = createEventSocket((ev) => {
      if (ev.type === 'snapshot') {
        setEngineOnline(true);
        if (ev.payload.agents) setAgents(ev.payload.agents);
        if (ev.payload.network) setNetwork(ev.payload.network);
        if (ev.payload.metrics) setMetrics(ev.payload.metrics);
        if (ev.payload.telemetry) setTelemetry(ev.payload.telemetry);
        if (ev.payload.pending_approvals) setApprovals(ev.payload.pending_approvals);
      } else if (ev.type === 'heartbeat') {
        setTelemetry(ev.payload);
      } else if (ev.type === 'agent.state') {
        setAgents((prev) => prev.map((a) => (a.id === ev.payload.id ? { ...a, ...ev.payload } : a)));
      } else if (ev.type === 'connections.synced') {
        setNetwork(ev.payload);
      } else if (ev.type === 'network.pulse') {
        setPulsingNodeId(ev.payload.app_id || null);
        window.setTimeout(() => setPulsingNodeId(null), 1600);
      } else if (ev.type === 'workflow.node.active') {
        setActiveWorkflowNodeId(ev.payload.node_id || null);
      } else if (ev.type === 'workflow.run.completed' || ev.type === 'workflow.run.paused') {
        setActiveWorkflowNodeId(null);
        void api.workflows().then((r) => {
          setWorkflows(r.workflows);
          setRuns(r.runs);
        });
        void api.activity(60).then(setActivityItems);
      } else if (ev.type === 'approval.requested') {
        setApprovals((prev) => [ev.payload, ...prev.filter((p) => p.id !== ev.payload.id)]);
      } else if (ev.type === 'approval.resolved') {
        setApprovals((prev) => prev.filter((p) => p.id !== ev.payload.id));
      } else if (ev.type === 'connection.updated') {
        void api.connections().then((c) => {
          setApps(c.apps);
          setMcpServers(c.mcp_servers);
        });
        void api.network().then(setNetwork);
      }
    });
    return disconnectWs;
  }, [loadAll]);

  const selectConversation = async (id: string) => {
    setActiveConvId(id);
    try {
      setMessages(await api.messages(id));
    } catch {
      /* offline */
    }
  };

  const handleNewConversation = async () => {
    setShowOverview(false);
    setActiveTab('assistant');
    try {
      const conv = await api.createConversation(`Session ${conversations.length + 1}`, selectedAgentId);
      setConversations((prev) => [conv, ...prev]);
      setActiveConvId(conv.id);
      setMessages([]);
    } catch {
      /* offline */
    }
  };

  const handleSendMessage = async (content: string) => {
    try {
      const res = await api.chat(activeConvId, content, selectedAgentId);
      setMessages((prev) => [...prev, res.user, res.assistant]);
      void api.activity(60).then(setActivityItems);
    } catch (err) {
      reportError('Chat request failed', err);
    }
  };

  const handleToggleConnect = async (app: ConnectorApp) => {
    try {
      if (app.status === 'connected') {
        await api.disconnectApp(app.id);
      } else {
        await api.connectApp(app.id);
      }
      const [c, net] = await Promise.all([api.connections(), api.network()]);
      setApps(c.apps);
      setNetwork(net);
    } catch (err) {
      reportError(`Connection update failed (${app.name})`, err);
    }
  };

  const handleSync = async () => {
    try {
      const net = await api.syncConnections();
      setNetwork(net);
      const c = await api.connections();
      setApps(c.apps);
      void api.activity(60).then(setActivityItems);
    } catch (err) {
      reportError('Sync failed', err);
    }
  };

  const handleResolveApproval = async (id: string, approved: boolean) => {
    try {
      await api.resolveApproval(id, approved);
      setApprovals((prev) => prev.filter((a) => a.id !== id));
      void api.activity(60).then(setActivityItems);
    } catch (err) {
      reportError('Approval update failed', err);
    }
  };

  const handleUpdateSettings = async (updates: Partial<JarvisSettings>) => {
    setSettings((prev) => ({ ...prev, ...updates }));
    try {
      const saved = await api.updateSettings(updates);
      setSettings((prev) => ({ ...prev, ...saved }));
    } catch {
      /* offline */
    }
  };

  const handleCycleTheme = () => {
    const order: ThemeMode[] = ['hybrid', 'dark', 'light'];
    const next = order[(order.indexOf(settings.theme_mode) + 1) % order.length];
    void handleUpdateSettings({ theme_mode: next });
  };

  // Resolve active surface theme class (Hybrid mirrors reference video: dark AI core + light productivity views)
  const isLightSurface =
    settings.theme_mode === 'light' ||
    (settings.theme_mode === 'hybrid' && LIGHT_IN_HYBRID.has(activeTab));

  return (
    <div className={`app-shell ${isLightSurface ? 'theme-light' : 'theme-dark'}`}>
      <Sidebar
        activeTab={activeTab}
        onSelectTab={setActiveTab}
        onNewConversation={() => void handleNewConversation()}
        onOpenOverview={() => setShowOverview(true)}
        orbState={voice.orbState}
        accent={settings.accent}
        themeMode={settings.theme_mode}
        onCycleTheme={handleCycleTheme}
        engineOnline={engineOnline}
        activeLinks={network.active_links}
        totalLinks={network.total_links}
        pendingApprovals={approvals.length}
      />

      <main className="main-stage">
        {errorToast && (
          <div className="error-toast" role="alert">
            <span>{errorToast}</span>
            <button className="pill-btn" style={{ padding: '4px 10px', fontSize: 11 }} onClick={() => setErrorToast(null)}>
              Dismiss
            </button>
          </div>
        )}
        <ApprovalBanner approvals={approvals} onResolve={(id, ok) => void handleResolveApproval(id, ok)} />

        {activeTab === 'network' && (
          <NetworkView
            network={network}
            orbState={voice.orbState}
            accent={settings.accent}
            pulsingNodeId={pulsingNodeId}
            onSync={() => void handleSync()}
            onOpenActivity={() => setShowActivity(true)}
            onNavigate={setActiveTab}
            onToggleConnect={(app) => void handleToggleConnect(app)}
          />
        )}

        {activeTab === 'dashboard' && (
          <DashboardView metrics={metrics} telemetry={telemetry} capabilities={capabilities} />
        )}

        {activeTab === 'talk' && (
          <TalkView
            active={voice.active}
            muted={voice.muted}
            orbState={voice.orbState}
            audioLevel={voice.audioLevel}
            accent={settings.accent}
            voiceModel={`${settings.voice_engine} · ${settings.voice_name}`}
            transcript={voice.transcript}
            error={voice.error}
            onStart={() => void voice.start()}
            onStop={voice.stop}
            onToggleMute={() => voice.setMuted((m) => !m)}
            onSendUtterance={(txt) => void voice.sendSimulatedVoice(txt)}
          />
        )}

        {activeTab === 'workflows' && (
          <WorkflowsView
            workflows={workflows}
            runs={runs}
            activeNodeId={activeWorkflowNodeId}
            onSave={async (wf) => {
              try {
                const saved = await api.saveWorkflow(wf);
                const res = await api.workflows();
                setWorkflows(res.workflows);
                setRuns(res.runs);
                return saved;
              } catch (err) {
                reportError('Saving workflow failed', err);
              }
            }}
            onRun={async (id) => {
              try {
                await api.runWorkflow(id);
                const res = await api.workflows();
                setWorkflows(res.workflows);
                setRuns(res.runs);
              } catch (err) {
                reportError('Running workflow failed', err);
              }
            }}
            onDelete={async (id) => {
              try {
                await api.deleteWorkflow(id);
                const res = await api.workflows();
                setWorkflows(res.workflows);
                setRuns(res.runs);
              } catch (err) {
                reportError('Deleting workflow failed', err);
              }
            }}
          />
        )}

        {activeTab === 'files' && (
          <FilesView
            files={files}
            onUpload={async (file) => {
              await api.uploadFile(file);
              setFiles(await api.files());
            }}
            onDelete={async (id) => {
              await api.deleteFile(id);
              setFiles(await api.files());
            }}
            onNavigate={setActiveTab}
          />
        )}

        {activeTab === 'connections' && (
          <ConnectionsView
            apps={apps}
            categories={categories}
            mcpServers={mcpServers}
            onSync={handleSync}
            onToggleConnect={handleToggleConnect}
            onAddMcp={async (payload) => {
              await api.addMcp(payload);
              setMcpServers((await api.connections()).mcp_servers);
            }}
            onDeleteMcp={async (id) => {
              await api.deleteMcp(id);
              setMcpServers((await api.connections()).mcp_servers);
            }}
          />
        )}

        {activeTab === 'assistant' && (
          <AssistantView
            conversations={conversations}
            activeConversationId={activeConvId}
            messages={messages}
            agents={agents}
            selectedAgentId={selectedAgentId}
            onSelectConversation={(id) => void selectConversation(id)}
            onSelectAgent={setSelectedAgentId}
            onSendMessage={handleSendMessage}
            onOsAction={async (action, target) => {
              await api.osAction(action, target);
              setApprovals(await api.approvals('pending'));
            }}
          />
        )}

        {activeTab === 'account' && (
          <AccountView settings={settings} onUpdateSettings={handleUpdateSettings} />
        )}
      </main>

      <OverviewModal
        open={showOverview}
        onClose={() => setShowOverview(false)}
        greetingName={settings.user_greeting_name}
        agents={agents}
        orbState={voice.orbState}
        accent={settings.accent}
        onLaunchAgent={(agentId, tab) => {
          setSelectedAgentId(agentId);
          setActiveTab(tab);
          setShowOverview(false);
        }}
      />

      <ActivityDrawer open={showActivity} onClose={() => setShowActivity(false)} items={activityItems} />
    </div>
  );
}
