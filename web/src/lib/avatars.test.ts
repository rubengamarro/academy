import { describe, expect, it } from "vitest";
import { formatAvatar, parseAvatar } from "./avatars";

describe("avatars", () => {
  it("round-trips animal and color", () => {
    expect(parseAvatar(formatAvatar({ animal: "🐼", color: "sky" }))).toEqual({ animal: "🐼", color: "sky" });
  });

  it("falls back to safe defaults", () => {
    expect(parseAvatar("")).toEqual({ animal: "🦊", color: "grape" });
    expect(parseAvatar("🐸|neon")).toEqual({ animal: "🐸", color: "grape" });
  });
});
