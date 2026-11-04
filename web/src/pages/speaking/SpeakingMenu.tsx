import { motion } from "motion/react";
import { useState } from "react";
import { useNavigate, useSearchParams } from "react-router";
import { api } from "../../api";
import { Mascot } from "../../components/Mascot";
import { useCourse } from "../../lib/course";
import { sounds } from "../../lib/sounds";
import { useAsync } from "../../lib/useAsync";
import { partnerBg } from "./PartnerAvatar";

export function SpeakingMenu() {
  const { profileId, language } = useCourse();
  const navigate = useNavigate();
  const focus = useSearchParams()[0].get("focus") ?? "";
  const { data: cast, error } = useAsync(api.cast, []);
  const [starting, setStarting] = useState<string | null>(null);
  const [failure, setFailure] = useState<string | null>(null);

  async function start(choice: { character_id?: string; topic_id?: string }, key: string) {
    sounds.pop();
    setStarting(key);
    setFailure(null);
    try {
      const { session_id, partner } = await api.startSpeaking({
        profile_id: profileId,
        language: language.code,
        ...choice,
      });
      navigate(`chat/${session_id}`, { state: { partner } });
    } catch (err) {
      setFailure(err instanceof Error ? err.message : String(err));
      setStarting(null);
    }
  }

  return (
    <div className="flex flex-col gap-8">
      <header className="flex items-center gap-4">
        <div className="raised grid h-16 w-16 place-items-center rounded-2xl bg-bubblegum-500 text-4xl" style={{ "--raise-color": "var(--color-bubblegum-700)" } as React.CSSProperties}>
          🎙️
        </div>
        <div>
          <h1 className="text-4xl font-bold">Speaking</h1>
          <p className="font-semibold text-ink-soft">Habla en voz alta (o escribe) y al final recibes tu informe de errores.</p>
        </div>
      </header>

      {(error || failure) && <p className="font-bold text-coral-500">{error ?? failure}</p>}

      <section>
        <h2 className="text-2xl font-bold">🎭 Personajes</h2>
        <p className="font-semibold text-ink-soft">
          Situaciones reales para usar el {language.label.toLowerCase()} en la vida diaria.
        </p>
        <div className="mt-4 grid gap-4 sm:grid-cols-2 xl:grid-cols-3">
          {cast?.characters.map((character, index) => (
            <motion.button
              key={character.id}
              initial={{ y: 20, opacity: 0 }}
              animate={{ y: 0, opacity: 1 }}
              transition={{ delay: index * 0.05 }}
              whileHover={{ y: -6, rotate: index % 2 ? 1 : -1 }}
              whileTap={{ scale: 0.97 }}
              disabled={starting !== null}
              onClick={() => void start({ character_id: character.id }, character.id)}
              className={`card flex cursor-pointer items-start gap-4 p-4 text-left disabled:opacity-60 ${
                focus === character.id ? "ring-4 ring-bubblegum-500" : ""
              }`}
            >
              <span className={`grid h-16 w-16 shrink-0 place-items-center rounded-2xl text-4xl ${partnerBg(character.color)}`}>
                {character.emoji}
              </span>
              <span>
                <span className="block font-display text-xl font-bold">
                  {character.name}
                  <span className="ml-2 text-sm font-semibold text-ink-soft">{character.title}</span>
                </span>
                <span className="text-sm font-semibold text-ink-soft">{character.scene}</span>
                {starting === character.id && <span className="mt-1 block text-sm font-bold text-bubblegum-500">Preparando la escena...</span>}
              </span>
            </motion.button>
          ))}
        </div>
      </section>

      <section className="card flex flex-col gap-4 p-5 sm:flex-row sm:items-center">
        <Mascot kind={language.mascot} mood="happy" size={120} />
        <div className="flex-1">
          <h2 className="text-2xl font-bold">💬 Charla libre con {language.mascot_name}</h2>
          <p className="font-semibold text-ink-soft">Elige un tema y habla de lo que quieras, sin guion.</p>
          <div className="mt-3 flex flex-wrap gap-2">
            {cast?.topics.map((topic) => (
              <motion.button
                key={topic.id}
                whileHover={{ scale: 1.06 }}
                whileTap={{ scale: 0.95 }}
                disabled={starting !== null}
                onClick={() => void start({ topic_id: topic.id }, topic.id)}
                className={`cursor-pointer rounded-2xl border-3 px-4 py-2 font-display font-semibold transition disabled:opacity-60 ${
                  focus === topic.id || starting === topic.id
                    ? "border-grape-500 bg-grape-100"
                    : "border-[#efe6d8] bg-white hover:border-grape-300"
                }`}
              >
                {topic.emoji} {topic.label}
                {starting === topic.id && "…"}
              </motion.button>
            ))}
          </div>
        </div>
      </section>
    </div>
  );
}
