import type { Job, MascotKind } from "../api";
import { useLlmInfo } from "../lib/useLlmInfo";
import { useWaitingLines } from "../lib/useWaitingLines";
import { Button } from "./Button";
import { Mascot } from "./Mascot";
import { ProgressBar } from "./ProgressBar";

/** La pantalla de espera mientras un job trabaja: mascota pensando, barra y frases. */
export function JobProgress({
  job,
  mascot,
  title,
  lines,
  onCancel,
}: {
  job: Job<unknown> | null;
  mascot: MascotKind;
  title: string;
  lines: string[];
  onCancel?: () => void;
}) {
  const { seconds, line } = useWaitingLines(true, lines);
  const llm = useLlmInfo();
  // Si hay otras tareas delante (p. ej. una corrección que sigue en marcha), lo decimos.
  const status =
    job?.status === "queued" && job.ahead > 0
      ? `Hay ${job.ahead} ${job.ahead === 1 ? "tarea" : "tareas"} antes que la tuya. Espera tu turno...`
      : job?.status === "running"
        ? job.message
        : line;
  return (
    <div className="card flex flex-col items-center gap-3 p-8 text-center">
      <Mascot kind={mascot} mood="thinking" size={150} />
      <h2 className="text-2xl font-bold">{title}</h2>
      <p className="font-semibold text-grape-500">{status}</p>
      <ProgressBar value={job?.progress ?? 0.02} color="bg-grape-500" className="max-w-md" />
      <p className="text-sm text-ink-soft">
        {line} · {seconds} s
      </p>
      {llm?.llm_local !== false && (
        <p className="max-w-md text-xs text-ink-soft">
          El modelo trabaja en tu ordenador (sin internet), así que tarda un poco. ¡Merece la pena!
        </p>
      )}
      {onCancel && (
        <Button color="white" size="sm" onClick={onCancel}>
          Cancelar
        </Button>
      )}
    </div>
  );
}
