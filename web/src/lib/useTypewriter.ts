import { useEffect, useState } from "react";

/** Reveal `text` a few characters at a time, like someone typing. */
export function useTypewriter(text: string, enabled: boolean, speed = 18): { shown: string; done: boolean } {
  const [count, setCount] = useState(enabled ? 0 : text.length);

  useEffect(() => {
    if (!enabled) {
      setCount(text.length);
      return;
    }
    setCount(0);
    const timer = setInterval(() => {
      setCount((current) => {
        if (current >= text.length) {
          clearInterval(timer);
          return current;
        }
        return current + 2;
      });
    }, speed);
    return () => clearInterval(timer);
  }, [text, enabled, speed]);

  return { shown: text.slice(0, count), done: count >= text.length };
}
