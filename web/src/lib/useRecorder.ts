import { useCallback, useEffect, useRef, useState } from "react";

// Graba del micrófono con MediaRecorder (lo trae el navegador) y mide el volumen
// para que el botón "respire" mientras hablas.

function pickMimeType(): string | undefined {
  const options = ["audio/webm;codecs=opus", "audio/webm", "audio/ogg;codecs=opus", "audio/mp4"];
  return options.find((type) => typeof MediaRecorder !== "undefined" && MediaRecorder.isTypeSupported(type));
}

export function useRecorder() {
  const [recording, setRecording] = useState(false);
  const [level, setLevel] = useState(0); // 0 - 1
  const [seconds, setSeconds] = useState(0);
  const recorder = useRef<MediaRecorder | null>(null);
  const chunks = useRef<Blob[]>([]);
  const cleanup = useRef<() => void>(() => {});

  useEffect(() => () => cleanup.current(), []);

  const start = useCallback(async () => {
    const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
    const mimeType = pickMimeType();
    const mediaRecorder = new MediaRecorder(stream, mimeType ? { mimeType } : undefined);
    chunks.current = [];
    mediaRecorder.ondataavailable = (event) => event.data.size > 0 && chunks.current.push(event.data);
    mediaRecorder.start();
    recorder.current = mediaRecorder;

    // Medidor de volumen: un AnalyserNode lee la "fuerza" de la señal ~60 veces por segundo.
    const context = new AudioContext();
    const analyser = context.createAnalyser();
    analyser.fftSize = 512;
    context.createMediaStreamSource(stream).connect(analyser);
    const data = new Uint8Array(analyser.fftSize);
    let frame = 0;
    const tick = () => {
      analyser.getByteTimeDomainData(data);
      let peak = 0;
      for (const value of data) peak = Math.max(peak, Math.abs(value - 128));
      setLevel(Math.min(1, peak / 64));
      frame = requestAnimationFrame(tick);
    };
    tick();
    const startedAt = Date.now();
    const timer = setInterval(() => setSeconds(Math.floor((Date.now() - startedAt) / 1000)), 250);

    cleanup.current = () => {
      cancelAnimationFrame(frame);
      clearInterval(timer);
      stream.getTracks().forEach((track) => track.stop());
      void context.close();
      setLevel(0);
    };
    setSeconds(0);
    setRecording(true);
  }, []);

  const stop = useCallback(
    () =>
      new Promise<Blob>((resolve) => {
        const mediaRecorder = recorder.current;
        if (!mediaRecorder) return resolve(new Blob());
        mediaRecorder.onstop = () => {
          cleanup.current();
          setRecording(false);
          resolve(new Blob(chunks.current, { type: mediaRecorder.mimeType }));
        };
        mediaRecorder.stop();
      }),
    [],
  );

  return { recording, level, seconds, start, stop };
}
