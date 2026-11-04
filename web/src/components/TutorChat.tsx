import { AnimatePresence, motion } from "motion/react";
import { useEffect, useRef, useState } from "react";
import { useNavigate } from "react-router";
import { api, type TutorAction } from "../api";
import { useCourse } from "../lib/course";
import { sounds } from "../lib/sounds";
import { useTypewriter } from "../lib/useTypewriter";
import { useWaitingLines } from "../lib/useWaitingLines";
import { Button, type Color } from "./Button";
import { Mascot, type Mood } from "./Mascot";

// Félix, el tutor jefe: un chat con el orquestador (bucle de agente) del backend.

type ChatMessage = {
  from: "felix" | "student";
  text: string;
  actions?: TutorAction[];
  tools?: string[];
};

const TOOL_LABELS: Record<string, string> = {
  get_progress: "📊 He mirado tu progreso",
  list_exams: "📚 He repasado los exámenes",
  open_activity: "🎯 Te he preparado una actividad",
};

const SECTION_COLORS: Record<string, Color> = {
  speaking: "bubblegum",
  writing: "teal",
  practice: "tangerine",
};

const SUGGESTIONS = ["¿Qué me recomiendas hoy?", "¿Cómo voy?", "Quiero practicar speaking", "Quiero hacer un examen"];

const WAITING = [
  "Félix está mirando tus apuntes...",
  "Afilando el lápiz...",
  "Consultando con los búhos sabios...",
  "Buscando la mejor actividad para ti...",
  "Repasando tus errores favoritos...",
];

function storageKey(profileId: number, lang: string) {
  return `academia:tutor:${profileId}:${lang}`;
}

function loadMessages(key: string): ChatMessage[] | null {
  try {
    const raw = sessionStorage.getItem(key);
    return raw ? (JSON.parse(raw) as ChatMessage[]) : null;
  } catch {
    return null;
  }
}

export function TutorChat() {
  const { profileId, language, dashboard } = useCourse();
  const navigate = useNavigate();
  const key = storageKey(profileId, language.code);
  const greeting: ChatMessage = {
    from: "felix",
    text: `¡Hola, ${dashboard.profile_name}! Soy Félix, el director de la academia. Pregúntame cómo vas o qué te conviene practicar hoy.`,
  };
  const [messages, setMessages] = useState<ChatMessage[]>(() => loadMessages(key) ?? [greeting]);
  const [input, setInput] = useState("");
  const [waiting, setWaiting] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [animateLast, setAnimateLast] = useState(false);
  const { seconds, line } = useWaitingLines(waiting, WAITING);
  const listRef = useRef<HTMLDivElement>(null);

  const last = messages[messages.length - 1];
  const typing = useTypewriter(last.text, animateLast && last.from === "felix");

  useEffect(() => {
    try {
      sessionStorage.setItem(key, JSON.stringify(messages));
    } catch {
      /* sin almacenamiento: no pasa nada */
    }
  }, [key, messages]);

  useEffect(() => {
    listRef.current?.scrollTo({ top: listRef.current.scrollHeight, behavior: "smooth" });
  }, [messages, typing.shown, waiting]);

  async function send(text: string) {
    const message = text.trim();
    if (!message || waiting) return;
    sounds.pop();
    setInput("");
    setError(null);
    setMessages((current) => [...current, { from: "student", text: message }]);
    setWaiting(true);
    try {
      const answer = await api.askTutor(profileId, language.code, message);
      sounds.correct();
      setAnimateLast(true);
      setMessages((current) => [
        ...current,
        { from: "felix", text: answer.reply, actions: answer.actions, tools: answer.tools_used },
      ]);
    } catch (err) {
      sounds.wrong();
      setError(err instanceof Error ? err.message : String(err));
    } finally {
      setWaiting(false);
    }
  }

  async function reset() {
    await api.resetTutor(profileId, language.code).catch(() => undefined);
    setAnimateLast(false);
    setMessages([greeting]);
  }

  const mood: Mood = waiting ? "thinking" : error ? "sad" : !typing.done ? "talking" : "happy";

  return (
    <section className="card overflow-hidden">
      <div className="flex items-center gap-3 bg-gradient-to-r from-grape-500 to-sky-500 px-5 py-3 text-white">
        <span className="text-2xl">🦊</span>
        <div className="flex-1">
          <p className="font-display text-xl font-bold leading-tight">Félix, tu tutor jefe</p>
          <p className="text-sm font-semibold opacity-90">Mira tu progreso y te recomienda qué hacer</p>
        </div>
        <button onClick={reset} className="cursor-pointer rounded-xl bg-white/20 px-3 py-1 text-sm font-bold hover:bg-white/30">
          Nueva charla
        </button>
      </div>

      <div className="flex flex-col gap-4 p-4 sm:flex-row">
        <div className="flex shrink-0 justify-center sm:w-40 sm:flex-col sm:items-center">
          <Mascot kind="fox" hat="graduate" mood={mood} size={140} />
        </div>

        <div className="flex min-w-0 flex-1 flex-col">
          <div ref={listRef} className="flex max-h-80 min-h-40 flex-col gap-3 overflow-y-auto pr-1">
            {messages.map((message, index) => {
              const isLast = index === messages.length - 1;
              const text = isLast && message.from === "felix" ? typing.shown : message.text;
              return (
                <motion.div
                  key={index}
                  initial={{ opacity: 0, y: 12, scale: 0.95 }}
                  animate={{ opacity: 1, y: 0, scale: 1 }}
                  className={message.from === "student" ? "self-end" : "self-start"}
                >
                  {message.tools && message.tools.length > 0 && (
                    <div className="mb-1 flex flex-wrap gap-1">
                      {[...new Set(message.tools)].map((tool) => (
                        <span key={tool} className="rounded-full bg-grape-100 px-2 py-0.5 text-xs font-bold text-grape-700">
                          {TOOL_LABELS[tool] ?? `🔧 ${tool}`}
                        </span>
                      ))}
                    </div>
                  )}
                  <div
                    className={`max-w-[34rem] rounded-3xl px-4 py-3 font-semibold ${
                      message.from === "student"
                        ? "rounded-br-md bg-grape-500 text-white"
                        : "rounded-bl-md border-3 border-[#efe6d8] bg-white"
                    }`}
                  >
                    {text}
                  </div>
                  {message.actions && message.actions.length > 0 && (!isLast || typing.done) && (
                    <motion.div initial={{ scale: 0 }} animate={{ scale: 1 }} className="mt-2 flex flex-wrap gap-2">
                      {message.actions.map((action, i) => (
                        <Button
                          key={i}
                          size="sm"
                          color={SECTION_COLORS[action.section] ?? "grape"}
                          onClick={() =>
                            navigate(action.focus ? `${action.section}?focus=${encodeURIComponent(action.focus)}` : action.section)
                          }
                        >
                          {action.label} →
                        </Button>
                      ))}
                    </motion.div>
                  )}
                </motion.div>
              );
            })}
            <AnimatePresence>
              {waiting && (
                <motion.div
                  initial={{ opacity: 0, y: 10 }}
                  animate={{ opacity: 1, y: 0 }}
                  exit={{ opacity: 0 }}
                  className="self-start rounded-3xl rounded-bl-md bg-grape-100 px-4 py-3 font-semibold text-grape-700"
                >
                  {line} <span className="opacity-60">({seconds} s)</span>
                </motion.div>
              )}
            </AnimatePresence>
          </div>

          {error && <p className="mt-2 text-sm font-bold text-coral-500">Ups: {error}</p>}

          <div className="mt-3 flex flex-wrap gap-2">
            {SUGGESTIONS.map((suggestion) => (
              <button
                key={suggestion}
                disabled={waiting}
                onClick={() => void send(suggestion)}
                className="cursor-pointer rounded-full border-2 border-grape-300 px-3 py-1 text-sm font-bold text-grape-500 transition hover:bg-grape-100 disabled:opacity-40"
              >
                {suggestion}
              </button>
            ))}
          </div>

          <form
            className="mt-3 flex gap-2"
            onSubmit={(event) => {
              event.preventDefault();
              void send(input);
            }}
          >
            <input
              value={input}
              onChange={(event) => setInput(event.target.value)}
              placeholder="Escribe a Félix..."
              maxLength={500}
              disabled={waiting}
              className="min-w-0 flex-1 rounded-2xl border-3 border-[#efe6d8] px-4 py-2 font-semibold outline-none focus:border-grape-500"
            />
            <Button type="submit" disabled={waiting || !input.trim()} silent>
              Enviar
            </Button>
          </form>
        </div>
      </div>
    </section>
  );
}
