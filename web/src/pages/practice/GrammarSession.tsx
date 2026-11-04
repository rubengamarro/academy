import { AnimatePresence, motion } from "motion/react";
import { useCallback, useEffect, useState } from "react";
import type { GrammarAnswer, GrammarSet } from "../../api";
import { Button } from "../../components/Button";
import { Mascot } from "../../components/Mascot";
import { ProgressBar } from "../../components/ProgressBar";
import { useCourse } from "../../lib/course";
import { sounds } from "../../lib/sounds";

type Props = { set: GrammarSet; onFinish: (answers: GrammarAnswer[]) => void; onQuit: () => void };

/** Una ronda de ejercicios, tarjeta a tarjeta: elegir, comprobar, continuar. */
export function GrammarSession({ set, onFinish, onQuit }: Props) {
  const { language } = useCourse();
  const [index, setIndex] = useState(0);
  const [selected, setSelected] = useState<string | null>(null);
  const [checked, setChecked] = useState(false);
  const [answers, setAnswers] = useState<GrammarAnswer[]>([]);
  const [combo, setCombo] = useState(0);

  const exercise = set.exercises[index];
  const correct = checked && selected === exercise.answer;
  const [before, after] = exercise.sentence.split("___");

  const check = useCallback(() => {
    if (!selected || checked) return;
    const isCorrect = selected === exercise.answer;
    if (isCorrect) sounds.correct();
    else sounds.wrong();
    setCombo((current) => (isCorrect ? current + 1 : 0));
    setChecked(true);
    setAnswers((current) => [
      ...current,
      { sentence: exercise.sentence, correct_answer: exercise.answer, given_answer: selected, is_correct: isCorrect },
    ]);
  }, [selected, checked, exercise]);

  const next = useCallback(() => {
    if (index + 1 >= set.exercises.length) {
      onFinish(answers);
      return;
    }
    setIndex(index + 1);
    setSelected(null);
    setChecked(false);
  }, [index, set.exercises.length, answers, onFinish]);

  // Teclado: 1-4 para elegir, Enter para comprobar / continuar.
  useEffect(() => {
    const onKey = (event: KeyboardEvent) => {
      const number = Number(event.key);
      if (!checked && number >= 1 && number <= exercise.options.length) {
        sounds.click();
        setSelected(exercise.options[number - 1]);
      }
      if (event.key === "Enter") (checked ? next : check)();
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [checked, exercise, check, next]);

  return (
    <div className="flex min-h-[70vh] flex-col">
      <div className="flex items-center gap-4">
        <button onClick={onQuit} className="cursor-pointer text-3xl text-ink-soft hover:text-ink" aria-label="Salir">
          ✕
        </button>
        <ProgressBar value={(index + (checked ? 1 : 0)) / set.exercises.length} color="bg-tangerine-500" />
        <AnimatePresence>
          {combo >= 2 && (
            <motion.span
              key={combo}
              initial={{ scale: 1.6, rotate: -10 }}
              animate={{ scale: 1, rotate: 0 }}
              className="whitespace-nowrap font-display text-lg font-bold text-tangerine-500"
            >
              🔥 {combo} seguidas
            </motion.span>
          )}
        </AnimatePresence>
      </div>

      <AnimatePresence mode="wait">
        <motion.div
          key={index}
          initial={{ x: 80, opacity: 0 }}
          animate={{ x: 0, opacity: 1 }}
          exit={{ x: -80, opacity: 0 }}
          transition={{ type: "spring", stiffness: 200, damping: 22 }}
          className="mt-8 flex flex-1 flex-col"
        >
          <div className="flex items-center gap-3">
            <Mascot kind={language.mascot} size={80} mood={checked ? (correct ? "happy" : "sad") : "idle"} />
            <div className="rounded-3xl rounded-bl-md border-3 border-[#efe6d8] bg-white px-4 py-2 font-display text-lg font-semibold">
              Completa la frase · <span className="text-tangerine-500">{set.label}</span>
            </div>
          </div>

          <p className="mt-8 text-center text-2xl font-bold leading-relaxed sm:text-3xl">
            {before}
            <span
              className={`mx-1 inline-block min-w-24 rounded-xl border-3 border-dashed px-3 align-middle ${
                checked
                  ? correct
                    ? "border-mint-500 bg-mint-100 text-mint-700"
                    : "border-coral-500 bg-coral-100 text-coral-700"
                  : selected
                    ? "border-grape-500 bg-grape-100 text-grape-700"
                    : "border-grape-300"
              }`}
            >
              {selected ?? " "}
            </span>
            {after}
          </p>

          <div className="mx-auto mt-10 grid w-full max-w-xl gap-3 sm:grid-cols-2">
            {exercise.options.map((option, i) => {
              const isAnswer = checked && option === exercise.answer;
              const isWrongPick = checked && option === selected && !correct;
              return (
                <motion.button
                  key={option}
                  whileTap={{ scale: 0.96 }}
                  disabled={checked}
                  onClick={() => {
                    sounds.click();
                    setSelected(option);
                  }}
                  className={`raised pressable flex cursor-pointer items-center gap-3 rounded-2xl border-3 bg-white px-4 py-4 text-left font-display text-xl font-semibold ${
                    isAnswer
                      ? "border-mint-500 bg-mint-100"
                      : isWrongPick
                        ? "border-coral-500 bg-coral-100"
                        : selected === option
                          ? "border-grape-500 bg-grape-100"
                          : "border-[#efe6d8]"
                  }`}
                  style={{ "--raise-color": "#e5dccd" } as React.CSSProperties}
                >
                  <span className="grid h-8 w-8 place-items-center rounded-lg border-2 border-[#e5dccd] text-sm text-ink-soft">
                    {i + 1}
                  </span>
                  {option}
                </motion.button>
              );
            })}
          </div>
        </motion.div>
      </AnimatePresence>

      {/* Barra inferior: comprobar / resultado */}
      <motion.div
        layout
        className={`mt-8 rounded-[1.75rem] p-5 ${checked ? (correct ? "bg-mint-100" : "bg-coral-100") : "bg-transparent"}`}
      >
        {checked && (
          <motion.div initial={{ y: 20, opacity: 0 }} animate={{ y: 0, opacity: 1 }} className="mb-3">
            <p className={`font-display text-2xl font-bold ${correct ? "text-mint-700" : "text-coral-700"}`}>
              {correct ? ["¡Genial!", "¡Perfecto!", "¡Eso es!", "¡Muy bien!"][index % 4] : `Solución: ${exercise.answer}`}
            </p>
            {exercise.explanation && <p className="font-semibold text-ink">{exercise.explanation}</p>}
          </motion.div>
        )}
        <div className="flex justify-end">
          {checked ? (
            <Button color={correct ? "mint" : "coral"} size="lg" onClick={next} silent>
              {index + 1 >= set.exercises.length ? "Ver resultado" : "Continuar"}
            </Button>
          ) : (
            <Button color="tangerine" size="lg" disabled={!selected} onClick={check} silent>
              Comprobar
            </Button>
          )}
        </div>
      </motion.div>
    </div>
  );
}
