import { describe, expect, it } from "vitest";
import { SpeechDetector } from "./speechDetector";

/** Alimenta el detector cada 20 ms con `loud` durante `ms` y devuelve los eventos. */
function run(detector: SpeechDetector, steps: [boolean, number][], start = 0) {
  const events: string[] = [];
  let now = start;
  for (const [loud, ms] of steps) {
    for (let t = 0; t < ms; t += 20) {
      const event = detector.feed(loud, now);
      if (event) events.push(event);
      now += 20;
    }
  }
  return events;
}

describe("SpeechDetector", () => {
  it("detects a sentence: sound, then a long enough silence", () => {
    const events = run(new SpeechDetector(), [
      [false, 500],
      [true, 1500], // hablando
      [false, 400], // pausa corta entre palabras: sigue la frase
      [true, 800],
      [false, 1500], // silencio largo: fin
    ]);

    expect(events).toEqual(["start", "end"]);
  });

  it("ignores a click and discards a cough", () => {
    expect(
      run(new SpeechDetector(), [
        [true, 60],
        [false, 500],
      ]),
    ).toEqual([]);
    expect(
      run(new SpeechDetector(), [
        [true, 300],
        [false, 1500],
      ]),
    ).toEqual(["start", "discard"]);
  });

  it("sends a very long sentence even without a pause", () => {
    expect(run(new SpeechDetector(), [[true, 30_100]])).toEqual(["start", "end"]);
  });
});
