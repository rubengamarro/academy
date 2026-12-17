// Detector de voz (VAD, "voice activity detection") muy sencillo, basado en el volumen.
// Recibe ~60 veces por segundo "¿hay sonido fuerte ahora?" y decide cuándo empieza
// y cuándo termina una frase. Es código puro (sin micrófono), así se puede testear.

export type SpeechEvent = "start" | "end" | "discard" | null;

export type DetectorOptions = {
  startMs: number; // tanto tiempo de sonido seguido = empieza a hablar (evita clics y golpes)
  silenceMs: number; // tanto silencio después de hablar = ha terminado la frase
  minSpeechMs: number; // más corto que esto se descarta (una tos, un "mmm")
  maxSpeechMs: number; // por seguridad, una frase muy larga se envía igualmente
};

export const DEFAULT_OPTIONS: DetectorOptions = {
  startMs: 150,
  silenceMs: 1300,
  minSpeechMs: 400,
  maxSpeechMs: 30_000,
};

export class SpeechDetector {
  private speaking = false;
  private loudSince: number | null = null;
  private lastLoud = 0;
  private speechStart = 0;

  constructor(private readonly options: DetectorOptions = DEFAULT_OPTIONS) {}

  get isSpeaking(): boolean {
    return this.speaking;
  }

  feed(loud: boolean, now: number): SpeechEvent {
    const { startMs, silenceMs, minSpeechMs, maxSpeechMs } = this.options;
    if (!this.speaking) {
      if (!loud) {
        this.loudSince = null;
        return null;
      }
      this.loudSince ??= now;
      if (now - this.loudSince < startMs) return null;
      this.speaking = true;
      this.speechStart = this.loudSince;
      this.lastLoud = now;
      return "start";
    }
    if (loud) this.lastLoud = now;
    const silentFor = now - this.lastLoud;
    if (silentFor < silenceMs && now - this.speechStart < maxSpeechMs) return null;
    const spokeFor = this.lastLoud - this.speechStart;
    this.reset();
    return spokeFor >= minSpeechMs ? "end" : "discard";
  }

  reset(): void {
    this.speaking = false;
    this.loudSince = null;
  }
}
