import { createElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it } from "vitest";
import { JarvisOrb } from "./JarvisOrb";
import type { OrbState } from "./OrbState";

describe("JarvisOrb", () => {
  it.each<OrbState>(["idle", "listening", "thinking", "speaking", "error"])(
    "renders the %s state from its typed state prop",
    (state) => {
      const markup = renderToStaticMarkup(
        createElement(JarvisOrb, { state })
      );

      expect(markup).toContain(`data-state="${state}"`);
      expect(markup).toContain("JARVIS orb");
      expect(markup).toContain(state);
    }
  );
});
