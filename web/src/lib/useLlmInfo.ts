import { useEffect, useState } from "react";
import { api } from "../api";

type LlmInfo = Awaited<ReturnType<typeof api.health>>;

// Se pide una sola vez por visita: el modelo no cambia mientras la web está abierta.
let cached: Promise<LlmInfo | null> | null = null;

/** Qué modelo usa la academia (local con Ollama o la API de Claude). */
export function useLlmInfo(): LlmInfo | null {
  const [info, setInfo] = useState<LlmInfo | null>(null);
  useEffect(() => {
    cached ??= api.health().catch(() => null);
    let alive = true;
    void cached.then((value) => alive && setInfo(value));
    return () => {
      alive = false;
    };
  }, []);
  return info;
}