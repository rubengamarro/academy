import { useEffect, useMemo, useRef } from "react";

/**
 * Un AbortController por espera larga. `next()` da una señal nueva (y aborta la
 * anterior); `cancel()` la aborta. Al salir de la página se aborta sola, así un job
 * que ya nadie espera no se queda ocupando la cola del modelo.
 */
export function useCancellable() {
  const controller = useRef<AbortController | null>(null);
  useEffect(() => () => controller.current?.abort(), []);
  return useMemo(
    () => ({
      next(): AbortSignal {
        controller.current?.abort();
        controller.current = new AbortController();
        return controller.current.signal;
      },
      cancel(): void {
        controller.current?.abort();
        controller.current = null;
      },
    }),
    [],
  );
}
