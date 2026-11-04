import { useEffect, useState } from "react";

// Mientras el modelo (en CPU) trabaja, contamos segundos y vamos rotando frases
// divertidas: la espera se hace mucho más corta si pasa algo en pantalla.

export function useWaitingLines(active: boolean, lines: string[], every = 3500) {
  const [seconds, setSeconds] = useState(0);

  useEffect(() => {
    if (!active) return;
    setSeconds(0);
    const timer = setInterval(() => setSeconds((s) => s + 1), 1000);
    return () => clearInterval(timer);
  }, [active]);

  const line = lines[Math.floor((seconds * 1000) / every) % lines.length];
  return { seconds, line };
}
