import {
  Background,
  BackgroundVariant,
  Controls,
  Handle,
  Position,
  ReactFlow,
  addEdge,
  useEdgesState,
  useNodesState,
  type Connection,
  type Edge,
  type Node,
  type NodeProps,
} from '@xyflow/react';
import '@xyflow/react/dist/style.css';
import {
  Calendar,
  FileText,
  Globe,
  Image,
  Mail,
  Monitor,
  PenLine,
  Play,
  Plus,
  Save,
  Search,
  Send,
  ShieldCheck,
  Sparkles,
  Trash2,
} from 'lucide-react';
import { useMemo, useState } from 'react';
import type { WorkflowItem, WorkflowNodeData, WorkflowRunItem } from '../types/jarvis';

interface WorkflowsViewProps {
  workflows: WorkflowItem[];
  runs: WorkflowRunItem[];
  activeNodeId: string | null;
  onSave: (wf: Partial<WorkflowItem>) => Promise<WorkflowItem | void>;
  onRun: (workflowId: string) => Promise<void>;
  onDelete: (workflowId: string) => Promise<void>;
}

const PALETTE_GROUPS = [
  {
    title: 'AI Agents',
    items: [
      { label: 'Research agent', kind: 'agent' as const, agent: 'researcher', subtitle: 'AGENT • WEB & SOURCES', icon: 'search' },
      { label: 'Image agent', kind: 'agent' as const, agent: 'image', subtitle: 'AGENT • VISUALS & ASSETS', icon: 'image' },
      { label: 'Copywriter', kind: 'agent' as const, agent: 'copywriter', subtitle: 'AGENT • DRAFT & COPY', icon: 'pen' },
      { label: 'Publisher', kind: 'agent' as const, agent: 'publisher', subtitle: 'AGENT • PUBLISH OUTPUT', icon: 'send' },
      { label: 'Assistant agent', kind: 'agent' as const, agent: 'general', subtitle: 'AGENT • COORDINATE', icon: 'sparkles' },
    ],
  },
  {
    title: 'Apps & Triggers',
    items: [
      { label: 'Gmail Trigger', kind: 'trigger' as const, app: 'gmail', subtitle: 'TRIGGER • WHEN YOU RUN IT', icon: 'mail' },
      { label: 'Google Calendar', kind: 'app' as const, app: 'google_calendar', subtitle: 'APP • CREATE EVENT', icon: 'calendar' },
      { label: 'Google Docs / Sheets', kind: 'app' as const, app: 'google_docs', subtitle: 'APP • SAVE SUMMARY', icon: 'doc' },
      { label: 'Instagram Post', kind: 'app' as const, app: 'instagram', subtitle: 'APP • SOCIAL PUBLISH', icon: 'image' },
      { label: 'Web Browser', kind: 'app' as const, app: 'browser', subtitle: 'PLAYWRIGHT / BROWSERBASE', icon: 'globe' },
      { label: 'Windows OS Action', kind: 'os' as const, app: 'windows_os', subtitle: 'OS • UIA / WINDOW CONTROL', icon: 'monitor' },
      { label: 'Ask before publishing', kind: 'approval' as const, app: 'approval', subtitle: 'GATE • HUMAN CONFIRM', icon: 'shield' },
    ],
  },
];

function nodeGlyph(kind: string, label: string) {
  const low = label.toLowerCase();
  if (kind === 'approval') return <ShieldCheck size={17} color="#f59e0b" />;
  if (kind === 'os' || low.includes('windows')) return <Monitor size={17} color="var(--accent)" />;
  if (low.includes('gmail') || low.includes('mail')) return <Mail size={17} color="#ea4335" />;
  if (low.includes('calendar')) return <Calendar size={17} color="#3b82f6" />;
  if (low.includes('doc') || low.includes('sheet')) return <FileText size={17} color="#10b981" />;
  if (low.includes('image') || low.includes('instagram')) return <Image size={17} color="var(--accent)" />;
  if (low.includes('research')) return <Search size={17} color="var(--accent)" />;
  if (low.includes('copy')) return <PenLine size={17} color="var(--accent)" />;
  if (low.includes('publish')) return <Send size={17} color="var(--accent)" />;
  if (low.includes('web') || low.includes('browser')) return <Globe size={17} color="#06b6d4" />;
  return <Sparkles size={17} color="var(--accent)" />;
}

export function WorkflowsView({ workflows, runs, activeNodeId, onSave, onRun, onDelete }: WorkflowsViewProps) {
  const initialWf = workflows[0] || null;
  const [selectedId, setSelectedId] = useState<string | null>(initialWf?.id || null);
  const [wfName, setWfName] = useState<string>(initialWf?.name || 'Untitled workflow');
  const [askBeforePublishing, setAskBeforePublishing] = useState<boolean>(initialWf?.ask_before_publishing ?? true);
  const [scheduleCron, setScheduleCron] = useState<string>(initialWf?.schedule_cron || '');
  const [paletteQuery, setPaletteQuery] = useState('');
  const [saving, setSaving] = useState(false);

  const [nodes, setNodes, onNodesChange] = useNodesState<Node<WorkflowNodeData>>(
    (initialWf?.nodes || []).map((n) => ({ ...n, type: 'jarvisNode' }))
  );
  const [edges, setEdges, onEdgesChange] = useEdgesState<Edge>(initialWf?.edges || []);

  const nodeTypes = useMemo(
    () => ({
      jarvisNode: ({ id, data }: NodeProps<Node<WorkflowNodeData>>) => {
        const isActive = activeNodeId === id;
        return (
          <div className={`jarvis-flow-node ${isActive ? 'active' : ''} ${data.kind === 'approval' ? 'approval' : ''}`}>
            <Handle type="target" position={Position.Top} style={{ background: 'var(--accent)', width: 8, height: 8 }} />
            <div
              style={{
                width: 34,
                height: 34,
                borderRadius: 10,
                background: 'var(--accent-soft)',
                display: 'flex',
                alignItems: 'center',
                justifyContent: 'center',
                flexShrink: 0,
              }}
            >
              {nodeGlyph(data.kind, data.label)}
            </div>
            <div style={{ minWidth: 0 }}>
              <div style={{ fontWeight: 700, fontSize: 13 }}>{data.label}</div>
              <div style={{ fontFamily: 'var(--font-mono)', fontSize: 9.5, color: 'var(--text-muted)', letterSpacing: '0.04em' }}>
                {data.subtitle}
              </div>
            </div>
            <Handle type="source" position={Position.Bottom} style={{ background: '#10b981', width: 8, height: 8 }} />
          </div>
        );
      },
    }),
    [activeNodeId]
  );

  const loadWorkflow = (wf: WorkflowItem) => {
    setSelectedId(wf.id);
    setWfName(wf.name);
    setAskBeforePublishing(wf.ask_before_publishing);
    setScheduleCron(wf.schedule_cron || '');
    setNodes(wf.nodes.map((n) => ({ ...n, type: 'jarvisNode' })));
    setEdges(wf.edges);
  };

  const addPaletteNode = (item: (typeof PALETTE_GROUPS)[number]['items'][number]) => {
    const newId = `node_${Date.now().toString(36)}`;
    const yOffset = nodes.length * 95 + 60;
    const newNode: Node<WorkflowNodeData> = {
      id: newId,
      type: 'jarvisNode',
      position: { x: 240 + (nodes.length % 2) * 80, y: Math.min(520, yOffset) },
      data: {
        label: item.label,
        kind: item.kind,
        subtitle: item.subtitle,
        app: 'app' in item ? item.app : undefined,
        agent: 'agent' in item ? item.agent : undefined,
      },
    };
    const last = nodes[nodes.length - 1];
    setNodes((prev) => [...prev, newNode]);
    if (last) {
      setEdges((prev) => [...prev, { id: `e_${last.id}_${newId}`, source: last.id, target: newId, animated: true }]);
    }
  };

  const handleConnect = (params: Connection) => {
    setEdges((eds) => addEdge({ ...params, animated: true }, eds));
  };

  const handleSaveAndRun = async (shouldRun: boolean, asTemplate = false) => {
    setSaving(true);
    try {
      const saved = await onSave({
        id: asTemplate ? undefined : selectedId || undefined,
        name: wfName.trim() || 'Untitled workflow',
        is_template: asTemplate,
        ask_before_publishing: askBeforePublishing,
        schedule_cron: scheduleCron,
        nodes: nodes.map((n) => ({ id: n.id, type: 'jarvisNode', position: n.position, data: n.data })),
        edges: edges.map((e) => ({ id: e.id, source: e.source, target: e.target, animated: true })),
      });
      const targetId = saved?.id || selectedId;
      if (saved?.id) setSelectedId(saved.id);
      if (shouldRun && targetId) {
        await onRun(targetId);
      }
    } finally {
      setSaving(false);
    }
  };

  return (
    <div style={{ display: 'flex', flexDirection: 'column', flex: 1, minHeight: 0 }}>
      <header className="topbar">
        <div className="topbar-title-group">
          <h1 className="topbar-title">Workflows / Builder</h1>
          <span className="topbar-kicker">
            {nodes.length} STEPS • {askBeforePublishing ? 'ASK BEFORE PUBLISHING' : 'AUTO PUBLISH'}
          </span>
        </div>
        <div className="topbar-actions" style={{ flexWrap: 'wrap' }}>
          <button
            className={`pill-btn ${askBeforePublishing ? 'live' : ''}`}
            onClick={() => setAskBeforePublishing((v) => !v)}
            title="Pause at publish/external nodes for human approval"
          >
            <ShieldCheck size={14} /> {askBeforePublishing ? 'Ask before publishing' : 'Auto-run'}
          </button>
          <button className="pill-btn" onClick={() => { setSelectedId(null); setWfName('Untitled workflow'); setNodes([]); setEdges([]); }}>
            <Trash2 size={14} /> Clear
          </button>
          <button className="pill-btn" disabled={saving} onClick={() => void handleSaveAndRun(false, true)}>
            <Save size={14} /> Save template
          </button>
          <button
            id="btn-workflow-run"
            className="pill-btn primary"
            disabled={saving || nodes.length === 0}
            onClick={() => void handleSaveAndRun(true, false)}
          >
            <Play size={14} /> Create &amp; run
          </button>
        </div>
      </header>

      <div className="workflow-shell">
        {/* Left Palette */}
        <aside className="workflow-palette">
          <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between' }}>
            <span className="topbar-kicker" style={{ fontWeight: 700, color: 'var(--text-primary)' }}>
              Nodes
            </span>
            <button
              className="pill-btn"
              style={{ padding: '4px 9px', fontSize: 11 }}
              onClick={() => { setSelectedId(null); setWfName('New workflow'); setNodes([]); setEdges([]); }}
            >
              <Plus size={12} /> New
            </button>
          </div>

          <input
            className="input"
            placeholder="Search apps and agents..."
            value={paletteQuery}
            onChange={(e) => setPaletteQuery(e.target.value)}
          />

          <input
            className="input"
            placeholder="Workflow title"
            value={wfName}
            onChange={(e) => setWfName(e.target.value)}
          />

          {PALETTE_GROUPS.map((group) => {
            const filtered = group.items.filter(
              (it) =>
                !paletteQuery.trim() ||
                it.label.toLowerCase().includes(paletteQuery.toLowerCase()) ||
                it.subtitle.toLowerCase().includes(paletteQuery.toLowerCase())
            );
            if (!filtered.length) return null;
            return (
              <div key={group.title} style={{ display: 'flex', flexDirection: 'column', gap: 6 }}>
                <span className="topbar-kicker" style={{ marginTop: 4 }}>
                  {group.title}
                </span>
                {filtered.map((item) => (
                  <button
                    key={item.label}
                    onClick={() => addPaletteNode(item)}
                    style={{
                      display: 'flex',
                      alignItems: 'center',
                      gap: 10,
                      padding: '9px 10px',
                      borderRadius: 11,
                      border: '1px solid var(--border-subtle)',
                      background: 'var(--bg-surface)',
                      textAlign: 'left',
                      fontSize: 12.5,
                      fontWeight: 600,
                    }}
                  >
                    {nodeGlyph(item.kind, item.label)}
                    <div style={{ minWidth: 0 }}>
                      <div>{item.label}</div>
                      <div style={{ fontSize: 10, color: 'var(--text-muted)', fontFamily: 'var(--font-mono)' }}>
                        Click to add
                      </div>
                    </div>
                  </button>
                ))}
              </div>
            );
          })}

          {/* Saved workflows & templates */}
          <div style={{ display: 'flex', flexDirection: 'column', gap: 6, marginTop: 8 }}>
            <span className="topbar-kicker">Templates &amp; Saved ({workflows.length})</span>
            {workflows.map((wf) => (
              <div
                key={wf.id}
                style={{
                  display: 'flex',
                  alignItems: 'center',
                  gap: 6,
                  padding: '8px 10px',
                  borderRadius: 10,
                  border: `1px solid ${selectedId === wf.id ? 'var(--accent)' : 'var(--border-subtle)'}`,
                  background: selectedId === wf.id ? 'var(--accent-soft)' : 'var(--bg-surface)',
                }}
              >
                <button
                  onClick={() => loadWorkflow(wf)}
                  style={{ flex: 1, background: 'none', border: 'none', textAlign: 'left', padding: 0, fontSize: 12, fontWeight: 600 }}
                >
                  <div>{wf.name}</div>
                  <div style={{ fontSize: 10, color: 'var(--text-muted)', fontFamily: 'var(--font-mono)' }}>
                    {wf.is_template ? 'TEMPLATE' : wf.last_status.toUpperCase()} · {wf.nodes.length} nodes
                  </div>
                </button>
                {!wf.is_template && (
                  <button
                    onClick={() => void onDelete(wf.id)}
                    style={{ background: 'none', border: 'none', color: 'var(--text-muted)', padding: 4 }}
                    title="Delete workflow"
                  >
                    <Trash2 size={13} />
                  </button>
                )}
              </div>
            ))}
          </div>

          {runs.length > 0 && (
            <div style={{ display: 'flex', flexDirection: 'column', gap: 6, marginTop: 8 }}>
              <span className="topbar-kicker">Recent Runs</span>
              {runs.slice(0, 4).map((r) => (
                <div
                  key={r.id}
                  style={{
                    padding: '7px 10px',
                    borderRadius: 10,
                    background: 'var(--bg-surface)',
                    border: '1px solid var(--border-subtle)',
                    fontSize: 11.5,
                  }}
                >
                  <div style={{ fontWeight: 600 }}>{r.workflow_name}</div>
                  <div style={{ fontFamily: 'var(--font-mono)', fontSize: 10, color: r.status === 'completed' ? '#10b981' : '#f59e0b' }}>
                    {r.status.toUpperCase()}
                  </div>
                </div>
              ))}
            </div>
          )}
        </aside>

        {/* Right Dotted Flow Canvas */}
        <div className="workflow-canvas-wrap">
          <ReactFlow
            nodes={nodes}
            edges={edges}
            onNodesChange={onNodesChange}
            onEdgesChange={onEdgesChange}
            onConnect={handleConnect}
            nodeTypes={nodeTypes}
            fitView
            fitViewOptions={{ padding: 0.24 }}
          >
            <Background variant={BackgroundVariant.Dots} gap={22} size={1.4} color="var(--dot-grid)" />
            <Controls />
          </ReactFlow>
        </div>
      </div>
    </div>
  );
}
