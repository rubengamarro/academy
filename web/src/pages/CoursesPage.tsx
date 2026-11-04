import { motion } from "motion/react";
import { useState } from "react";
import { Link, useNavigate, useParams } from "react-router";
import { api, type Language } from "../api";
import { AvatarBadge } from "../components/Avatar";
import { Button } from "../components/Button";
import { Flag } from "../components/Flag";
import { Mascot } from "../components/Mascot";
import { Modal } from "../components/Modal";
import { sounds } from "../lib/sounds";
import { useAsync } from "../lib/useAsync";

const LEVELS = [
  { code: "A1", label: "Principiante", text: "Sé decir hola y poco más" },
  { code: "A2", label: "Básico", text: "Me defiendo en situaciones sencillas" },
  { code: "B1", label: "Intermedio", text: "Puedo mantener una conversación" },
  { code: "B2", label: "Intermedio alto", text: "Hablo con soltura de muchos temas" },
  { code: "C1", label: "Avanzado", text: "Me expreso con fluidez y precisión" },
  { code: "C2", label: "Maestría", text: "Casi como un nativo" },
];

export function CoursesPage() {
  const profileId = Number(useParams().profileId);
  const navigate = useNavigate();
  const profile = useAsync(() => api.profile(profileId), [profileId]);
  const languages = useAsync(api.languages, []);
  const [picking, setPicking] = useState<Language | null>(null);
  const [adding, setAdding] = useState(false);

  if (!profile.data || !languages.data) {
    return <p className="p-10 text-center font-display text-xl text-ink-soft">Cargando...</p>;
  }

  const byCode = Object.fromEntries(languages.data.map((language) => [language.code, language]));
  const started = new Set(profile.data.courses.map((course) => course.language));
  const showPicker = adding || profile.data.courses.length === 0;

  async function start(language: Language, level: string) {
    await api.startCourse(profileId, language.code, level);
    sounds.correct();
    navigate(`/p/${profileId}/${language.code}`);
  }

  return (
    <main className="mx-auto max-w-5xl px-4 py-8">
      <header className="flex items-center justify-between">
        <Link to="/" className="flex items-center gap-3">
          <AvatarBadge value={profile.data.avatar} size="h-14 w-14 text-3xl" />
          <div>
            <p className="text-sm font-semibold text-ink-soft">Hola,</p>
            <p className="font-display text-2xl font-bold">{profile.data.name}</p>
          </div>
        </Link>
        <Link to="/" className="font-display font-semibold text-grape-500 hover:underline">
          Cambiar de perfil
        </Link>
      </header>

      {profile.data.courses.length > 0 && (
        <section className="mt-10">
          <h1 className="text-3xl font-bold">Tus idiomas</h1>
          <div className="mt-5 grid gap-5 sm:grid-cols-2 lg:grid-cols-3">
            {profile.data.courses.map((course, index) => {
              const language = byCode[course.language];
              if (!language) return null;
              return (
                <motion.div
                  key={course.language}
                  initial={{ y: 30, opacity: 0 }}
                  animate={{ y: 0, opacity: 1 }}
                  transition={{ delay: index * 0.08 }}
                  whileHover={{ y: -6 }}
                >
                  <Link to={`/p/${profileId}/${course.language}`} className="card flex items-center gap-4 p-5">
                    <Mascot kind={language.mascot} size={90} />
                    <div>
                      <p className="font-display text-2xl font-bold">
                        <Flag code={language.code} /> {language.label}
                      </p>
                      <p className="font-semibold text-ink-soft">
                        Nivel {course.level} · con {language.mascot_name}
                      </p>
                    </div>
                  </Link>
                </motion.div>
              );
            })}
          </div>
          {!adding && (
            <Button color="teal" className="mt-6" onClick={() => setAdding(true)}>
              + Aprender otro idioma
            </Button>
          )}
        </section>
      )}

      {showPicker && (
        <section className="mt-10">
          <h2 className="text-3xl font-bold">¿Qué idioma quieres aprender?</h2>
          <p className="mt-1 font-semibold text-ink-soft">Cada idioma tiene su propia mascota que te acompañará.</p>
          <div className="mt-6 grid grid-cols-2 gap-4 sm:grid-cols-3 lg:grid-cols-4">
            {languages.data.map((language, index) => (
              <motion.button
                key={language.code}
                initial={{ scale: 0.5, opacity: 0 }}
                animate={{ scale: 1, opacity: 1 }}
                transition={{ type: "spring", delay: index * 0.05 }}
                whileHover={{ y: -8, rotate: index % 2 ? 2 : -2 }}
                whileTap={{ scale: 0.95 }}
                disabled={started.has(language.code)}
                onClick={() => {
                  sounds.pop();
                  setPicking(language);
                }}
                className="card flex cursor-pointer flex-col items-center gap-1 p-4 disabled:cursor-not-allowed disabled:opacity-40"
              >
                <Mascot kind={language.mascot} mood="happy" size={100} />
                <span className="font-display text-xl font-bold">
                  <Flag code={language.code} /> {language.label}
                </span>
                <span className="text-sm font-semibold text-ink-soft">
                  {language.native_name} · {language.mascot_name}
                </span>
              </motion.button>
            ))}
          </div>
        </section>
      )}

      <Modal open={picking !== null} onClose={() => setPicking(null)}>
        {picking && (
          <>
            <div className="flex flex-col items-center text-center">
              <Mascot kind={picking.mascot} mood="talking" size={120} />
              <h2 className="text-2xl font-bold">
                ¡Hola! Soy {picking.mascot_name} <Flag code={picking.code} />
              </h2>
              <p className="font-semibold text-ink-soft">¿Qué nivel de {picking.label.toLowerCase()} tienes?</p>
            </div>
            <div className="mt-5 grid gap-2">
              {LEVELS.map((level) => (
                <button
                  key={level.code}
                  onClick={() => void start(picking, level.code)}
                  className="group flex cursor-pointer items-center gap-4 rounded-2xl border-3 border-[#efe6d8] p-3 text-left transition hover:border-grape-500 hover:bg-grape-100"
                >
                  <span className="grid h-12 w-12 shrink-0 place-items-center rounded-xl bg-grape-500 font-display text-lg font-bold text-white group-hover:animate-wiggle">
                    {level.code}
                  </span>
                  <span>
                    <span className="block font-display text-lg font-semibold">{level.label}</span>
                    <span className="text-sm text-ink-soft">{level.text}</span>
                  </span>
                </button>
              ))}
            </div>
          </>
        )}
      </Modal>
    </main>
  );
}
