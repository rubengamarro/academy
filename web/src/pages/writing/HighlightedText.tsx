import { AnimatePresence, motion } from "motion/react";
import { useState } from "react";
import type { LocatedError } from "../../api";
import { buildSegments } from "../../lib/highlight";
import { sounds } from "../../lib/sounds";

/** El texto del alumno con cada error subrayado; al pulsar uno, sale su corrección. */
export function HighlightedText({ text, errors }: { text: string; errors: LocatedError[] }) {
  const [selected, setSelected] = useState<number | null>(null);
  const segments = buildSegments(text, errors);
  const current = selected === null ? null : errors[selected];

  return (
    <div>
      <p className="whitespace-pre-wrap text-lg leading-10 font-semibold">
        {segments.map((segment, index) =>
          segment.error === null ? (
            <span key={index}>{segment.text}</span>
          ) : (
            <button
              key={index}
              onClick={() => {
                sounds.pop();
                setSelected(segment.error === selected ? null : segment.error);
              }}
              className={`cursor-pointer rounded-md px-0.5 underline decoration-wavy decoration-2 underline-offset-4 transition ${
                segment.error === selected
                  ? "bg-coral-500 text-white decoration-white"
                  : "bg-coral-100 decoration-coral-500 hover:bg-coral-300/50"
              }`}
            >
              {segment.text}
            </button>
          ),
        )}
      </p>
      <AnimatePresence mode="wait">
        {current && (
          <motion.div
            key={selected}
            initial={{ opacity: 0, y: -8, scale: 0.97 }}
            animate={{ opacity: 1, y: 0, scale: 1 }}
            exit={{ opacity: 0, y: -8 }}
            className="mt-4 rounded-2xl border-3 border-coral-300 bg-white p-4"
          >
            <div className="flex flex-wrap items-center gap-2">
              <span className="rounded-lg bg-coral-100 px-2 py-0.5 font-bold text-coral-700 line-through">{current.original}</span>
              <span>→</span>
              <span className="rounded-lg bg-mint-100 px-2 py-0.5 font-bold text-mint-700">{current.correction}</span>
              <span className="ml-auto rounded-full bg-grape-100 px-2 py-0.5 text-xs font-bold text-grape-700">{current.label}</span>
            </div>
            {current.explanation && <p className="mt-2 font-semibold text-ink-soft">{current.explanation}</p>}
          </motion.div>
        )}
      </AnimatePresence>
    </div>
  );
}
