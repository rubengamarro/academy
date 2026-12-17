import { motion } from "motion/react";
import { useEffect, useState } from "react";
import { api, JobCancelledError, waitForJob, type FreeWritingResult, type Job } from "../../api";
import { Button } from "../../components/Button";
import { burstConfetti } from "../../components/Celebrations";
import { Correction } from "../../components/Corrections";
import { JobProgress } from "../../components/JobProgress";
import { Mascot } from "../../components/Mascot";
import { useCourse } from "../../lib/course";
import { applyCorrections, countWords } from "../../lib/highlight";
import { useCancellable } from "../../lib/useCancellable";
import { HighlightedText } from "./HighlightedText";

const IDEAS = [
  "✈️ Cuenta tu último viaje",
  "🍳 Explica tu receta favorita",
  "💌 Escribe a un amigo que hace tiempo que no ves",
  "🏙️ Describe tu ciudad",
  "🔮 ¿Cómo será tu vida dentro de 10 años?",
  "🎬 Recomienda una película",
];

const LINES = ["Leyendo con lupa...", "Afinando el boli rojo...", "Buscando la palabra exacta...", "Casi listo..."];

const DRAFT_KEY = "academia:writing-draft";

export function FreeWriting() {
  const { profileId, language, reward } = useCourse();
  const [text, setText] = useState(() => {
    try {
      return localStorage.getItem(DRAFT_KEY) ?? "";
    } catch {
      return "";
    }
  });
  const [idea, setIdea] = useState<string | null>(null);
  const [job, setJob] = useState<Job<unknown> | null>(null);
  const [working, setWorking] = useState(false);
  const [result, setResult] = useState<FreeWritingResult | null>(null);
  const [error, setError] = useState<string | null>(null);
  const waiting = useCancellable();

  useEffect(() => {
    try {
      localStorage.setItem(DRAFT_KEY, text);
    } catch {
      /* el borrador es solo una comodidad */
    }
  }, [text]);

  async function correct() {
    setWorking(true);
    setError(null);
    try {
      const { job_id } = await api.writeFree({ profile_id: profileId, language: language.code, text });
      const done = await waitForJob<FreeWritingResult>(job_id, setJob, waiting.next());
      setResult(done);
      if (done.errors.length === 0) burstConfetti();
      reward(done.xp);
    } catch (err) {
      if (!(err instanceof JobCancelledError)) setError(err instanceof Error ? err.message : String(err));
    } finally {
      setWorking(false);
    }
  }

  if (working) return <JobProgress job={job} mascot={language.mascot} title="Corrigiendo tu texto" lines={LINES} onCancel={waiting.cancel} />;

  if (result) {
    return (
      <FreeResult
        result={result}
        onAgain={() => {
          setResult(null);
          setText("");
        }}
      />
    );
  }

  const words = countWords(text);
  return (
    <div className="flex flex-col gap-4">
      <div className="flex flex-wrap gap-2">
        {IDEAS.map((item) => (
          <button
            key={item}
            onClick={() => setIdea(item)}
            className={`cursor-pointer rounded-2xl border-3 px-3 py-1.5 text-sm font-bold transition ${
              idea === item ? "border-teal-500 bg-teal-100" : "border-[#efe6d8] bg-white hover:border-teal-300"
            }`}
          >
            {item}
          </button>
        ))}
      </div>
      <div className="card p-4">
        {idea && <p className="mb-2 font-display text-lg font-semibold text-teal-700">{idea}</p>}
        <textarea
          value={text}
          onChange={(event) => setText(event.target.value)}
          maxLength={4000}
          rows={10}
          placeholder={`Escribe aquí en ${language.label.toLowerCase()}... (cuantas más frases, más aprenderás)`}
          className="w-full resize-y rounded-2xl border-3 border-[#efe6d8] p-4 text-lg font-semibold leading-relaxed outline-none focus:border-teal-500"
        />
        <div className="mt-3 flex items-center justify-between">
          <span className="font-display font-semibold text-ink-soft">{words} palabras</span>
          <Button color="teal" disabled={words < 3} onClick={() => void correct()}>
            Corregir ✨
          </Button>
        </div>
        {error && <p className="mt-2 font-bold text-coral-500">{error}</p>}
      </div>
    </div>
  );
}

function FreeResult({ result, onAgain }: { result: FreeWritingResult; onAgain: () => void }) {
  const { language } = useCourse();
  const [showCorrected, setShowCorrected] = useState(false);
  const perfect = result.errors.length === 0;
  return (
    <div className="flex flex-col gap-5">
      <motion.section initial={{ scale: 0.9, opacity: 0 }} animate={{ scale: 1, opacity: 1 }} className="card flex flex-col items-center gap-4 p-6 sm:flex-row">
        <Mascot kind={language.mascot} mood={perfect ? "celebrate" : "happy"} size={120} />
        <div className="flex-1 text-center sm:text-left">
          <h2 className="text-3xl font-bold">{perfect ? "¡Ni un solo error!" : `${result.errors.length} cosas que mejorar`}</h2>
          {result.feedback?.summary && <p className="mt-1 font-semibold text-ink-soft">{result.feedback.summary}</p>}
          <p className="mt-1 font-display font-bold text-sunny-700">+{result.xp.amount} XP</p>
        </div>
      </motion.section>

      <section className="card p-5">
        <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
          <h3 className="text-xl font-bold">{showCorrected ? "Texto corregido" : "Tu texto (pulsa los subrayados)"}</h3>
          <button
            onClick={() => setShowCorrected(!showCorrected)}
            className="cursor-pointer rounded-xl bg-teal-100 px-3 py-1 font-bold text-teal-700 hover:bg-teal-300/40"
          >
            {showCorrected ? "Ver mis errores" : "Ver texto corregido"}
          </button>
        </div>
        {showCorrected ? (
          <p className="whitespace-pre-wrap text-lg leading-10 font-semibold">{applyCorrections(result.text, result.errors)}</p>
        ) : (
          <HighlightedText text={result.text} errors={result.errors} />
        )}
        {result.truncated && (
          <p className="mt-3 text-sm text-ink-soft">Era un texto largo: he corregido las primeras 20 frases.</p>
        )}
      </section>

      {result.errors.length > 0 && (
        <section className="card p-5">
          <h3 className="mb-3 text-xl font-bold">Todas las correcciones</h3>
          <div className="flex flex-col gap-2">
            {result.errors.map((error, index) => (
              <Correction key={index} error={error} />
            ))}
          </div>
        </section>
      )}

      {result.feedback && result.feedback.tips.length > 0 && (
        <section className="rounded-[1.75rem] bg-sunny-100 p-5">
          <h3 className="font-display text-lg font-bold">🎯 Para tu próximo texto</h3>
          <ul className="mt-2 flex flex-col gap-1 font-semibold">
            {result.feedback.tips.map((tip) => (
              <li key={tip}>• {tip}</li>
            ))}
          </ul>
        </section>
      )}

      <div className="flex justify-center">
        <Button color="teal" onClick={onAgain}>
          Escribir otro texto ✍️
        </Button>
      </div>
    </div>
  );
}
