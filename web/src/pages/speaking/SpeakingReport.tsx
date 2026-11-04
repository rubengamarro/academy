import { motion } from "motion/react";
import { useEffect } from "react";
import { Link } from "react-router";
import type { ConversationReport, XpGain } from "../../api";
import { Button } from "../../components/Button";
import { burstConfetti } from "../../components/Celebrations";
import { Correction, ErrorsByCategory } from "../../components/Corrections";
import { Mascot } from "../../components/Mascot";
import { useCourse } from "../../lib/course";

export function SpeakingReport({ report, xp }: { report: ConversationReport | null; xp: XpGain | null }) {
  const { language } = useCourse();
  const perfect = report !== null && report.total_errors === 0;

  useEffect(() => {
    if (perfect) burstConfetti();
  }, [perfect]);

  if (!report) {
    return (
      <div className="card p-8 text-center">
        <p className="font-display text-xl">No has dicho nada, así que no hay informe. ¡Otra vez será!</p>
        <Link to="../.." relative="path" className="font-bold text-grape-500 underline">
          Volver
        </Link>
      </div>
    );
  }

  return (
    <div className="flex flex-col gap-5">
      <motion.section initial={{ scale: 0.9, opacity: 0 }} animate={{ scale: 1, opacity: 1 }} className="card flex flex-col items-center gap-4 p-6 text-center sm:flex-row sm:text-left">
        <Mascot kind={language.mascot} mood={perfect ? "celebrate" : "happy"} size={140} />
        <div className="flex-1">
          <p className="font-display text-sm font-semibold uppercase tracking-widest text-bubblegum-500">Informe de la conversación</p>
          <h1 className="text-3xl font-bold">{perfect ? "¡Conversación perfecta!" : "¡Buen trabajo!"}</h1>
          {report.feedback?.summary && <p className="mt-1 font-semibold text-ink-soft">{report.feedback.summary}</p>}
        </div>
      </motion.section>

      <section className="grid gap-4 sm:grid-cols-3">
        <Stat value={report.total_messages} label="mensajes" color="text-bubblegum-500" />
        <Stat value={report.total_errors} label="errores" color="text-coral-500" />
        <Stat value={xp?.amount ?? 0} label="XP ganada" color="text-sunny-700" prefix="+" />
      </section>

      {report.feedback && (report.feedback.strengths.length > 0 || report.feedback.tips.length > 0) && (
        <section className="grid gap-4 md:grid-cols-2">
          <List title="💪 Lo que has hecho bien" items={report.feedback.strengths} tone="bg-mint-100" />
          <List title="🎯 Para practicar" items={report.feedback.tips} tone="bg-sunny-100" />
        </section>
      )}

      {report.errors_by_category.length > 0 && (
        <section className="card p-5">
          <h2 className="mb-3 text-xl font-bold">Errores por tipo</h2>
          <ErrorsByCategory items={report.errors_by_category} />
        </section>
      )}

      <section className="card p-5">
        <h2 className="mb-3 text-xl font-bold">Tus frases, una a una</h2>
        <div className="flex flex-col gap-4">
          {report.messages.map((message, index) => (
            <div key={index}>
              <p className="font-semibold">
                <span className="mr-2 font-display text-bubblegum-500">{index + 1}.</span>“{message.text}”
              </p>
              <div className="mt-2 flex flex-col gap-2 pl-6">
                {message.failed && <p className="text-sm text-ink-soft">(No se pudo analizar este mensaje)</p>}
                {!message.failed && message.errors.length === 0 && <p className="text-sm font-bold text-mint-700">✓ ¡Sin errores!</p>}
                {message.errors.map((error, i) => (
                  <Correction key={i} error={error} />
                ))}
              </div>
            </div>
          ))}
        </div>
      </section>

      <div className="flex flex-wrap justify-center gap-3">
        <Link to="../.." relative="path">
          <Button color="bubblegum">Otra conversación 🎙️</Button>
        </Link>
        <Link to="../../.." relative="path">
          <Button color="white">Volver al inicio</Button>
        </Link>
      </div>
    </div>
  );
}

function Stat({ value, label, color, prefix = "" }: { value: number; label: string; color: string; prefix?: string }) {
  return (
    <div className="card p-4 text-center">
      <p className={`font-display text-4xl font-bold ${color}`}>
        {prefix}
        {value}
      </p>
      <p className="font-semibold text-ink-soft">{label}</p>
    </div>
  );
}

function List({ title, items, tone }: { title: string; items: string[]; tone: string }) {
  if (items.length === 0) return null;
  return (
    <div className={`rounded-[1.75rem] p-5 ${tone}`}>
      <h3 className="font-display text-lg font-bold">{title}</h3>
      <ul className="mt-2 flex flex-col gap-1 font-semibold">
        {items.map((item) => (
          <li key={item}>• {item}</li>
        ))}
      </ul>
    </div>
  );
}
