import { motion } from "motion/react";
import { useState } from "react";
import { api, JobCancelledError, waitForJob, type ExamResult, type ExamTask, type Job, type WritingExam } from "../../api";
import { Button } from "../../components/Button";
import { burstConfetti } from "../../components/Celebrations";
import { JobProgress } from "../../components/JobProgress";
import { Mascot } from "../../components/Mascot";
import { ProgressBar, ProgressRing } from "../../components/ProgressBar";
import { useCourse } from "../../lib/course";
import { countWords } from "../../lib/highlight";
import { useAsync } from "../../lib/useAsync";
import { useCancellable } from "../../lib/useCancellable";

const EXAM_STYLE: Record<string, { emoji: string; bg: string }> = {
  "exam-b2-first-writing": { emoji: "🥈", bg: "bg-sky-500" },
  "exam-c1-advanced-writing": { emoji: "🥇", bg: "bg-grape-500" },
  "exam-ielts-writing-task2": { emoji: "🌍", bg: "bg-tangerine-500" },
};

const LINES = [
  "El examinador se pone las gafas...",
  "Comprobando la rúbrica criterio a criterio...",
  "Contando palabras...",
  "Pensando la nota con cuidado...",
];

export function ExamWriting({ initialExam }: { initialExam?: string }) {
  const { profileId, language, reward } = useCourse();
  const { data: exams } = useAsync(() => api.writingExams(language.code), [language.code]);
  const [exam, setExam] = useState<WritingExam | null>(null);
  const [task, setTask] = useState<ExamTask | null>(null);
  const [text, setText] = useState("");
  const [job, setJob] = useState<Job<unknown> | null>(null);
  const [working, setWorking] = useState(false);
  const [result, setResult] = useState<ExamResult | null>(null);
  const [error, setError] = useState<string | null>(null);
  const waiting = useCancellable();

  if (!exam && exams && initialExam) {
    const preset = exams.find((item) => item.skill === initialExam);
    if (preset) setExam(preset);
  }

  async function submit() {
    if (!exam) return;
    setWorking(true);
    setError(null);
    try {
      const { job_id } = await api.writeExam({
        profile_id: profileId,
        language: language.code,
        exam: exam.skill,
        task: task?.prompt ?? "",
        text,
      });
      const done = await waitForJob<ExamResult>(job_id, setJob, waiting.next());
      setResult(done);
      if (done.final_score / done.max_final_score >= 0.75) burstConfetti();
      reward(done.xp);
    } catch (err) {
      if (!(err instanceof JobCancelledError)) setError(err instanceof Error ? err.message : String(err));
    } finally {
      setWorking(false);
    }
  }

  if (working) return <JobProgress job={job} mascot={language.mascot} title="Corrigiendo como en el examen" lines={LINES} onCancel={waiting.cancel} />;
  if (result) {
    return (
      <ExamResultView
        result={result}
        onAgain={() => {
          setResult(null);
          setText("");
          setTask(null);
        }}
      />
    );
  }

  if (!exams) return <p className="font-display text-ink-soft">Cargando exámenes...</p>;
  if (exams.length === 0) {
    return (
      <div className="card flex flex-col items-center p-8 text-center">
        <Mascot kind={language.mascot} mood="sad" size={120} />
        <p className="font-display text-xl font-bold">Aún no hay exámenes oficiales de {language.label.toLowerCase()}</p>
        <p className="font-semibold text-ink-soft">De momento, practica con la escritura libre. ¡Pronto habrá más!</p>
      </div>
    );
  }

  // 1) Elegir examen
  if (!exam) {
    return (
      <div className="grid gap-4 md:grid-cols-3">
        {exams.map((item, index) => {
          const style = EXAM_STYLE[item.skill] ?? { emoji: "📝", bg: "bg-teal-500" };
          return (
            <motion.button
              key={item.skill}
              initial={{ y: 20, opacity: 0 }}
              animate={{ y: 0, opacity: 1 }}
              transition={{ delay: index * 0.07 }}
              whileHover={{ y: -6 }}
              onClick={() => setExam(item)}
              className={`raised pressable flex cursor-pointer flex-col gap-2 rounded-[1.75rem] p-5 text-left text-white ${style.bg}`}
              style={{ "--raise-color": "rgb(0 0 0 / 0.2)" } as React.CSSProperties}
            >
              <span className="text-5xl">{style.emoji}</span>
              <span className="font-display text-xl font-bold">{item.exam}</span>
              <span className="text-sm font-semibold opacity-90">
                {item.word_limit} · nota sobre {item.max_score}
              </span>
              <span className="text-xs font-semibold opacity-80">{item.criteria.join(" · ")}</span>
            </motion.button>
          );
        })}
      </div>
    );
  }

  // 2) Elegir enunciado (o escribir sin enunciado)
  if (!task && !text) {
    return (
      <div className="flex flex-col gap-4">
        <button onClick={() => setExam(null)} className="w-fit cursor-pointer font-bold text-ink-soft hover:underline">
          ← Cambiar de examen
        </button>
        <h3 className="text-2xl font-bold">{exam.exam}: elige un enunciado</h3>
        <div className="grid gap-4 md:grid-cols-3">
          {exam.tasks.map((item) => (
            <motion.button
              key={item.id}
              whileHover={{ y: -5 }}
              onClick={() => setTask(item)}
              className="card flex cursor-pointer flex-col gap-1 p-5 text-left"
            >
              <span className="w-fit rounded-full bg-teal-100 px-2 py-0.5 text-xs font-bold text-teal-700">{item.kind}</span>
              <span className="font-display text-xl font-bold">{item.title}</span>
              <span className="line-clamp-3 text-sm text-ink-soft">{item.prompt}</span>
            </motion.button>
          ))}
        </div>
      </div>
    );
  }

  // 3) Escribir
  const words = countWords(text);
  const tooShort = words < exam.min_words;
  const tooLong = exam.max_words > 0 && words > exam.max_words;
  const counterColor = tooShort ? "text-coral-500" : tooLong ? "text-tangerine-500" : "text-mint-700";
  return (
    <div className="flex flex-col gap-4">
      <button onClick={() => setTask(null)} className="w-fit cursor-pointer font-bold text-ink-soft hover:underline">
        ← Cambiar de enunciado
      </button>
      {task && (
        <div className="rounded-[1.75rem] border-3 border-teal-300 bg-teal-100 p-5">
          <p className="font-display text-sm font-bold uppercase tracking-widest text-teal-700">
            {exam.exam} · {task.kind}
          </p>
          <p className="mt-2 whitespace-pre-wrap font-semibold">{task.prompt}</p>
        </div>
      )}
      <div className="card p-4">
        <textarea
          value={text}
          onChange={(event) => setText(event.target.value)}
          rows={14}
          maxLength={6000}
          placeholder="Escribe tu respuesta aquí..."
          className="w-full resize-y rounded-2xl border-3 border-[#efe6d8] p-4 text-lg font-semibold leading-relaxed outline-none focus:border-teal-500"
        />
        <div className="mt-3 flex flex-wrap items-center justify-between gap-3">
          <span className={`font-display text-lg font-bold ${counterColor}`}>
            {words} palabras <span className="text-sm font-semibold text-ink-soft">(requerido: {exam.word_limit})</span>
          </span>
          <Button color="teal" disabled={words < 20} onClick={() => void submit()}>
            Entregar al examinador 🎓
          </Button>
        </div>
        {error && <p className="mt-2 font-bold text-coral-500">{error}</p>}
      </div>
    </div>
  );
}

function ExamResultView({ result, onAgain }: { result: ExamResult; onAgain: () => void }) {
  const { language } = useCourse();
  const ratio = result.final_score / result.max_final_score;
  return (
    <div className="flex flex-col gap-5">
      <motion.section initial={{ scale: 0.9, opacity: 0 }} animate={{ scale: 1, opacity: 1 }} className="card flex flex-col items-center gap-6 p-6 sm:flex-row">
        <ProgressRing value={ratio} size={150} stroke={14}>
          <div className="text-center">
            <p className="font-display text-4xl font-bold">{result.final_score}</p>
            <p className="text-sm font-bold text-ink-soft">de {result.max_final_score}</p>
          </div>
        </ProgressRing>
        <div className="flex-1 text-center sm:text-left">
          <p className="font-display text-sm font-bold uppercase tracking-widest text-teal-700">{result.exam}</p>
          <h2 className="text-3xl font-bold">{ratio >= 0.75 ? "¡Aprobado con nota!" : ratio >= 0.6 ? "¡Aprobado!" : "¡Casi! Sigue practicando"}</h2>
          <p className="mt-1 font-semibold text-ink-soft">{result.summary}</p>
          <p className={`mt-1 text-sm font-bold ${result.within_word_limit ? "text-mint-700" : "text-coral-500"}`}>
            {result.word_count} palabras ({result.word_limit}){result.within_word_limit ? " ✓" : " ⚠ fuera del límite"}
          </p>
        </div>
        <Mascot kind={language.mascot} mood={ratio >= 0.6 ? "celebrate" : "sad"} size={110} />
      </motion.section>

      <section className="card flex flex-col gap-4 p-5">
        <h3 className="text-xl font-bold">Nota por criterio</h3>
        {result.criteria.map((criterion) => (
          <div key={criterion.code}>
            <div className="flex items-baseline justify-between">
              <span className="font-display text-lg font-semibold">{criterion.label}</span>
              <span className="font-display font-bold">
                {criterion.score}/{criterion.max_score}
              </span>
            </div>
            <ProgressBar value={criterion.score / criterion.max_score} color="bg-teal-500" height="h-3" className="mt-1" />
            <p className="mt-1 text-sm text-ink-soft">{criterion.comment}</p>
          </div>
        ))}
      </section>

      {result.improvements.length > 0 && (
        <section className="rounded-[1.75rem] bg-sunny-100 p-5">
          <h3 className="font-display text-lg font-bold">🎯 Para subir nota</h3>
          <ul className="mt-2 flex flex-col gap-1 font-semibold">
            {result.improvements.map((item) => (
              <li key={item}>• {item}</li>
            ))}
          </ul>
        </section>
      )}

      <div className="flex justify-center">
        <Button color="teal" onClick={onAgain}>
          Otro writing de examen 🎓
        </Button>
      </div>
    </div>
  );
}
