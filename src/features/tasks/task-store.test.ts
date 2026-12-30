import { describe, expect, it } from "vitest";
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

  it("supports queued, running, awaiting approval, completed, failed and cancelled states", () => {
    const store = createTaskStore({
      storage: new MemoryStorage(),
      now: () => 500,
      createId: () => "task-main"
    });
    const completed = store.createTask("Run approved task");
    expect(store.transitionTask(completed.id, "running")).toBe(true);
    expect(store.transitionTask(completed.id, "awaiting_approval")).toBe(true);
    expect(store.transitionTask(completed.id, "running")).toBe(true);
    expect(store.transitionTask(completed.id, "completed")).toBe(true);

    const failed = store.createTask("Fail task");
    expect(store.transitionTask(failed.id, "running")).toBe(true);
    expect(store.transitionTask(failed.id, "failed")).toBe(true);

    const cancelled = store.createTask("Cancel task");
    expect(store.cancelTask(cancelled.id)).toBe(true);

    const statuses: TaskStatus[] = store.listTasks().map((task) => task.status);
    expect(statuses).toContain("queued");
    expect(statuses).toContain("running");
    expect(statuses).toContain("awaiting_approval");
    expect(statuses).toContain("completed");
    expect(statuses).toContain("failed");
    expect(statuses).toContain("cancelled");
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
});
