import { playAudio, stopAudio } from "./playAudio";
import { takeSentences } from "./sentences";

/**
 * Cola de voz: recibe el texto según llega del modelo y lo va leyendo frase a frase.
 *
 * Hay dos cadenas en paralelo: una pide al servidor el audio de cada frase (en orden)
 * y otra los reproduce (en orden). Así, mientras suena la frase 1, Piper ya está
 * preparando la 2, y la primera se oye en cuanto está escrita.
 */
export class SpeechQueue {
  private synthChain: Promise<unknown> = Promise.resolve();
  private playChain: Promise<void> = Promise.resolve();
  private consumed = 0; // cuántos caracteres del texto ya están en la cola
  private stopped = false;

  constructor(
    private readonly synthesize: (text: string) => Promise<Blob>,
    private readonly onError: (error: unknown) => void = () => undefined,
  ) {}

  /** Llamar con el texto acumulado cada vez que llega un trozo nuevo. */
  update(fullText: string): void {
    const { sentences } = takeSentences(fullText.slice(this.consumed));
    for (const sentence of sentences) this.enqueue(sentence);
    if (sentences.length) {
      // Avanzamos hasta el final de la última frase encolada.
      const last = sentences[sentences.length - 1];
      this.consumed = fullText.indexOf(last, this.consumed) + last.length;
    }
  }

  /** El modelo terminó: lee lo que quede y espera a que acabe de sonar todo. */
  finish(fullText: string): Promise<void> {
    this.update(fullText);
    const rest = fullText.slice(this.consumed).trim();
    this.consumed = fullText.length;
    if (rest) this.enqueue(rest);
    return this.playChain;
  }

  /** Cortar en seco (por ejemplo, el alumno empieza a hablar). */
  stop(): void {
    this.stopped = true;
    stopAudio();
  }

  private enqueue(sentence: string): void {
    if (this.stopped) return;
    const audio = (this.synthChain = this.synthChain.then(() =>
      this.stopped ? null : this.synthesize(sentence),
    )) as Promise<Blob | null>;
    this.playChain = this.playChain.then(async () => {
      try {
        const blob = await audio;
        if (blob && !this.stopped) await playAudio(blob);
      } catch (error) {
        this.onError(error);
      }
    });
    // Si falla una síntesis, que no bloquee las siguientes.
    this.synthChain = this.synthChain.catch(() => null);
  }
}
