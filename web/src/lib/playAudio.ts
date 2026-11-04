// Reproduce un audio (el WAV que genera Piper) y espera a que termine.

let current: HTMLAudioElement | null = null;

export function stopAudio(): void {
  current?.pause();
  current = null;
}

export function playAudio(blob: Blob): Promise<void> {
  stopAudio();
  const url = URL.createObjectURL(blob);
  const audio = new Audio(url);
  current = audio;
  return new Promise((resolve) => {
    const done = () => {
      URL.revokeObjectURL(url);
      if (current === audio) current = null;
      resolve();
    };
    audio.onended = done;
    audio.onerror = done;
    audio.onpause = done;
    audio.play().catch(done);
  });
}
