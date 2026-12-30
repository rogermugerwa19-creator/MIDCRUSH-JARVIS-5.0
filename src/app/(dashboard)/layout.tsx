import type { ReactNode } from "react";
import { AppShell } from "@/components/shell/AppShell";
import { TaskProvider } from "@/features/tasks/TaskProvider";

export default function DashboardLayout({ children }: Readonly<{ children: ReactNode }>) {
  return (
    <TaskProvider>
      <AppShell>{children}</AppShell>
    </TaskProvider>
  );
}
