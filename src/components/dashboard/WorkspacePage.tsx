import { CircleDashed } from "lucide-react";

type WorkspacePageProps = Readonly<{
  eyebrow: string;
  title: string;
  description: string;
  emptyTitle: string;
  emptyDescription: string;
}>;

export function WorkspacePage({ eyebrow, title, description, emptyTitle, emptyDescription }: WorkspacePageProps) {
  return (
    <div className="workspace-page">
      <header className="page-heading">
        <div><span className="page-eyebrow">{eyebrow}</span><h1>{title}</h1><p>{description}</p></div>
        <span className="workspace-badge">MODULE PREVIEW</span>
      </header>
      <section className="workspace-empty-card">
        <span className="workspace-empty-icon"><CircleDashed size={29} strokeWidth={1.4} aria-hidden="true" /></span>
        <h2>{emptyTitle}</h2>
        <p>{emptyDescription}</p>
      </section>
    </div>
  );
}
