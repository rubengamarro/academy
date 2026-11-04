import { motion } from "motion/react";
import type { ReportError } from "../api";

/** Una corrección: lo que escribiste tachado, lo correcto en verde y la explicación. */
export function Correction({ error }: { error: ReportError }) {
  return (
    <div className="rounded-2xl border-3 border-[#efe6d8] bg-white p-3">
      <div className="flex flex-wrap items-center gap-2">
        <span className="rounded-lg bg-coral-100 px-2 py-0.5 font-bold text-coral-700 line-through">{error.original}</span>
        <span className="text-ink-soft">→</span>
        <span className="rounded-lg bg-mint-100 px-2 py-0.5 font-bold text-mint-700">{error.correction}</span>
        <span className="ml-auto rounded-full bg-grape-100 px-2 py-0.5 text-xs font-bold text-grape-700">{error.label}</span>
      </div>
      {error.explanation && <p className="mt-2 text-sm text-ink-soft">{error.explanation}</p>}
    </div>
  );
}

/** Barras con los errores por tipo. */
export function ErrorsByCategory({ items }: { items: { label: string; count: number }[] }) {
  const max = Math.max(1, ...items.map((item) => item.count));
  return (
    <div className="flex flex-col gap-2">
      {items.map((item, index) => (
        <div key={item.label} className="flex items-center gap-3">
          <span className="w-44 shrink-0 text-sm font-bold">{item.label}</span>
          <div className="h-5 flex-1 overflow-hidden rounded-full bg-[#efe6d8]">
            <motion.div
              className="h-full rounded-full bg-bubblegum-500"
              initial={{ width: 0 }}
              animate={{ width: `${(item.count / max) * 100}%` }}
              transition={{ delay: index * 0.1, type: "spring" }}
            />
          </div>
          <span className="w-6 text-right font-display font-bold">{item.count}</span>
        </div>
      ))}
    </div>
  );
}
