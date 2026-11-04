import { motion } from "motion/react";
import { useState } from "react";
import { useNavigate } from "react-router";
import { api } from "../api";
import { AvatarBadge } from "../components/Avatar";
import { Button } from "../components/Button";
import { Mascot } from "../components/Mascot";
import { Modal } from "../components/Modal";
import { AVATAR_ANIMALS, AVATAR_COLORS, COLOR_BG, formatAvatar, type Avatar } from "../lib/avatars";
import { sounds } from "../lib/sounds";
import { useAsync } from "../lib/useAsync";

const NATIVE_LANGUAGES = ["Spanish", "Catalan", "English", "French", "German", "Italian", "Portuguese"];
const NATIVE_LABELS: Record<string, string> = {
  Spanish: "Español",
  Catalan: "Catalán",
  English: "Inglés",
  French: "Francés",
  German: "Alemán",
  Italian: "Italiano",
  Portuguese: "Portugués",
};

export function ProfilesPage() {
  const navigate = useNavigate();
  const { data: profiles, error, loading, reload } = useAsync(api.profiles, []);
  const [creating, setCreating] = useState(false);

  return (
    <main className="mx-auto flex min-h-screen max-w-5xl flex-col items-center px-4 py-10">
      <motion.div
        initial={{ y: -40, opacity: 0 }}
        animate={{ y: 0, opacity: 1 }}
        className="flex flex-col items-center text-center"
      >
        <Mascot kind="fox" mood="happy" hat="graduate" size={170} />
        <h1 className="mt-2 text-4xl font-bold text-grape-500 sm:text-5xl">¡Bienvenido a la Academia!</h1>
        <p className="mt-2 text-lg font-semibold text-ink-soft">Soy Félix, el zorro director. ¿Quién va a practicar hoy?</p>
      </motion.div>

      {error && (
        <div className="card mt-8 max-w-lg p-5 text-center">
          <p className="font-display text-xl text-coral-500">No consigo hablar con la API 😿</p>
          <p className="mt-1 text-sm text-ink-soft">{error}</p>
          <p className="mt-2 text-sm">
            ¿Está arrancada? <code className="rounded bg-grape-100 px-1">uvicorn academia.api.app:create_app --factory</code>
          </p>
          <Button className="mt-4" size="sm" onClick={reload}>
            Reintentar
          </Button>
        </div>
      )}

      <div className="mt-10 flex flex-wrap justify-center gap-6">
        {loading && !profiles && <p className="font-display text-xl text-ink-soft">Cargando...</p>}
        {profiles?.map((profile, index) => (
          <motion.button
            key={profile.id}
            initial={{ scale: 0, rotate: -10 }}
            animate={{ scale: 1, rotate: 0 }}
            transition={{ type: "spring", delay: index * 0.08 }}
            whileHover={{ y: -8, rotate: index % 2 ? 2 : -2 }}
            whileTap={{ scale: 0.95 }}
            onClick={() => {
              sounds.pop();
              navigate(`/p/${profile.id}`);
            }}
            className="card flex w-40 cursor-pointer flex-col items-center gap-3 p-5"
          >
            <AvatarBadge value={profile.avatar} />
            <span className="font-display text-xl font-semibold">{profile.name}</span>
            <span className="text-sm text-ink-soft">
              {profile.courses.length
                ? `${profile.courses.length} idioma${profile.courses.length > 1 ? "s" : ""}`
                : "Nuevo"}
            </span>
          </motion.button>
        ))}
        {profiles && (
          <motion.button
            initial={{ scale: 0 }}
            animate={{ scale: 1 }}
            whileHover={{ y: -8 }}
            whileTap={{ scale: 0.95 }}
            onClick={() => {
              sounds.pop();
              setCreating(true);
            }}
            className="flex w-40 cursor-pointer flex-col items-center justify-center gap-3 rounded-[1.75rem] border-4 border-dashed border-grape-300 p-5 text-grape-500"
          >
            <span className="grid h-20 w-20 place-items-center rounded-3xl bg-grape-100 text-5xl">+</span>
            <span className="font-display text-xl font-semibold">Nuevo perfil</span>
          </motion.button>
        )}
      </div>

      <NewProfileModal
        open={creating}
        onClose={() => setCreating(false)}
        onCreated={(id) => navigate(`/p/${id}`)}
      />
    </main>
  );
}

function NewProfileModal({ open, onClose, onCreated }: {
  open: boolean;
  onClose: () => void;
  onCreated: (id: number) => void;
}) {
  const [name, setName] = useState("");
  const [avatar, setAvatar] = useState<Avatar>({ animal: "🦊", color: "tangerine" });
  const [nativeLanguage, setNativeLanguage] = useState("Spanish");
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function create() {
    setSaving(true);
    setError(null);
    try {
      const profile = await api.createProfile({
        name: name.trim(),
        avatar: formatAvatar(avatar),
        native_language: nativeLanguage,
      });
      sounds.correct();
      onCreated(profile.id);
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    } finally {
      setSaving(false);
    }
  }

  return (
    <Modal open={open} onClose={onClose}>
      <h2 className="text-center text-3xl font-bold text-grape-500">Crea tu perfil</h2>
      <div className="mt-4 flex justify-center">
        <AvatarBadge value={formatAvatar(avatar)} size="h-24 w-24 text-5xl" />
      </div>

      <label className="mt-5 block font-display font-semibold">¿Cómo te llamas?</label>
      <input
        autoFocus
        value={name}
        maxLength={30}
        onChange={(event) => setName(event.target.value)}
        onKeyDown={(event) => event.key === "Enter" && name.trim() && void create()}
        placeholder="Tu nombre"
        className="mt-1 w-full rounded-2xl border-3 border-[#efe6d8] px-4 py-3 text-lg font-semibold outline-none focus:border-grape-500"
      />

      <p className="mt-4 font-display font-semibold">Elige tu animal</p>
      <div className="mt-2 grid grid-cols-6 gap-2">
        {AVATAR_ANIMALS.map((animal) => (
          <button
            key={animal}
            onClick={() => setAvatar({ ...avatar, animal })}
            className={`cursor-pointer rounded-xl p-1 text-3xl transition hover:scale-110 ${
              avatar.animal === animal ? "bg-grape-100 ring-3 ring-grape-500" : ""
            }`}
          >
            {animal}
          </button>
        ))}
      </div>

      <p className="mt-4 font-display font-semibold">Y tu color</p>
      <div className="mt-2 flex gap-3">
        {AVATAR_COLORS.map((color) => (
          <button
            key={color}
            aria-label={color}
            onClick={() => setAvatar({ ...avatar, color })}
            className={`h-10 w-10 cursor-pointer rounded-full ${COLOR_BG[color]} transition hover:scale-110 ${
              avatar.color === color ? "ring-4 ring-ink ring-offset-2" : ""
            }`}
          />
        ))}
      </div>

      <label className="mt-4 block font-display font-semibold">Tu idioma (para las explicaciones)</label>
      <select
        value={nativeLanguage}
        onChange={(event) => setNativeLanguage(event.target.value)}
        className="mt-1 w-full cursor-pointer rounded-2xl border-3 border-[#efe6d8] bg-white px-4 py-3 font-semibold"
      >
        {NATIVE_LANGUAGES.map((language) => (
          <option key={language} value={language}>
            {NATIVE_LABELS[language]}
          </option>
        ))}
      </select>

      {error && <p className="mt-3 text-sm font-semibold text-coral-500">{error}</p>}
      <div className="mt-6 flex justify-end gap-3">
        <Button color="white" onClick={onClose}>
          Cancelar
        </Button>
        <Button color="grape" disabled={!name.trim() || saving} onClick={create}>
          {saving ? "Creando..." : "¡Empezar!"}
        </Button>
      </div>
    </Modal>
  );
}
