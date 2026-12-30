import { describe, expect, it, vi } from "vitest";
import {
  createTaskStore,
  type StorageLike,
  type TaskStatus
} from "./task-store";

class MemoryStorage implements StorageLike {
  private readonly values = new Map<string, string>();

  getItem(key: string): string | null {
    return this.values.get(key) ?? null;
  }

  setItem(key: string, value: string): void {
    this.values.set(key, value);
  }

  removeItem(key: string): void {
    this.values.delete(key);
  }
}

describe("task store", () => {
  it("creates queued tasks and returns stable newest-first ordering", () => {
    let now = 100;
    let id = 0;
    const store = createTaskStore({
      storage: new MemoryStorage(),
      now: () => now,
      createId: () => `task-${++id}`
    });

    const older = store.createTask("Open Notepad");
    now = 200;
    const newer = store.createTask("Open Calculator");

    expect(older.status).toBe("queued");
    expect(newer.status).toBe("queued");
    expect(store.listTasks().map((task) => task.id)).toEqual(["task-2", "task-1"]);
  });

  it("represents each lifecycle status on a separate task record", () => {
    const store = createTaskStore({
      storage: new MemoryStorage(),
      now: () => 500,
      createId: (() => {
        let id = 0;
        return () => `task-state-${++id}`;
      })()
    });

    const queued = store.createTask("Queued task");
    const running = store.createTask("Running task");
    store.transitionTask(running.id, "running");

    const awaiting = store.createTask("Approval task");
    store.transitionTask(awaiting.id, "running");
    store.transitionTask(awaiting.id, "awaiting_approval");

    const completed = store.createTask("Completed task");
    store.transitionTask(completed.id, "running");
    store.transitionTask(completed.id, "completed");

    const failed = store.createTask("Failed task");
    store.transitionTask(failed.id, "running");
    store.transitionTask(failed.id, "failed");

    const cancelled = store.createTask("Cancelled task");
    store.cancelTask(cancelled.id);

    const statuses: TaskStatus[] = store.listTasks().map((task) => task.status);
    expect(statuses).toEqual(expect.arrayContaining([
      "queued",
      "running",
      "awaiting_approval",
      "completed",
      "failed",
      "cancelled"
    ]));
  });

  it("records progress events and updates timestamps", () => {
    let now = 1000;
    const store = createTaskStore({
      storage: new MemoryStorage(),
      now: () => now,
      createId: () => "task-progress"
    });
    const task = store.createTask("Open a supported app");
    now = 1100;
    expect(store.appendEvent(task.id, "Checking the local companion.")).toBe(true);
    const updated = store.getTask(task.id);

    expect(updated?.updatedAt).toBe(1100);
    expect(updated?.events.at(-1)?.message).toBe("Checking the local companion.");
  });

  it("cancels queued and running tasks but not terminal tasks", () => {
    const store = createTaskStore({
      storage: new MemoryStorage(),
      createId: () => "task-cancel"
    });
    const task = store.createTask("Cancelable task");
    expect(store.cancelTask(task.id)).toBe(true);
    expect(store.getTask(task.id)?.status).toBe("cancelled");
    expect(store.cancelTask(task.id)).toBe(false);
  });

  it("persists a versioned task snapshot and reloads it", () => {
    const storage = new MemoryStorage();
    const first = createTaskStore({
      storage,
      now: () => 900,
      createId: () => "task-persist"
    });
    first.createTask("Persist this task");

    const second = createTaskStore({ storage });
    expect(second.getTask("task-persist")?.title).toBe("Persist this task");
    expect(storage.getItem("midcrush-jarvis.task-store.v1")).toContain('"version":1');
  });

  it("ignores malformed or unsupported stored data", () => {
    const storage = new MemoryStorage();
    storage.setItem("midcrush-jarvis.task-store.v1", JSON.stringify({
      version: 999,
      tasks: [{ id: "bad" }]
    }));

    const store = createTaskStore({ storage });
    expect(store.listTasks()).toEqual([]);
  });

  it("rejects invalid state transitions and unknown task IDs", () => {
    const store = createTaskStore({ storage: new MemoryStorage(), createId: () => "task-invalid" });
    const task = store.createTask("Terminal task");
    expect(store.transitionTask(task.id, "completed")).toBe(false);
    expect(store.transitionTask("missing", "running")).toBe(false);
  });

  it("keeps in-memory tasks working when the browser blocks localStorage access", () => {
    vi.stubGlobal("window", {
      get localStorage() {
        throw new Error("Storage access is denied.");
      }
    });

    try {
      const store = createTaskStore();
      const task = store.createTask("Keep the dashboard responsive");
      expect(store.getTask(task.id)?.title).toBe("Keep the dashboard responsive");
      expect(store.transitionTask(task.id, "running")).toBe(true);
      expect(store.getTask(task.id)?.status).toBe("running");
    } finally {
      vi.unstubAllGlobals();
    }
  });

});
