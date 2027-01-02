import { FileText, Image as ImageIcon, Trash2, UploadCloud, Workflow } from 'lucide-react';
import { useRef, useState } from 'react';
import type { FileItem, NavTab } from '../types/jarvis';

interface FilesViewProps {
  files: FileItem[];
  onUpload: (file: File) => Promise<void>;
  onDelete: (id: string) => Promise<void>;
  onNavigate: (tab: NavTab) => void;
}

function formatSize(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(2)} MB`;
}

export function FilesView({ files, onUpload, onDelete, onNavigate }: FilesViewProps) {
  const inputRef = useRef<HTMLInputElement | null>(null);
  const [dragging, setDragging] = useState(false);

  const handleFiles = async (list: FileList | null) => {
    if (!list) return;
    for (const f of Array.from(list)) {
      await onUpload(f);
    }
  };

  return (
    <div style={{ display: 'flex', flexDirection: 'column', flex: 1, minHeight: 0 }}>
      <header className="topbar">
        <div className="topbar-title-group">
          <h1 className="topbar-title">Files</h1>
          <span className="topbar-kicker">Local Vault · {files.length} files stored</span>
        </div>
        <div className="topbar-actions">
          <button className="pill-btn primary" onClick={() => inputRef.current?.click()}>
            <UploadCloud size={14} /> Upload File
          </button>
          <input
            ref={inputRef}
            type="file"
            multiple
            hidden
            onChange={(e) => void handleFiles(e.target.files)}
          />
        </div>
      </header>

      <div className="view-scroll" style={{ display: 'flex', flexDirection: 'column', gap: 18 }}>
        <div
          onDragOver={(e) => {
            e.preventDefault();
            setDragging(true);
          }}
          onDragLeave={() => setDragging(false)}
          onDrop={(e) => {
            e.preventDefault();
            setDragging(false);
            void handleFiles(e.dataTransfer.files);
          }}
          onClick={() => inputRef.current?.click()}
          style={{
            border: `2px dashed ${dragging ? 'var(--accent)' : 'var(--border-strong)'}`,
            borderRadius: 18,
            padding: '38px 24px',
            textAlign: 'center',
            background: dragging ? 'var(--accent-soft)' : 'var(--bg-surface)',
            cursor: 'pointer',
          }}
        >
          <UploadCloud size={34} color="var(--accent)" style={{ marginBottom: 10 }} />
          <div style={{ fontWeight: 700, fontSize: 15 }}>Drop images, PDFs, Docs, or spreadsheets</div>
          <div style={{ fontSize: 12.5, color: 'var(--text-muted)', marginTop: 4 }}>
            Stored locally in `engine/uploads/` and ready for Copywriter, Image, and Publisher workflows.
          </div>
        </div>

        <div className="grid-3">
          {files.map((f) => {
            const isImg = f.mime_type.startsWith('image/');
            return (
              <div key={f.id} className="card" style={{ display: 'flex', flexDirection: 'column', gap: 10 }}>
                <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', gap: 8 }}>
                  <div style={{ display: 'flex', alignItems: 'center', gap: 8, minWidth: 0 }}>
                    {isImg ? <ImageIcon size={18} color="var(--accent)" /> : <FileText size={18} color="var(--accent)" />}
                    <span style={{ fontWeight: 600, fontSize: 13.5, overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>
                      {f.name}
                    </span>
                  </div>
                  <button className="pill-btn danger" style={{ padding: '4px 7px' }} onClick={() => void onDelete(f.id)}>
                    <Trash2 size={12} />
                  </button>
                </div>
                <div style={{ fontFamily: 'var(--font-mono)', fontSize: 11, color: 'var(--text-muted)' }}>
                  {formatSize(f.size_bytes)} · {f.mime_type}
                </div>
                <div style={{ fontSize: 12, color: 'var(--text-secondary)' }}>{f.summary}</div>
                <button className="pill-btn" style={{ justifyContent: 'center' }} onClick={() => onNavigate('workflows')}>
                  <Workflow size={13} /> Use in Workflow
                </button>
              </div>
            );
          })}
        </div>
      </div>
    </div>
  );
}
