import type { Job, MascotKind } from "../api";
import { useWaitingLines } from "../lib/useWaitingLines";
import { Mascot } from "./Mascot";
import { ProgressBar } from "./ProgressBar";

/** La pantalla de espera mientras un job trabaja: mascota pensando, barra y frases. */
export function JobProgress({
  job,
  mascot,
  title,
  lines,
}: {
  job: Job<unknown> | null;
  mascot: MascotKind;
  title: string;
  lines: string[];
}) {
  const { seconds, line } = useWaitingLines(true, lines);
  return (
    <div className="card flex flex-col items-center gap-3 p-8 text-center">
      <Mascot kind={mascot} mood="thinking" size={150} />
      <h2 className="text-2xl font-bold">{title}</h2>
      <p className="font-semibold text-grape-500">{job?.status === "running" ? job.message : line}</p>
      <ProgressBar value={job?.progress ?? 0.02} color="bg-grape-500" className="max-w-md" />
      <p className="text-sm text-ink-soft">
        {line} · {seconds} s
      </p>
      <p className="max-w-md text-xs text-ink-soft">
        El modelo trabaja en tu ordenador (sin internet), así que tarda un poco. ¡Merece la pena!
      </p>
    </div>
  );
}
