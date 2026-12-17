import { describe, expect, it, vi } from "vitest";

// En los tests no hay altavoces: simulamos el reproductor y apuntamos qué "suena".
const played: string[] = [];
vi.mock("./playAudio", () => ({
  playAudio: async (blob: Blob) => {
    played.push(await blob.text());
  },
  stopAudio: () => undefined,
}));

const { SpeechQueue } = await import("./speechQueue");

describe("SpeechQueue", () => {
  it("speaks each sentence as soon as it is complete, in order", async () => {
    played.length = 0;
    const asked: string[] = [];
    const queue = new SpeechQueue(async (text) => {
      asked.push(text);
      return new Blob([text]);
    });

    queue.update("Hello there, welcome!");
    queue.update("Hello there, welcome! What would you");
    expect(asked).toEqual([]); // aún no hay ninguna frase completa (falta el espacio)
    queue.update("Hello there, welcome! What would you like? I can rec");
    await queue.finish("Hello there, welcome! What would you like? I can recommend the latte.");

    expect(played).toEqual(["Hello there, welcome!", "What would you like?", "I can recommend the latte."]);
  });

  it("stops reading when the student starts talking", async () => {
    played.length = 0;
    const queue = new SpeechQueue(async (text) => new Blob([text]));

    queue.stop();
    await queue.finish("This should never be heard by anyone.");

    expect(played).toEqual([]);
  });
});
