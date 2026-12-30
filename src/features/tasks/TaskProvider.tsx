"use client";
import { createContext, useContext, useEffect, useMemo, useState, useSyncExternalStore, type ReactNode } from "react";
import { createApprovalStore, type ApprovalRequest } from "../actions/approval-store";
import { createTaskStore, type TaskRecord, type TaskStatus } from "./task-store";

const EMPTY_TASKS: readonly TaskRecord[] = [];
const EMPTY_APPROVALS: readonly ApprovalRequest[] = [];

type TaskContextValue = Readonly<{
  tasks: readonly TaskRecord[];
  approvals: readonly ApprovalRequest[];
  storageReady: boolean;
  createTask: (title: string) => TaskRecord;
  transitionTask: (id: string, status: TaskStatus, message?: string) => boolean;
  appendTaskEvent: (id: string, message: string) => boolean;
  cancelTask: (id: string) => boolean;
  requestApproval: (input: { actionId: string; description: string; target: string }) => ApprovalRequest;
  approveApproval: (id: string) => boolean;
  rejectApproval: (id: string) => boolean;
  dismissApproval: (id: string) => boolean;
}>;

const TaskContext = createContext<TaskContextValue | null>(null);

export function TaskProvider({ children }: Readonly<{ children: ReactNode }>) {
  const [taskStore, setTaskStore] = useState(() => createTaskStore({ storage: null }));
  const [storageReady, setStorageReady] = useState(false);
  const [approvalStore] = useState(() => createApprovalStore());

  useEffect(() => {
    setTaskStore(createTaskStore());
    setStorageReady(true);
  }, []);

  const tasks = useSyncExternalStore(taskStore.subscribe, taskStore.getSnapshot, () => EMPTY_TASKS);
  const approvals = useSyncExternalStore(approvalStore.subscribe, approvalStore.getSnapshot, () => EMPTY_APPROVALS);

  const value = useMemo<TaskContextValue>(() => ({
    tasks,
    approvals,
    storageReady,
    createTask: taskStore.createTask,
    transitionTask: taskStore.transitionTask,
    appendTaskEvent: taskStore.appendEvent,
    cancelTask: taskStore.cancelTask,
    requestApproval: approvalStore.requestApproval,
    approveApproval: approvalStore.approve,
    rejectApproval: approvalStore.reject,
    dismissApproval: approvalStore.dismiss
  }), [tasks, approvals, storageReady, taskStore, approvalStore]);

  return <TaskContext.Provider value={value}>{children}</TaskContext.Provider>;
}

export function useTaskContext(): TaskContextValue {
  const value = useContext(TaskContext);
  if (!value) throw new Error("useTaskContext must be used inside TaskProvider.");
  return value;
}
