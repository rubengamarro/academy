import { motion } from "motion/react";
import { useEffect, useRef, useState } from "react";
import { useSearchParams } from "react-router";
import {
  api,
  JobCancelledError,
  waitForJob,
  type ExamGrade,
  type GrammarAnswer,
  type GrammarSet,
  type Job,
  type MockExam,
  type XpGain,
} from "../../api";
import { Button } from "../../components/Button";
import { burstConfetti } from "../../components/Celebrations";
import { JobProgress } from "../../components/JobProgress";
import { Mascot } from "../../components/Mascot";
import { ProgressRing } from "../../components/ProgressBar";
import { useCourse } from "../../lib/course";
import { sounds } from "../../lib/sounds";
import { useAsync } from "../../lib/useAsync";
import { useCancellable } from "../../lib/useCancellable";
import { GrammarSession } from "./GrammarSession";
import { MockExamView } from "./MockExamView";

const LEVELS = ["A1", "A2", "B1", "B2", "C1", "C2"];

const GRAMMAR_LINES = ["Inventando frases nuevas...", "Escondiendo la respuesta correcta...", "Revisando tus errores pasados..."];
const EXAM_LINES = [
  "Redactando preguntas con mala idea...",
  "Escribiendo una lectura interesante...",
  "Comprobando que cada pregunta tiene solución...",
  "Afilando los lápices del examen...",
];

type View =
  | { name: "menu" }
  | { name: "loading"; title: string; lines: string[] }
  | { name: "grammar"; set: GrammarSet }
  | { name: "grammar-done"; set: GrammarSet; answers: GrammarAnswer[]; xp: XpGain | null }
  | { name: "exam"; exam: MockExam; grade: ExamGrade | null };

export function PracticePage() {
  const { profileId, language, dashboard, reward } = useCourse();
  const focus = useSearchParams()[0].get("focus") ?? "";
  const [view, setView] = useState<View>({ name: "menu" });
  const [job, setJob] = useState<Job<unknown> | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [count, setCount] = useState(5);
  const [level, setLevel] = useState(LEVELS.includes(focus) ? focus : dashboard.cefr_level);
  const categories = useAsync(() => api.grammarCategories(profileId, language.code), [profileId, language.code]);
  const history = useAsync(() => api.examHistory(profileId, language.code), [profileId, language.code]);
  const waiting = useCancellable();
  // La siguiente ronda se pide mientras el alumno hace la actual (el modelo estaría parado).
  const nextRound = useRef<{ category: string; count: number; jobId: string } | null>(null);

  function dropNextRound() {
    if (nextRound.current) void api.cancelJob(nextRound.current.jobId).catch(() => undefined);
    nextRound.current = null;
  }
  useEffect(() => dropNextRound, []); // al salir de la página no dejamos trabajo en la cola

  async function prepareNextRound(category: string) {
    dropNextRound();
    try {
      const { job_id } = await api.startGrammar({ profile_id: profileId, language: language.code, category, count });
      nextRound.current = { category, count, jobId: job_id };
    } catch {
      /* solo es una ayuda: si falla, la ronda se pedirá al pulsar el botón */
    }
  }

  function backToMenu() {
    dropNextRound();
    setView({ name: "menu" });
  }

  async function startGrammar(category: string | null) {
    sounds.pop();
    setError(null);
    setJob(null);
    setView({ name: "loading", title: "Preparando tus ejercicios", lines: GRAMMAR_LINES });
    try {
      const ready = nextRound.current;
      let jobId: string;
      if (ready && ready.category === category && ready.count === count) {
        jobId = ready.jobId; // ya estaba en marcha (o terminada)
        nextRound.current = null;
      } else {
        dropNextRound();
        jobId = (await api.startGrammar({ profile_id: profileId, language: language.code, category, count })).job_id;
      }
      const set = await waitForJob<GrammarSet>(jobId, setJob, waiting.next());
      setView({ name: "grammar", set });
      void prepareNextRound(set.category);
    } catch (err) {
      if (!(err instanceof JobCancelledError)) setError(err instanceof Error ? err.message : String(err));
      setView({ name: "menu" });
    }
  }

  async function finishGrammar(set: GrammarSet, answers: GrammarAnswer[]) {
    let xp: XpGain | null = null;
    try {
      xp = await api.saveGrammar({ profile_id: profileId, language: language.code, category: set.category, answers });
      reward(xp);
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    }
    if (answers.every((answer) => answer.is_correct)) burstConfetti();
    setView({ name: "grammar-done", set, answers, xp });
    void categories.reload();
  }

  async function startExam() {
    sounds.pop();
    dropNextRound(); // el simulacro no debe esperar detrás de una ronda que nadie ha pedido
    setError(null);
    setJob(null);
    setView({ name: "loading", title: `Preparando tu simulacro ${level}`, lines: EXAM_LINES });
    try {
      const { job_id } = await api.createExam({ profile_id: profileId, language: language.code, level });
      setView({ name: "exam", exam: await waitForJob<MockExam>(job_id, setJob, waiting.next()), grade: null });
    } catch (err) {
      if (!(err instanceof JobCancelledError)) setError(err instanceof Error ? err.message : String(err));
      setView({ name: "menu" });
    }
  }

  async function submitExam(exam: MockExam, answers: Record<string, string>) {
    try {
      const grade = await api.submitExam(exam.exam_id, answers);
      if (grade.score / grade.max_score >= 0.6) {
        sounds.levelUp();
        burstConfetti();
      }
      reward(grade.xp);
      setView({ name: "exam", exam, grade });
      void history.reload();
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    }
  }

  if (view.name === "loading") return <JobProgress job={job} mascot={language.mascot} title={view.title} lines={view.lines} onCancel={waiting.cancel} />;
  if (view.name === "grammar") {
    return (
      <GrammarSession
        set={view.set}
        onQuit={backToMenu}
        onFinish={(answers) => void finishGrammar(view.set, answers)}
      />
    );
  }
  if (view.name === "grammar-done") {
    const hits = view.answers.filter((answer) => answer.is_correct).length;
    const perfect = hits === view.answers.length;
    return (
      <div className="card flex flex-col items-center gap-4 p-8 text-center">
        <Mascot kind={language.mascot} mood={perfect ? "celebrate" : hits >= view.answers.length / 2 ? "happy" : "sad"} size={150} />
        <h1 className="text-4xl font-bold">{perfect ? "¡Ronda perfecta!" : "¡Ronda terminada!"}</h1>
        <ProgressRing value={hits / view.answers.length} size={120} stroke={12}>
          <span className="font-display text-3xl font-bold">
            {hits}/{view.answers.length}
          </span>
        </ProgressRing>
        <p className="font-semibold text-ink-soft">{view.set.label}</p>
        {view.xp && <p className="font-display text-2xl font-bold text-sunny-700">+{view.xp.amount} XP</p>}
        <div className="flex flex-wrap justify-center gap-3">
          <Button color="tangerine" onClick={() => void startGrammar(view.set.category)}>
            Otra ronda 🔁
          </Button>
          <Button color="white" onClick={backToMenu}>
            Volver
          </Button>
        </div>
      </div>
    );
  }
  if (view.name === "exam") {
    return (
      <MockExamView
        exam={view.exam}
        grade={view.grade}
        onSubmit={(answers) => void submitExam(view.exam, answers)}
        onClose={() => setView({ name: "menu" })}
      />
    );
  }

  // --- Menú ---
  const recommended = categories.data?.recommended;
  const examFocus = focus === "exam" || LEVELS.includes(focus);
  return (
    <div className="flex flex-col gap-8">
      <header className="flex items-center gap-4">
        <div className="raised grid h-16 w-16 place-items-center rounded-2xl bg-tangerine-500 text-4xl" style={{ "--raise-color": "var(--color-tangerine-700)" } as React.CSSProperties}>
          🎓
        </div>
        <div>
          <h1 className="text-4xl font-bold">Exámenes y ejercicios</h1>
          <p className="font-semibold text-ink-soft">Gramática a tu medida y simulacros de examen por nivel.</p>
        </div>
      </header>

      {error && <p className="rounded-2xl bg-coral-100 px-4 py-2 font-bold text-coral-700">{error}</p>}

      {/* Gramática */}
      <section>
        <div className="flex flex-wrap items-end justify-between gap-3">
          <div>
            <h2 className="text-2xl font-bold">🧩 Ejercicios de gramática</h2>
            <p className="font-semibold text-ink-soft">Elige un tema o deja que {language.mascot_name} elija tu punto débil.</p>
          </div>
          <div className="flex items-center gap-2">
            <span className="font-semibold text-ink-soft">Ejercicios:</span>
            {[5, 8, 10].map((n) => (
              <button
                key={n}
                onClick={() => setCount(n)}
                className={`cursor-pointer rounded-xl border-3 px-3 py-1 font-display font-bold ${
                  count === n ? "border-tangerine-500 bg-tangerine-100" : "border-[#efe6d8] bg-white"
                }`}
              >
                {n}
              </button>
            ))}
          </div>
        </div>

        <motion.button
          whileHover={{ y: -4 }}
          whileTap={{ scale: 0.98 }}
          onClick={() => void startGrammar(null)}
          className="raised pressable mt-4 flex w-full cursor-pointer items-center gap-4 rounded-[1.75rem] bg-tangerine-500 p-5 text-left text-white"
          style={{ "--raise-color": "var(--color-tangerine-700)" } as React.CSSProperties}
        >
          <Mascot kind={language.mascot} mood="happy" size={70} />
          <span>
            <span className="block font-display text-2xl font-bold">Practicar mi punto débil</span>
            <span className="font-semibold opacity-90">
              {recommended
                ? `Según tus errores: ${categories.data?.categories.find((c) => c.code === recommended)?.label ?? recommended}`
                : "Aún no hay errores guardados: empezamos por los tiempos verbales"}
            </span>
          </span>
        </motion.button>

        {categories.error && (
          <p className="mt-3 font-semibold text-coral-700">
            No he podido cargar las categorías.{" "}
            <button className="cursor-pointer underline" onClick={() => void categories.reload()}>
              Reintentar
            </button>
          </p>
        )}
        <div className="mt-4 grid gap-3 sm:grid-cols-2 xl:grid-cols-3">
          {categories.data?.categories.map((category) => {
            const accuracy = category.total ? Math.round((category.correct / category.total) * 100) : null;
            const highlighted = focus === category.code || recommended === category.code;
            return (
              <motion.button
                key={category.code}
                whileHover={{ y: -4 }}
                whileTap={{ scale: 0.97 }}
                onClick={() => void startGrammar(category.code)}
                className={`card flex cursor-pointer flex-col gap-1 p-4 text-left ${highlighted ? "ring-4 ring-tangerine-500" : ""}`}
              >
                <span className="font-display text-lg font-bold">{category.label}</span>
                {category.examples[0] && (
                  <span className="text-sm text-ink-soft">
                    Ej.: <span className="font-semibold italic">{category.examples[0]}</span>
                  </span>
                )}
                <span className="mt-1 flex flex-wrap gap-1">
                  {category.errors > 0 && (
                    <span className="rounded-full bg-coral-100 px-2 py-0.5 text-xs font-bold text-coral-700">
                      ⚠ {category.errors} errores tuyos
                    </span>
                  )}
                  {accuracy !== null && (
                    <span className="rounded-full bg-mint-100 px-2 py-0.5 text-xs font-bold text-mint-700">
                      ✓ {accuracy}% en ejercicios
                    </span>
                  )}
                </span>
              </motion.button>
            );
          })}
        </div>
      </section>

      {/* Simulacros */}
      <section className={`card p-5 ${examFocus ? "ring-4 ring-grape-500" : ""}`}>
        <div className="flex flex-col gap-4 sm:flex-row sm:items-center">
          <div className="flex-1">
            <h2 className="text-2xl font-bold">📝 Simulacro de examen</h2>
            <p className="font-semibold text-ink-soft">
              Gramática y vocabulario + comprensión lectora + writing. Se corrige al entregarlo, como en el examen real.
            </p>
            <div className="mt-3 flex flex-wrap gap-2">
              {LEVELS.map((item) => (
                <button
                  key={item}
                  onClick={() => setLevel(item)}
                  className={`cursor-pointer rounded-xl border-3 px-4 py-1.5 font-display text-lg font-bold transition ${
                    level === item ? "border-grape-500 bg-grape-500 text-white" : "border-[#efe6d8] bg-white hover:border-grape-300"
                  }`}
                >
                  {item}
                </button>
              ))}
            </div>
          </div>
          <Button color="grape" size="lg" onClick={() => void startExam()}>
            Empezar simulacro {level}
          </Button>
        </div>

        {history.data && history.data.length > 0 && (
          <div className="mt-5">
            <h3 className="font-display text-lg font-bold">Tus últimos simulacros</h3>
            <div className="mt-2 flex flex-wrap gap-2">
              {history.data.map((item) => {
                const ratio = item.score / item.max_score;
                return (
                  <span
                    key={item.id}
                    className={`rounded-2xl px-3 py-1.5 font-semibold ${ratio >= 0.6 ? "bg-mint-100 text-mint-700" : "bg-coral-100 text-coral-700"}`}
                  >
                    {new Date(item.created_at).toLocaleDateString("es-ES")} · {item.level} · {item.score}/{item.max_score}
                  </span>
                );
              })}
            </div>
          </div>
        )}
      </section>
    </div>
  );
}
