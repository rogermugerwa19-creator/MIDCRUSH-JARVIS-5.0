export type NavTab =
  | 'network'
  | 'dashboard'
  | 'talk'
  | 'workflows'
  | 'files'
  | 'connections'
  | 'assistant'
  | 'account';

export type ThemeMode = 'hybrid' | 'dark' | 'light';
export type AccentTheme = 'magenta' | 'cyan' | 'emerald';
export type OrbState = 'idle' | 'listening' | 'thinking' | 'speaking' | 'working';

export interface AgentInfo {
  id: string;
  title: string;
  description: string;
  role: string;
  icon: string;
  tools: string[];
  status: 'ready' | 'working' | 'waiting' | 'error';
  current_task: string;
}

export interface ConnectorApp {
  id: string;
  name: string;
  category: string;
  backend: 'native' | 'native_plugin' | 'mcp_or_composio' | 'oauth_aggregator';
  plugin?: string;
  plugin_present?: boolean;
  network_node?: boolean;
  description: string;
  status: 'connected' | 'disconnected' | 'error';
  item_count: number;
  account_label: string;
  last_synced_at: number | null;
}

export interface NetworkSnapshot {
  live: boolean;
  active_links: number;
  total_links: number;
  total_catalog_apps: number;
  total_connected_apps: number;
  nodes: ConnectorApp[];
  last_synced_at: number;
}

export interface SystemTelemetry {
  os: string;
  os_release: string;
  machine: string;
  python: string;
  cpu_percent: number;
  ram_percent: number;
  ram_used_gb: number;
  ram_total_gb: number;
  disk_percent: number;
  psutil_available: boolean;
  windows_native: boolean;
  timestamp: number;
}

export interface PreservedCapabilities {
  actions_count: number;
  actions: string[];
  plugins_count: number;
  plugins: string[];
  providers: string[];
  features: Record<string, boolean>;
}

export interface MetricsSummary {
  conversations: number;
  messages: number;
  workflows: number;
  workflow_runs: number;
  files: number;
  pending_approvals: number;
  mcp_servers: number;
  active_connections: number;
}

export interface ApprovalItem {
  id: string;
  kind: string;
  title: string;
  summary: string;
  target: string;
  status: 'pending' | 'approved' | 'denied';
  payload: Record<string, unknown>;
  created_at: number;
  resolved_at: number | null;
}

export interface ActivityItem {
  id: string;
  category: string;
  source: string;
  title: string;
  detail: string;
  status: string;
  created_at: number;
}

export interface ConversationItem {
  id: string;
  title: string;
  agent_id: string;
  message_count: number;
  created_at: number;
  updated_at: number;
}

export interface MessageItem {
  id: string;
  conversation_id: string;
  role: 'user' | 'assistant' | 'system';
  content: string;
  agent_id?: string;
  tool_calls?: Array<{ tool: string; status: string; note?: string }>;
  created_at: number;
}

export interface WorkflowNodeData extends Record<string, unknown> {
  label: string;
  kind: 'trigger' | 'agent' | 'app' | 'os' | 'approval';
  subtitle: string;
  app?: string;
  agent?: string;
}

export interface WorkflowItem {
  id: string;
  name: string;
  description: string;
  category: string;
  is_template: boolean;
  ask_before_publishing: boolean;
  schedule_cron: string;
  enabled: boolean;
  nodes: Array<{ id: string; type?: string; position: { x: number; y: number }; data: WorkflowNodeData }>;
  edges: Array<{ id: string; source: string; target: string; animated?: boolean }>;
  last_run_at: number | null;
  last_status: string;
}

export interface WorkflowRunItem {
  id: string;
  workflow_id: string;
  workflow_name: string;
  status: string;
  current_node_id: string | null;
  output_summary: string;
  started_at: number;
  finished_at: number | null;
}

export interface FileItem {
  id: string;
  name: string;
  mime_type: string;
  size_bytes: number;
  stored_path: string;
  summary: string;
  tags: string[];
  created_at: number;
}

export interface McpServerItem {
  id: string;
  name: string;
  transport: string;
  command_or_url: string;
  args: string[];
  enabled: boolean;
  status: string;
  tool_count: number;
}

export interface JarvisSettings {
  theme_mode: ThemeMode;
  accent: AccentTheme;
  voice_engine: string;
  voice_model: string;
  voice_name: string;
  wake_word_enabled: boolean;
  ask_before_publishing: boolean;
  poll_interval_seconds: number;
  supabase_sync_enabled: boolean;
  composio_enabled: boolean;
  browserbase_enabled: boolean;
  os_permission_mode: string;
  user_greeting_name: string;
}

export interface OverviewPayload {
  greeting_name: string;
  agents: AgentInfo[];
  network: NetworkSnapshot;
  metrics: MetricsSummary;
  telemetry: SystemTelemetry;
  capabilities: PreservedCapabilities;
  pending_approvals: ApprovalItem[];
  settings: JarvisSettings;
}
