import { motion } from "motion/react";
import { Link } from "react-router";
import { Flag } from "../components/Flag";
import { Mascot } from "../components/Mascot";
import { ProgressBar, ProgressRing } from "../components/ProgressBar";
import { TutorChat } from "../components/TutorChat";
import { useCourse } from "../lib/course";

const CARDS = [
  {
    to: "speaking",
    title: "Speaking",
    text: "Habla por voz con personajes y con tu mascota.",
    icon: "🎙️",
    bg: "bg-bubblegum-500",
    shadow: "var(--color-bubblegum-700)",
  },
  {
    to: "writing",
    title: "Writing",
    text: "Escribe y descubre tus errores subrayados.",
    icon: "✍️",
    bg: "bg-teal-500",
    shadow: "var(--color-teal-700)",
  },
  {
    to: "practice",
    title: "Exámenes y ejercicios",
    text: "Gramática a tu medida y simulacros por nivel.",
    icon: "🎓",
    bg: "bg-tangerine-500",
    shadow: "var(--color-tangerine-700)",
  },
];

export function CourseHome() {
  const { dashboard, language } = useCourse();
  const goal = dashboard.today_xp / dashboard.daily_goal_xp;
  const unlocked = dashboard.achievements.filter((a) => a.unlocked_at).length;

  return (
    <div className="flex flex-col gap-6">
      {/* Saludo */}
      <section className="card relative overflow-hidden p-6">
        <div className="absolute -right-10 -top-10 h-48 w-48 rounded-full bg-sunny-100" />
        <div className="relative flex flex-col items-center gap-4 sm:flex-row">
          <Mascot kind={language.mascot} mood="happy" size={130} />
          <div className="text-center sm:text-left">
            <p className="font-display text-sm font-semibold uppercase tracking-widest text-grape-500">
              <Flag code={language.code} className="h-4 w-6" /> {language.label} · nivel {dashboard.cefr_level}
            </p>
            <h1 className="text-3xl font-bold sm:text-4xl">¡Hola, {dashboard.profile_name}!</h1>
            <p className="mt-1 font-semibold text-ink-soft">
              Soy {language.mascot_name} y te acompañaré en {language.label.toLowerCase()}.{" "}
              {dashboard.streak > 0
                ? `¡Llevas ${dashboard.streak} día${dashboard.streak > 1 ? "s" : ""} seguidos! 🔥`
                : "¡Hoy es un gran día para empezar una racha!"}
            </p>
          </div>
        </div>
      </section>

      <TutorChat />

      {/* Progreso del día y nivel */}
      <section className="grid gap-4 sm:grid-cols-2">
        <div className="card flex items-center gap-4 p-5">
          <ProgressRing value={goal} size={84} stroke={10}>
            <span className="text-2xl">{goal >= 1 ? "🏆" : "🎯"}</span>
          </ProgressRing>
          <div>
            <p className="font-display text-lg font-bold">Objetivo diario</p>
            <p className="font-semibold text-ink-soft">
              {dashboard.today_xp} / {dashboard.daily_goal_xp} XP{goal >= 1 ? " · ¡Cumplido!" : ""}
            </p>
          </div>
        </div>
        <div className="card p-5">
          <div className="flex items-center justify-between">
            <p className="font-display text-lg font-bold">Nivel {dashboard.level.level}</p>
            <p className="text-sm font-semibold text-ink-soft">
              {dashboard.level.xp_into_level} / {dashboard.level.xp_for_next} XP
            </p>
          </div>
          <ProgressBar value={dashboard.level.progress} className="mt-3" />
          <p className="mt-2 text-sm text-ink-soft">
            {dashboard.level.xp_for_next - dashboard.level.xp_into_level} XP para el nivel {dashboard.level.level + 1}
          </p>
        </div>
      </section>

      {/* Apartados */}
      <section className="grid gap-4 md:grid-cols-3">
        {CARDS.map((card, index) => (
          <motion.div
            key={card.to}
            initial={{ y: 30, opacity: 0 }}
            animate={{ y: 0, opacity: 1 }}
            transition={{ delay: 0.1 + index * 0.08 }}
            whileHover={{ y: -6, rotate: index === 1 ? 0 : index === 0 ? -1.5 : 1.5 }}
          >
            <Link
              to={card.to}
              className={`raised pressable flex h-full flex-col gap-2 rounded-[1.75rem] p-5 text-white ${card.bg}`}
              style={{ "--raise-color": card.shadow } as React.CSSProperties}
            >
              <span className="text-5xl">{card.icon}</span>
              <span className="font-display text-2xl font-bold">{card.title}</span>
              <span className="font-semibold opacity-90">{card.text}</span>
            </Link>
          </motion.div>
        ))}
      </section>

      {/* Logros */}
      <section className="card p-5">
        <div className="flex items-baseline justify-between">
          <h2 className="text-2xl font-bold">Logros</h2>
          <p className="font-semibold text-ink-soft">
            {unlocked} / {dashboard.achievements.length}
          </p>
        </div>
        <div className="mt-4 grid grid-cols-3 gap-3 sm:grid-cols-4 lg:grid-cols-6">
          {dashboard.achievements.map((achievement) => {
            const done = Boolean(achievement.unlocked_at);
            return (
              <motion.div
                key={achievement.code}
                whileHover={{ scale: 1.08, rotate: done ? -4 : 0 }}
                title={`${achievement.title}: ${achievement.description}`}
                className={`flex flex-col items-center gap-1 rounded-2xl p-3 text-center ${
                  done ? "bg-sunny-100" : "bg-[#f5efe6] grayscale"
                }`}
              >
                <span className={`text-4xl ${done ? "" : "opacity-30"}`}>{done ? achievement.icon : "🔒"}</span>
                <span className="text-xs font-bold leading-tight">{achievement.title}</span>
              </motion.div>
            );
          })}
        </div>
      </section>
    </div>
  );
}
