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
  NetworkSnapshot,
  OverviewPayload,
  WorkflowItem,
  WorkflowRunItem,
} from '../types/jarvis';

const API_BASE =
  (import.meta as unknown as { env?: { VITE_API_BASE?: string } }).env?.VITE_API_BASE || '';

async function req<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${API_BASE}${path}`, {
    ...init,
    headers: {
      ...(init?.body instanceof FormData ? {} : { 'Content-Type': 'application/json' }),
      ...(init?.headers || {}),
    },
  });
  if (!res.ok) {
    const text = await res.text().catch(() => res.statusText);
    throw new Error(`${res.status} ${text}`);
  }
  return res.json() as Promise<T>;
}

export const api = {
  health: () => req<{ status: string; version: string }>('/api/health'),
  overview: () => req<OverviewPayload>('/api/overview'),
  agents: () => req<AgentInfo[]>('/api/agents'),
  network: () => req<NetworkSnapshot>('/api/network'),
  connections: (search = '', category = '') =>
    req<{
      categories: string[];
      apps: ConnectorApp[];
      mcp_servers: McpServerItem[];
      total_catalog: number;
    }>(`/api/connections?search=${encodeURIComponent(search)}&category=${encodeURIComponent(category)}`),
  syncConnections: () => req<NetworkSnapshot>('/api/connections/sync', { method: 'POST' }),
  connectApp: (appId: string, accountLabel = '') =>
    req<ConnectorApp>(`/api/connections/${appId}/connect`, {
      method: 'POST',
      body: JSON.stringify({ account_label: accountLabel }),
    }),
  disconnectApp: (appId: string) =>
    req<ConnectorApp>(`/api/connections/${appId}/disconnect`, { method: 'POST' }),
  addMcp: (payload: { name: string; transport: string; command_or_url: string; args?: string[] }) =>
    req<McpServerItem>('/api/mcp', { method: 'POST', body: JSON.stringify(payload) }),
  deleteMcp: (serverId: string) => req<{ deleted: boolean }>(`/api/mcp/${serverId}`, { method: 'DELETE' }),
  conversations: () => req<ConversationItem[]>('/api/conversations'),
  createConversation: (title: string, agentId = 'general') =>
    req<ConversationItem>('/api/conversations', {
      method: 'POST',
      body: JSON.stringify({ title, agent_id: agentId }),
    }),
  messages: (conversationId: string) => req<MessageItem[]>(`/api/conversations/${conversationId}/messages`),
  chat: (conversationId: string, content: string, agentId = 'general') =>
    req<{ user: MessageItem; assistant: MessageItem }>('/api/chat', {
      method: 'POST',
      body: JSON.stringify({ conversation_id: conversationId, content, agent_id: agentId }),
    }),
  workflows: () => req<{ workflows: WorkflowItem[]; runs: WorkflowRunItem[] }>('/api/workflows'),
  saveWorkflow: (wf: Partial<WorkflowItem>) =>
    req<WorkflowItem>('/api/workflows', { method: 'POST', body: JSON.stringify(wf) }),
  deleteWorkflow: (id: string) => req<{ deleted: boolean }>(`/api/workflows/${id}`, { method: 'DELETE' }),
  runWorkflow: (id: string) => req<WorkflowRunItem>(`/api/workflows/${id}/run`, { method: 'POST' }),
  approvals: (status = 'pending') => req<ApprovalItem[]>(`/api/approvals?status=${status}`),
  resolveApproval: (id: string, approved: boolean) =>
    req<ApprovalItem>(`/api/approvals/${id}/resolve`, {
      method: 'POST',
      body: JSON.stringify({ approved }),
    }),
  files: () => req<FileItem[]>('/api/files'),
  uploadFile: (file: File) => {
    const fd = new FormData();
    fd.append('file', file);
    return req<FileItem>('/api/files/upload', { method: 'POST', body: fd });
  },
  deleteFile: (id: string) => req<{ deleted: boolean }>(`/api/files/${id}`, { method: 'DELETE' }),
  activity: (limit = 60) => req<ActivityItem[]>(`/api/activity?limit=${limit}`),
  updateSettings: (updates: Partial<JarvisSettings>) =>
    req<JarvisSettings>('/api/settings', { method: 'PATCH', body: JSON.stringify({ updates }) }),
  osAction: (action: string, target = '', params: Record<string, unknown> = {}) =>
    req<{ status: string; approval: ApprovalItem }>('/api/system/action', {
      method: 'POST',
      body: JSON.stringify({ action, target, params }),
    }),
  providerKeysStatus: () =>
    req<{
      gemini: boolean;
      openai: boolean;
      composio: boolean;
      browserbase: boolean;
      supabase: boolean;
      dpapi_available: boolean;
    }>('/api/providers/keys'),
  saveProviderKeys: (payload: {
    gemini_api_key?: string;
    openai_api_key?: string;
    composio_api_key?: string;
    browserbase_api_key?: string;
    supabase_url?: string;
    supabase_anon_key?: string;
  }) =>
    req<{
      saved: string[];
      status: {
        gemini: boolean;
        openai: boolean;
        composio: boolean;
        browserbase: boolean;
        supabase: boolean;
        dpapi_available: boolean;
      };
    }>('/api/providers/keys', { method: 'POST', body: JSON.stringify(payload) }),
};

export function createEventSocket(onEvent: (event: { type: string; payload: any; timestamp: number }) => void): () => void {
  const proto = window.location.protocol === 'https:' ? 'wss:' : 'ws:';
  const host = API_BASE ? new URL(API_BASE).host : window.location.host;
  let closed = false;
  let ws: WebSocket | null = null;
  let timer: number | undefined;

  const connect = () => {
    if (closed) return;
    try {
      ws = new WebSocket(`${proto}//${host}/ws`);
      ws.onmessage = (ev) => {
        try {
          onEvent(JSON.parse(ev.data));
        } catch {
          // ignore malformed frame
        }
      };
      ws.onclose = () => {
        if (!closed) {
          timer = window.setTimeout(connect, 3500);
        }
      };
      ws.onerror = () => {
        ws?.close();
      };
    } catch {
      timer = window.setTimeout(connect, 4000);
    }
  };

  connect();
  return () => {
    closed = true;
    if (timer) window.clearTimeout(timer);
    ws?.close();
  };
}
