import { motion } from "motion/react";
import { useState } from "react";
import { Link } from "react-router";
import type { ExamGrade, MockExam } from "../../api";
import { Button } from "../../components/Button";
import { Mascot } from "../../components/Mascot";
import { ProgressRing } from "../../components/ProgressBar";
import { useCourse } from "../../lib/course";
import { sounds } from "../../lib/sounds";

type Part = "use" | "reading" | "writing";

export function MockExamView({
  exam,
  onSubmit,
  grade,
  onClose,
}: {
  exam: MockExam;
  onSubmit: (answers: Record<string, string>) => void;
  grade: ExamGrade | null;
  onClose: () => void;
}) {
  const { language } = useCourse();
  const [part, setPart] = useState<Part>("use");
  const [answers, setAnswers] = useState<Record<string, string>>({});
  const total = exam.use_of_language.length + exam.reading.questions.length;
  const answered = Object.keys(answers).length;
  const results = new Map(grade?.results.map((result) => [result.id, result]));

  function choose(id: string, option: string) {
    if (grade) return;
    sounds.click();
    setAnswers((current) => ({ ...current, [id]: option }));
  }

  return (
    <div className="flex flex-col gap-5">
      <header className="card flex flex-wrap items-center gap-4 p-5">
        <Mascot kind={language.mascot} mood={grade ? (grade.score / grade.max_score >= 0.6 ? "celebrate" : "sad") : "idle"} size={80} />
        <div className="flex-1">
          <p className="font-display text-sm font-bold uppercase tracking-widest text-tangerine-500">Simulacro · {exam.level}</p>
          <h1 className="text-3xl font-bold">
            {grade ? `Tu nota: ${grade.score}/${grade.max_score}` : `Examen de ${language.label.toLowerCase()}`}
          </h1>
          {!grade && <p className="font-semibold text-ink-soft">{answered} de {total} preguntas respondidas</p>}
        </div>
        {grade && (
          <ProgressRing value={grade.score / grade.max_score} size={90} stroke={10}>
            <span className="font-display text-xl font-bold">{Math.round((grade.score / grade.max_score) * 100)}%</span>
          </ProgressRing>
        )}
      </header>

      <nav className="flex gap-2 rounded-2xl bg-[#f3eadc] p-1.5">
        {(
          [
            ["use", "1 · Gramática y vocabulario"],
            ["reading", "2 · Comprensión lectora"],
            ["writing", "3 · Writing"],
          ] as [Part, string][]
        ).map(([key, label]) => (
          <button
            key={key}
            onClick={() => setPart(key)}
            className={`flex-1 cursor-pointer rounded-xl px-3 py-2 font-display font-semibold transition ${
              part === key ? "raised bg-white text-tangerine-700" : "text-ink-soft hover:bg-white/60"
            }`}
            style={{ "--raise-color": "#e2d6c3" } as React.CSSProperties}
          >
            {label}
          </button>
        ))}
      </nav>

      {part === "use" && (
        <div className="flex flex-col gap-3">
          {exam.use_of_language.map((question, index) => (
            <Question
              key={question.id}
              number={index + 1}
              text={question.sentence}
              options={question.options}
              chosen={answers[question.id]}
              result={results.get(question.id)}
              onChoose={(option) => choose(question.id, option)}
            />
          ))}
        </div>
      )}

      {part === "reading" && (
        <div className="grid gap-4 lg:grid-cols-2">
          <article className="card max-h-[32rem] overflow-y-auto p-5">
            <h2 className="text-2xl font-bold">{exam.reading.title}</h2>
            <p className="mt-3 whitespace-pre-wrap text-lg leading-relaxed">{exam.reading.text}</p>
          </article>
          <div className="flex flex-col gap-3">
            {exam.reading.questions.map((question, index) => (
              <Question
                key={question.id}
                number={index + 1}
                text={question.question}
                options={question.options}
                chosen={answers[question.id]}
                result={results.get(question.id)}
                onChoose={(option) => choose(question.id, option)}
              />
            ))}
          </div>
        </div>
      )}

      {part === "writing" && (
        <div className="card flex flex-col gap-3 p-5">
          <p className="font-display text-sm font-bold uppercase tracking-widest text-teal-700">
            {exam.writing.mode === "exam" ? "Writing con rúbrica oficial" : "Writing (corrección libre)"}
          </p>
          <h2 className="text-2xl font-bold">{exam.writing.title}</h2>
          <p className="whitespace-pre-wrap font-semibold">{exam.writing.prompt}</p>
          <p className="text-sm text-ink-soft">
            El writing se corrige aparte en el apartado Writing (tarda unos minutos y da XP extra).
          </p>
          <Link
            to={exam.writing.mode === "exam" && exam.writing.skill ? `../writing?focus=${exam.writing.skill}` : "../writing"}
            relative="path"
            className="w-fit"
          >
            <Button color="teal">Hacer el writing ✍️</Button>
          </Link>
        </div>
      )}

      <div className="flex flex-wrap items-center justify-between gap-3">
        <Button color="white" onClick={onClose}>
          {grade ? "Volver a exámenes" : "Salir"}
        </Button>
        {!grade && (
          <Button
            color="tangerine"
            disabled={answered === 0}
            onClick={() => {
              if (answered < total && !window.confirm(`Te faltan ${total - answered} preguntas. ¿Entregar igualmente?`)) return;
              onSubmit(answers);
            }}
          >
            Entregar examen 📨
          </Button>
        )}
      </div>
    </div>
  );
}

function Question({
  number,
  text,
  options,
  chosen,
  result,
  onChoose,
}: {
  number: number;
  text: string;
  options: string[];
  chosen?: string;
  result?: ExamGrade["results"][number];
  onChoose: (option: string) => void;
}) {
  return (
    <motion.div initial={{ opacity: 0, y: 10 }} animate={{ opacity: 1, y: 0 }} className="card p-4">
      <p className="text-lg font-semibold">
        <span className="mr-2 font-display font-bold text-tangerine-500">{number}.</span>
        {text}
      </p>
      <div className="mt-3 flex flex-wrap gap-2">
        {options.map((option) => {
          const isChosen = chosen === option;
          const isAnswer = result?.answer === option;
          const style = result
            ? isAnswer
              ? "border-mint-500 bg-mint-100 text-mint-700"
              : isChosen
                ? "border-coral-500 bg-coral-100 text-coral-700 line-through"
                : "border-[#efe6d8] opacity-60"
            : isChosen
              ? "border-tangerine-500 bg-tangerine-100"
              : "border-[#efe6d8] hover:border-tangerine-300";
          return (
            <button
              key={option}
              disabled={Boolean(result)}
              onClick={() => onChoose(option)}
              className={`cursor-pointer rounded-xl border-3 bg-white px-3 py-1.5 font-semibold transition ${style}`}
            >
              {option}
            </button>
          );
        })}
      </div>
      {result && (
        <p className={`mt-2 text-sm font-semibold ${result.correct ? "text-mint-700" : "text-coral-700"}`}>
          {result.correct ? "✓ ¡Correcto! " : "✗ "}
          <span className="text-ink-soft">{result.explanation}</span>
        </p>
      )}
    </motion.div>
  );
}
