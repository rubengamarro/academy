import { describe, expect, it } from "vitest";
import { applyCorrections, buildSegments, countWords } from "./highlight";

const text = "Yesterday I go home and I eat pizza.";
const go = { start: 12, end: 14, correction: "went" };
const eat = { start: 26, end: 29, correction: "ate" };

describe("buildSegments", () => {
  it("splits plain text and mistakes, keeping each error's index", () => {
    expect(buildSegments(text, [eat, go])).toEqual([
      { text: "Yesterday I ", error: null },
      { text: "go", error: 1 },
      { text: " home and I ", error: null },
      { text: "eat", error: 0 },
      { text: " pizza.", error: null },
    ]);
  });

  it("ignores errors that were not found or overlap", () => {
    const notFound = { start: -1, end: -1, correction: "x" };
    const overlapping = { start: 13, end: 18, correction: "x" };
    expect(buildSegments(text, [go, notFound, overlapping]).filter((s) => s.error !== null)).toHaveLength(1);
  });
});

describe("applyCorrections", () => {
  it("replaces every mistake", () => {
    expect(applyCorrections(text, [go, eat])).toBe("Yesterday I went home and I ate pizza.");
  });
});

describe("countWords", () => {
  it("counts words ignoring extra spaces", () => {
    expect(countWords("  one two\nthree ")).toBe(3);
    expect(countWords("   ")).toBe(0);
  });
});
