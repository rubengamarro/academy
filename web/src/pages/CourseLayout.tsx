import { motion } from "motion/react";
import { useCallback, useState } from "react";
import { Link, NavLink, Outlet, useParams } from "react-router";
import { api, type XpGain } from "../api";
import { useCelebrate } from "../components/Celebrations";
import { Flag } from "../components/Flag";
import { Mascot } from "../components/Mascot";
import { ProgressRing } from "../components/ProgressBar";
import type { CourseContext } from "../lib/course";
import { isMuted, setMuted } from "../lib/sounds";
import { useAsync } from "../lib/useAsync";

const SECTIONS = [
  { to: "", label: "Inicio", icon: "🏠", active: "bg-grape-500", end: true },
  { to: "speaking", label: "Speaking", icon: "🎙️", active: "bg-bubblegum-500", end: false },
  { to: "writing", label: "Writing", icon: "✍️", active: "bg-teal-500", end: false },
  { to: "practice", label: "Exámenes", icon: "🎓", active: "bg-tangerine-500", end: false },
];

export function CourseLayout() {
  const params = useParams();
  const profileId = Number(params.profileId);
  const code = params.lang ?? "en";
  const { data: dashboard, error, reload } = useAsync(() => api.dashboard(profileId, code), [profileId, code]);
  const celebrate = useCelebrate();
  const [muted, setMutedState] = useState(isMuted());

  const reward = useCallback(
    (gain: XpGain | null | undefined) => {
      if (!gain) return;
      celebrate(gain, dashboard?.language.mascot);
      void reload();
    },
    [celebrate, dashboard?.language.mascot, reload],
  );

  if (error) {
    return (
      <div className="p-10 text-center">
        <p className="font-display text-xl text-coral-500">{error}</p>
        <Link to={`/p/${profileId}`} className="font-semibold text-grape-500 underline">
          Volver a mis idiomas
        </Link>
      </div>
    );
  }
  if (!dashboard) return <p className="p-10 text-center font-display text-xl text-ink-soft">Cargando...</p>;

  const language = dashboard.language;
  const context: CourseContext = { profileId, language, dashboard, refresh: reload, reward };
  const goal = dashboard.today_xp / dashboard.daily_goal_xp;

  return (
    <div className="min-h-screen pb-24 lg:pb-0">
      {/* Barra superior: idioma, racha, XP, nivel y objetivo diario */}
      <header className="sticky top-0 z-40 border-b-3 border-[#efe6d8] bg-cream/90 backdrop-blur">
        <div className="mx-auto flex max-w-6xl items-center gap-3 px-4 py-2">
          <Link to={`/p/${profileId}`} className="flex items-center gap-2" title="Cambiar de idioma">
            <Mascot kind="fox" size={44} hat="graduate" />
            <span className="hidden font-display text-2xl font-bold text-grape-500 sm:inline">Academia</span>
          </Link>
          <Link
            to={`/p/${profileId}`}
            className="ml-2 rounded-xl border-3 border-[#efe6d8] bg-white px-2 py-1 text-2xl hover:border-grape-300"
            title="Cambiar de idioma"
          >
            <Flag code={language.code} className="h-6 w-9" />
          </Link>
          <div className="ml-auto flex items-center gap-2 sm:gap-4">
            <Stat icon="🔥" value={dashboard.streak} title="Días seguidos" color="text-tangerine-500" pulse={dashboard.streak > 0} />
            <Stat icon="⚡" value={dashboard.xp} title="Experiencia" color="text-sunny-700" />
            <div className="flex items-center gap-1" title="Tu nivel">
              <span className="grid h-9 w-9 place-items-center rounded-full bg-grape-500 font-display font-bold text-white">
                {dashboard.level.level}
              </span>
            </div>
            <div title={`Objetivo diario: ${dashboard.today_xp}/${dashboard.daily_goal_xp} XP`}>
              <ProgressRing value={goal} size={40} stroke={6}>
                <span className="text-xs">{goal >= 1 ? "🏆" : "🎯"}</span>
              </ProgressRing>
            </div>
            <button
              onClick={() => {
                setMuted(!muted);
                setMutedState(!muted);
              }}
              className="cursor-pointer text-xl"
              title={muted ? "Activar sonidos" : "Silenciar"}
            >
              {muted ? "🔇" : "🔊"}
            </button>
          </div>
        </div>
      </header>

      <div className="mx-auto flex max-w-6xl gap-6 px-4 py-6">
        {/* Navegación lateral (escritorio) */}
        <nav className="sticky top-24 hidden h-fit w-56 shrink-0 flex-col gap-2 lg:flex">
          {SECTIONS.map((section) => (
            <NavLink
              key={section.label}
              to={section.to}
              end={section.end}
              className={({ isActive }) =>
                `flex items-center gap-3 rounded-2xl px-4 py-3 font-display text-lg font-semibold uppercase tracking-wide transition ${
                  isActive ? `${section.active} raised text-white` : "hover:bg-white"
                }`
              }
              style={{ "--raise-color": "rgb(0 0 0 / 0.18)" } as React.CSSProperties}
            >
              <span className="text-2xl">{section.icon}</span>
              {section.label}
            </NavLink>
          ))}
          <div className="card mt-4 flex flex-col items-center p-4 text-center">
            <Mascot kind={language.mascot} size={90} />
            <p className="font-display font-semibold">{language.mascot_name}</p>
            <p className="text-sm text-ink-soft">
              {language.label} · {dashboard.cefr_level}
            </p>
          </div>
        </nav>

        <motion.main
          key={code}
          initial={{ opacity: 0, y: 20 }}
          animate={{ opacity: 1, y: 0 }}
          className="min-w-0 flex-1"
        >
          <Outlet context={context} />
        </motion.main>
      </div>

      {/* Navegación inferior (móvil) */}
      <nav className="fixed inset-x-0 bottom-0 z-40 flex justify-around border-t-3 border-[#efe6d8] bg-white py-2 lg:hidden">
        {SECTIONS.map((section) => (
          <NavLink
            key={section.label}
            to={section.to}
            end={section.end}
            className={({ isActive }) =>
              `flex flex-col items-center rounded-xl px-3 py-1 text-xs font-bold ${isActive ? `${section.active} text-white` : ""}`
            }
          >
            <span className="text-2xl">{section.icon}</span>
            {section.label}
          </NavLink>
        ))}
      </nav>
    </div>
  );
}

function Stat({ icon, value, title, color, pulse }: {
  icon: string;
  value: number;
  title: string;
  color: string;
  pulse?: boolean;
}) {
  return (
    <motion.div
      key={value}
      initial={{ scale: 1.4 }}
      animate={{ scale: 1 }}
      className={`flex items-center gap-1 font-display text-lg font-bold ${color}`}
      title={title}
    >
      <motion.span
        animate={pulse ? { scale: [1, 1.2, 1] } : undefined}
        transition={{ duration: 1.5, repeat: Infinity }}
      >
        {icon}
      </motion.span>
      {value}
    </motion.div>
  );
}
