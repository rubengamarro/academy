import { useCallback, useEffect, useRef, useState } from "react";
import { SpeechDetector } from "./speechDetector";

// Modo llamada: el micrófono se queda abierto y la web decide sola cuándo hablas.
//
// - Mientras escuchamos, MediaRecorder graba sin parar (así no se pierde la primera
//   sílaba); si pasa mucho rato en silencio, se reinicia para no acumular audio.
// - El SpeechDetector dice cuándo empiezas y terminas una frase según el volumen.
// - Al terminar, se envía el audio y la llamada se "pausa" sola: mientras tu
//   compañero piensa y habla no escuchamos (si no, se oiría a sí mismo por los altavoces).

const MAX_IDLE_RECORDING_MS = 15_000;

function pickMimeType(): string | undefined {
  const options = ["audio/webm;codecs=opus", "audio/webm", "audio/ogg;codecs=opus", "audio/mp4"];
  return options.find((type) => typeof MediaRecorder !== "undefined" && MediaRecorder.isTypeSupported(type));
}

type Recording = { recorder: MediaRecorder; chunks: Blob[]; startedAt: number };

export function useVoiceCall(onUtterance: (audio: Blob) => void) {
  const [active, setActive] = useState(false);
  const [hearing, setHearing] = useState(false); // ahora mismo te está oyendo hablar
  const [level, setLevel] = useState(0);
  const stream = useRef<MediaStream | null>(null);
  const recording = useRef<Recording | null>(null);
  const paused = useRef(true);
  const detector = useRef(new SpeechDetector());
  const callback = useRef(onUtterance);
  const cleanup = useRef<() => void>(() => {});
  callback.current = onUtterance;

  const startRecording = useCallback(() => {
    if (!stream.current || recording.current) return;
    const mimeType = pickMimeType();
    const recorder = new MediaRecorder(stream.current, mimeType ? { mimeType } : undefined);
    const current: Recording = {
      recorder,
      chunks: [],
      startedAt: performance.now(),
    };
    recorder.ondataavailable = (event) => event.data.size > 0 && current.chunks.push(event.data);
    recorder.start();
    recording.current = current;
  }, []);

  const stopRecording = useCallback((send: boolean) => {
    const current = recording.current;
    recording.current = null;
    if (!current) return;
    current.recorder.onstop = () => {
      if (send) callback.current(new Blob(current.chunks, { type: current.recorder.mimeType }));
    };
    current.recorder.stop();
  }, []);

  /** Deja de escuchar (tu compañero va a hablar). */
  const pause = useCallback(() => {
    paused.current = true;
    detector.current.reset();
    setHearing(false);
    stopRecording(false);
  }, [stopRecording]);

  /** Vuelve a escuchar (te toca hablar). */
  const resume = useCallback(() => {
    if (!stream.current) return;
    paused.current = false;
    detector.current.reset();
    startRecording();
  }, [startRecording]);

  const hangUp = useCallback(() => {
    cleanup.current();
    cleanup.current = () => {};
    setActive(false);
  }, []);

  const start = useCallback(async () => {
    // Cancelación de eco y supresión de ruido: las trae el navegador.
    const media = await navigator.mediaDevices.getUserMedia({
      audio: {
        echoCancellation: true,
        noiseSuppression: true,
        autoGainControl: true,
      },
    });
    stream.current = media;
    const context = new AudioContext();
    const analyser = context.createAnalyser();
    analyser.fftSize = 1024;
    context.createMediaStreamSource(media).connect(analyser);
    const data = new Float32Array(analyser.fftSize);
    let noise = 0.01; // nivel del ruido de fondo, se va ajustando solo
    let frame = 0;

    const tick = () => {
      frame = requestAnimationFrame(tick);
      analyser.getFloatTimeDomainData(data);
      let sum = 0;
      for (const value of data) sum += value * value;
      const rms = Math.sqrt(sum / data.length); // "volumen" medio de este instante
      setLevel(Math.min(1, rms * 8));
      if (paused.current) return;

      const now = performance.now();
      const loud = rms > Math.max(0.02, noise * 3);
      if (!detector.current.isSpeaking && !loud) noise = noise * 0.98 + rms * 0.02;
      const event = detector.current.feed(loud, now);
      if (event === "start") setHearing(true);
      if (event === "end") {
        setHearing(false);
        paused.current = true; // hasta que la página nos diga que vuelve a tocarnos
        stopRecording(true);
      } else if (event === "discard") {
        setHearing(false);
        stopRecording(false);
        startRecording();
      } else if (
        !detector.current.isSpeaking &&
        recording.current &&
        now - recording.current.startedAt > MAX_IDLE_RECORDING_MS
      ) {
        stopRecording(false); // mucho rato en silencio: empezamos una grabación nueva
        startRecording();
      }
    };
    tick();

    cleanup.current = () => {
      cancelAnimationFrame(frame);
      paused.current = true;
      stopRecording(false);
      media.getTracks().forEach((track) => track.stop());
      void context.close();
      stream.current = null;
      setLevel(0);
      setHearing(false);
    };
    setActive(true);
  }, [startRecording, stopRecording]);

  useEffect(() => () => cleanup.current(), []);

  return { active, hearing, level, start, pause, resume, hangUp };
}
