import { createElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it } from "vitest";
import { AppShell } from "./AppShell";
import { OverviewPanel } from "../dashboard/OverviewPanel";
import { TaskProvider } from "@/features/tasks/TaskProvider";

describe("AppShell", () => {
  it("renders all seven primary navigation destinations and the overview panels", () => {
    const markup = renderToStaticMarkup(
      createElement(TaskProvider, {
        children: createElement(AppShell, {
          children: createElement(OverviewPanel)
        })
      })
    );

    for (const label of [
      "Overview",
      "Agents",
      "Workflows",
      "Connections",
      "Tasks",
      "History",
      "Settings"
    ]) {
      expect(markup).toContain(label);
    }

    expect(markup).toContain("JARVIS orb");
    expect(markup).toContain("Agent status");
    expect(markup).toContain("Task queue");
    expect(markup).toContain("Recent activity");
    expect(markup).toContain("module-state--unpaired");
    expect(markup).toContain("Not paired");
  });
});
