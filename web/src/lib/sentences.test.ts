import { describe, expect, it } from "vitest";
import { takeSentences } from "./sentences";

describe("takeSentences", () => {
  it("returns complete sentences and keeps the unfinished part", () => {
    expect(takeSentences("Hi there, welcome! What can I get you? I'd recom")).toEqual({
      sentences: ["Hi there, welcome!", "What can I get you?"],
      rest: "I'd recom",
    });
  });

  it("waits for a space after the full stop (the number 3.5 is not an end)", () => {
    expect(takeSentences("It costs 3.5 euros")).toEqual({ sentences: [], rest: "It costs 3.5 euros" });
  });

  it("joins very short sentences with the next one", () => {
    expect(takeSentences("Oh. That sounds great to me! ").sentences).toEqual(["Oh. That sounds great to me!"]);
  });

  it("keeps closing quotes with their sentence", () => {
    expect(takeSentences('He said "see you tomorrow." Then he left').sentences).toEqual([
      'He said "see you tomorrow."',
    ]);
  });
});
