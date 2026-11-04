// Efectos de sonido sintetizados con la Web Audio API: sin archivos de audio.
// Cada sonido es una secuencia corta de notas (frecuencia en Hz + duración).

type Note = { freq: number; duration: number; type?: OscillatorType; gain?: number };

const MUTE_KEY = "academia:muted";
let context: AudioContext | null = null;

export function isMuted(): boolean {
  try {
    return localStorage.getItem(MUTE_KEY) === "1";
  } catch {
    return false;
  }
}

export function setMuted(muted: boolean): void {
  try {
    localStorage.setItem(MUTE_KEY, muted ? "1" : "0");
  } catch {
    /* el navegador no deja guardar: da igual */
  }
}

function play(notes: Note[], gap = 0): void {
  if (isMuted() || typeof window === "undefined") return;
  context ??= new AudioContext();
  let start = context.currentTime;
  for (const note of notes) {
    const oscillator = context.createOscillator();
    const volume = context.createGain();
    oscillator.type = note.type ?? "triangle";
    oscillator.frequency.value = note.freq;
    // Subida rápida y caída suave: suena a "plin" en vez de a pitido.
    volume.gain.setValueAtTime(0, start);
    volume.gain.linearRampToValueAtTime(note.gain ?? 0.18, start + 0.01);
    volume.gain.exponentialRampToValueAtTime(0.001, start + note.duration);
    oscillator.connect(volume).connect(context.destination);
    oscillator.start(start);
    oscillator.stop(start + note.duration);
    start += note.duration * 0.6 + gap;
  }
}

export const sounds = {
  click: () => play([{ freq: 660, duration: 0.06, type: "sine", gain: 0.08 }]),
  pop: () => play([{ freq: 520, duration: 0.08, type: "sine" }, { freq: 780, duration: 0.1, type: "sine" }]),
  correct: () => play([{ freq: 660, duration: 0.12 }, { freq: 880, duration: 0.22 }]),
  wrong: () =>
    play([
      { freq: 220, duration: 0.15, type: "square", gain: 0.07 },
      { freq: 180, duration: 0.25, type: "square", gain: 0.07 },
    ]),
  xp: () => play([{ freq: 988, duration: 0.08 }, { freq: 1319, duration: 0.14 }]),
  levelUp: () =>
    play([523, 659, 784, 1047].map((freq) => ({ freq, duration: 0.18 })), 0.02),
  achievement: () =>
    play([784, 988, 1175, 1568].map((freq) => ({ freq, duration: 0.16, type: "sine" as const })), 0.03),
  recordStart: () => play([{ freq: 440, duration: 0.08, type: "sine" }, { freq: 660, duration: 0.1, type: "sine" }]),
  recordStop: () => play([{ freq: 660, duration: 0.08, type: "sine" }, { freq: 440, duration: 0.1, type: "sine" }]),
};
