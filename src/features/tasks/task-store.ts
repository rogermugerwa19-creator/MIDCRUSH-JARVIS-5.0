export type TaskStatus = "queued" | "running" | "awaiting_approval" | "completed" | "failed" | "cancelled";
export type TaskEventKind = "created" | "progress" | "status";
export type TaskEvent = Readonly<{ id: string; kind: TaskEventKind; message: string; createdAt: number }>;
export type TaskRecord = Readonly<{ id: string; title: string; status: TaskStatus; createdAt: number; updatedAt: number; events: readonly TaskEvent[] }>;
export interface StorageLike { getItem(key: string): string | null; setItem(key: string, value: string): void; removeItem(key: string): void; }
export const TASK_STORAGE_KEY = "midcrush-jarvis.task-store.v1";
const TERMINAL_STATUSES = new Set<TaskStatus>(["completed", "failed", "cancelled"]);
const ALLOWED_TRANSITIONS: Record<TaskStatus, readonly TaskStatus[]> = {
  queued: ["running", "failed", "cancelled"],
  running: ["awaiting_approval", "completed", "failed", "cancelled"],
  awaiting_approval: ["running", "completed", "failed", "cancelled"],
  completed: [], failed: [], cancelled: []
};
type TaskStoreOptions = Readonly<{ storage?: StorageLike | null; now?: () => number; createId?: () => string }>;

function defaultId(): string {
  if (typeof crypto !== "undefined" && "randomUUID" in crypto) return crypto.randomUUID();
  return `task-${Date.now()}-${Math.random().toString(36).slice(2)}`;
}
function resolveStorage(value: StorageLike | null | undefined): StorageLike | null {
  if (value !== undefined) return value;
  if (typeof window === "undefined") return null;

  try {
    return window.localStorage;
  } catch {
    // Some browser privacy modes block access to the storage property itself.
    return null;
  }
}
function isTaskStatus(value: unknown): value is TaskStatus {
  return typeof value === "string" && ["queued", "running", "awaiting_approval", "completed", "failed", "cancelled"].includes(value);
}
function isStoredTask(value: unknown): value is TaskRecord {
  if (typeof value !== "object" || value === null) return false;
  const task = value as Record<string, unknown>;
  return typeof task.id === "string" && typeof task.title === "string" && isTaskStatus(task.status)
    && typeof task.createdAt === "number" && typeof task.updatedAt === "number"
    && Array.isArray(task.events) && task.events.every((event) => {
      if (typeof event !== "object" || event === null) return false;
      const item = event as Record<string, unknown>;
      return typeof item.id === "string" && ["created", "progress", "status"].includes(String(item.kind))
        && typeof item.message === "string" && typeof item.createdAt === "number";
    });
}
function cloneTask(task: TaskRecord): TaskRecord {
  return { ...task, events: task.events.map((event) => ({ ...event })) };
}
function loadTasks(storage: StorageLike | null): TaskRecord[] {
  if (!storage) return [];
  try {
    const raw = storage.getItem(TASK_STORAGE_KEY);
    if (!raw) return [];
    const parsed: unknown = JSON.parse(raw);
    if (typeof parsed !== "object" || parsed === null || !("version" in parsed) || parsed.version !== 1
      || !("tasks" in parsed) || !Array.isArray(parsed.tasks) || !parsed.tasks.every(isStoredTask)) return [];
    return parsed.tasks.map((task) => cloneTask(task));
  } catch { return []; }
}

export function createTaskStore(options: TaskStoreOptions = {}) {
  const storage = resolveStorage(options.storage);
  const now = options.now ?? Date.now;
  const createId = options.createId ?? defaultId;
  let tasks = loadTasks(storage);
  let snapshot = sortTasks(tasks);
  const listeners = new Set<() => void>();

  function sortTasks(records: TaskRecord[]): TaskRecord[] {
    return [...records].sort((left, right) => right.createdAt - left.createdAt);
  }
  function persist(): void {
    try { storage?.setItem(TASK_STORAGE_KEY, JSON.stringify({ version: 1, tasks })); } catch { /* keep in-memory task state */ }
  }
  function publish(): void {
    snapshot = sortTasks(tasks);
    persist();
    for (const listener of listeners) listener();
  }
  function getTask(id: string): TaskRecord | undefined {
    const task = tasks.find((item) => item.id === id);
    return task ? cloneTask(task) : undefined;
  }
  function updateTask(id: string, update: (task: TaskRecord) => TaskRecord): boolean {
    const index = tasks.findIndex((item) => item.id === id);
    if (index < 0) return false;
    tasks[index] = update(tasks[index]);
    publish();
    return true;
  }
  function appendEvent(id: string, message: string): boolean {
    const cleanMessage = message.trim();
    if (!cleanMessage) return false;
    const timestamp = now();
    return updateTask(id, (task) => ({
      ...task, updatedAt: timestamp,
      events: [...task.events, { id: `${task.id}-event-${task.events.length + 1}`, kind: "progress", message: cleanMessage, createdAt: timestamp }]
    }));
  }
  function transitionTask(id: string, status: TaskStatus, message?: string): boolean {
    const current = tasks.find((item) => item.id === id);
    if (!current || !ALLOWED_TRANSITIONS[current.status].includes(status)) return false;
    const timestamp = now();
    return updateTask(id, (task) => ({
      ...task, status, updatedAt: timestamp,
      events: [...task.events, {
        id: `${task.id}-event-${task.events.length + 1}`,
        kind: "status",
        message: message?.trim() || `Task status changed to ${status.replaceAll("_", " ")}.`,
        createdAt: timestamp
      }]
    }));
  }
  function createTask(title: string): TaskRecord {
    const cleanTitle = title.trim();
    if (!cleanTitle) throw new Error("A task title is required.");
    const timestamp = now();
    const id = createId();
    const task: TaskRecord = {
      id, title: cleanTitle, status: "queued", createdAt: timestamp, updatedAt: timestamp,
      events: [{ id: `${id}-event-1`, kind: "created", message: "Task queued.", createdAt: timestamp }]
    };
    tasks = [...tasks, task];
    publish();
    return cloneTask(task);
  }
  function cancelTask(id: string): boolean {
    const task = tasks.find((item) => item.id === id);
    if (!task || TERMINAL_STATUSES.has(task.status)) return false;
    return transitionTask(id, "cancelled", "Task cancelled by the user.");
  }

  return {
    subscribe(listener: () => void) { listeners.add(listener); return () => listeners.delete(listener); },
    getSnapshot(): readonly TaskRecord[] { return snapshot; },
    listTasks: () => snapshot.map(cloneTask),
    getTask,
    createTask,
    transitionTask,
    appendEvent,
    cancelTask
  };
}
