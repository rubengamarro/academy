import { AnimatePresence, motion } from "motion/react";
import { useEffect, useRef, useState } from "react";
import { Link, useLocation, useParams } from "react-router";
import {
  api,
  JobCancelledError,
  streamText,
  waitForJob,
  type ConversationReport,
  type Job,
  type Partner,
  type XpGain,
} from "../../api";
import { Button } from "../../components/Button";
import { JobProgress } from "../../components/JobProgress";
import type { Mood } from "../../components/Mascot";
import { useCourse } from "../../lib/course";
import { playAudio, stopAudio } from "../../lib/playAudio";
import { sounds } from "../../lib/sounds";
import { SpeechQueue } from "../../lib/speechQueue";
import { useCancellable } from "../../lib/useCancellable";
import { useRecorder } from "../../lib/useRecorder";
import { useVoiceCall } from "../../lib/useVoiceCall";
import { PartnerAvatar } from "./PartnerAvatar";
import { SpeakingReport } from "./SpeakingReport";

type Line = { from: "partner" | "student"; text: string };
type Phase = "replying" | "idle" | "recording" | "transcribing" | "speaking" | "finishing" | "report";

const REPORT_LINES = [
  "Repasando cada frase que has dicho...",
  "Buscando errores escondidos...",
  "Preparando consejos a tu medida...",
  "Contando tu XP...",
];

export function SpeakingChat() {
  const { sessionId = "" } = useParams();
  const partner = (useLocation().state as { partner?: Partner } | null)?.partner;
  const { language, dashboard, reward } = useCourse();
  const recorder = useRecorder();
  // Modo llamada: micro siempre abierto; la web detecta sola cuándo terminas de hablar.
  const call = useVoiceCall((audio) => void handleAudio(audio));
  const [lines, setLines] = useState<Line[]>([]);
  const [draft, setDraft] = useState(""); // texto del interlocutor que va llegando
  const [phase, setPhase] = useState<Phase>("replying");
  const [input, setInput] = useState("");
  const [voiceOn, setVoiceOn] = useState(true);
  const [slow, setSlow] = useState(["A1", "A2"].includes(dashboard.cefr_level));
  const [problem, setProblem] = useState<string | null>(null);
  const [job, setJob] = useState<Job<unknown> | null>(null);
  const [result, setResult] = useState<{
    report: ConversationReport | null;
    xp: XpGain | null;
  } | null>(null);
  const started = useRef(false);
  const waiting = useCancellable();
  const speech = useRef<SpeechQueue | null>(null);

  function stopSpeaking() {
    speech.current?.stop();
    speech.current = null;
    stopAudio();
  }
  const bottom = useRef<HTMLDivElement>(null);

  useEffect(() => {
    bottom.current?.scrollIntoView({ behavior: "smooth", block: "end" });
  }, [lines, draft, phase]);

  useEffect(() => () => stopSpeaking(), []);

  // En una llamada solo escuchamos cuando te toca: mientras tu compañero piensa o habla, no.
  const { active: inCall, pause: pauseCall, resume: resumeCall } = call;
  useEffect(() => {
    if (!inCall) return;
    if (phase === "idle") resumeCall();
    else pauseCall();
  }, [inCall, phase, pauseCall, resumeCall]);

  // El interlocutor abre la escena (una sola vez, aunque React monte dos veces en desarrollo).
  useEffect(() => {
    if (started.current || !partner) return;
    started.current = true;
    void partnerTurn(`/api/speaking/sessions/${sessionId}/start`, undefined);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [sessionId, partner]);

  async function partnerTurn(path: string, body: unknown) {
    setPhase("replying");
    setDraft("");
    // La voz empieza con la primera frase, mientras el resto del texto aún está llegando.
    stopSpeaking();
    const queue = voiceOn
      ? new SpeechQueue(
          (sentence) => api.synthesize(language.code, sentence, slow),
          (err) => setProblem(`No he podido leer en voz alta: ${err instanceof Error ? err.message : err}`),
        )
      : null;
    speech.current = queue;
    try {
      const text = await streamText(path, body, (current) => {
        setDraft(current);
        queue?.update(current);
      });
      setDraft("");
      setLines((current) => [...current, { from: "partner", text }]);
      if (queue && text.trim()) {
        setPhase("speaking");
        await queue.finish(text);
      }
    } catch (err) {
      setProblem(err instanceof Error ? err.message : String(err));
    }
    setPhase("idle");
  }

  async function say(text: string) {
    const message = text.trim();
    if (!message) return;
    sounds.pop();
    setInput("");
    setProblem(null);
    setLines((current) => [...current, { from: "student", text: message }]);
    await partnerTurn(`/api/speaking/sessions/${sessionId}/messages`, {
      text: message,
    });
  }

  async function handleAudio(audio: Blob) {
    setPhase("transcribing");
    try {
      const { text } = await api.transcribe(audio, language.code);
      if (text) await say(text);
      else {
        setProblem("No te he oído bien. ¿Lo repites un poco más alto?");
        setPhase("idle");
      }
    } catch (err) {
      setProblem(err instanceof Error ? err.message : String(err));
      setPhase("idle");
    }
  }

  async function toggleCall() {
    setProblem(null);
    if (call.active) {
      call.hangUp();
      sounds.recordStop();
      return;
    }
    try {
      await call.start();
      sounds.recordStart();
    } catch {
      setProblem("No puedo usar tu micrófono. Revisa los permisos del navegador o escribe tu mensaje.");
    }
  }

  async function toggleMic() {
    setProblem(null);
    if (recorder.recording) {
      sounds.recordStop();
      await handleAudio(await recorder.stop());
      return;
    }
    stopSpeaking();
    try {
      await recorder.start();
      sounds.recordStart();
      setPhase("recording");
    } catch {
      setProblem("No puedo usar tu micrófono. Revisa los permisos del navegador o escribe tu mensaje.");
    }
  }

  async function finish() {
    call.hangUp();
    stopSpeaking();
    setPhase("finishing");
    try {
      const { job_id } = await api.finishSpeaking(sessionId);
      const done = await waitForJob<{
        report: ConversationReport | null;
        xp: XpGain | null;
      }>(job_id, setJob, waiting.next());
      setResult(done);
      setPhase("report");
      reward(done.xp);
    } catch (err) {
      // Cancelado: volvemos a la charla (la sesión sigue abierta y se puede terminar luego).
      if (!(err instanceof JobCancelledError)) setProblem(err instanceof Error ? err.message : String(err));
      setPhase("idle");
    }
  }

  if (!partner) {
    return (
      <div className="card p-8 text-center">
        <p className="font-display text-xl">Esta conversación ya no está abierta.</p>
        <Link to="../.." relative="path" className="font-bold text-grape-500 underline">
          Elegir otra
        </Link>
      </div>
    );
  }

  if (phase === "finishing") {
    return (
      <JobProgress
        job={job}
        mascot={language.mascot}
        title="Preparando tu informe"
        lines={REPORT_LINES}
        onCancel={waiting.cancel}
      />
    );
  }
  if (phase === "report" && result) {
    return <SpeakingReport report={result.report} xp={result.xp} />;
  }

  const studentMessages = lines.filter((line) => line.from === "student").length;
  const mood: Mood =
    phase === "replying"
      ? "thinking"
      : phase === "speaking"
        ? "talking"
        : phase === "recording" || call.hearing
          ? "happy"
          : "idle";
  const busy = phase !== "idle";

  return (
    <div className="flex flex-col gap-4">
      {/* Cabecera de la escena */}
      <div className="card flex items-center gap-4 p-4">
        <PartnerAvatar partner={partner} mood={mood} size={90} />
        <div className="min-w-0 flex-1">
          <p className="font-display text-2xl font-bold">{partner.name}</p>
          <p className="font-semibold text-ink-soft">
            {partner.title} · {partner.scene}
          </p>
        </div>
        <div className="flex flex-col items-end gap-2 sm:flex-row sm:items-center">
          <Toggle on={voiceOn} onClick={() => setVoiceOn(!voiceOn)} label={voiceOn ? "🔊 Voz" : "🔇 Voz"} />
          <Toggle on={slow} onClick={() => setSlow(!slow)} label="🐢 Lento" />
        </div>
      </div>

      {/* Conversación */}
      <div className="card flex min-h-[22rem] flex-col gap-3 p-4">
        <AnimatePresence initial={false}>
          {lines.map((line, index) => (
            <motion.div
              key={index}
              initial={{ opacity: 0, y: 14, scale: 0.95 }}
              animate={{ opacity: 1, y: 0, scale: 1 }}
              className={`flex items-end gap-2 ${line.from === "student" ? "flex-row-reverse" : ""}`}
            >
              {line.from === "partner" && <PartnerAvatar partner={partner} size={40} />}
              <div
                className={`max-w-[80%] rounded-3xl px-4 py-3 text-lg font-semibold ${
                  line.from === "student" ? "rounded-br-md bg-bubblegum-500 text-white" : "rounded-bl-md bg-grape-100"
                }`}
              >
                {line.text}
                {line.from === "partner" && (
                  <button
                    title="Escuchar otra vez"
                    className="ml-2 cursor-pointer align-middle text-base opacity-60 hover:opacity-100"
                    onClick={async () =>
                      playAudio(await api.synthesize(language.code, line.text, slow)).catch(() => undefined)
                    }
                  >
                    🔁
                  </button>
                )}
              </div>
            </motion.div>
          ))}
        </AnimatePresence>
        {phase === "replying" && (
          <div className="flex items-end gap-2">
            <PartnerAvatar partner={partner} size={40} mood="thinking" />
            <div className="max-w-[80%] rounded-3xl rounded-bl-md bg-grape-100 px-4 py-3 text-lg font-semibold">
              {draft || <TypingDots />}
            </div>
          </div>
        )}
        <div ref={bottom} />
      </div>

      {problem && <p className="rounded-2xl bg-coral-100 px-4 py-2 font-bold text-coral-700">{problem}</p>}

      {/* Controles: micro grande + escribir */}
      <div className="card flex flex-col items-center gap-4 p-5">
        <div className="flex items-center gap-6">
          <div className="relative grid place-items-center">
            {(recorder.recording || call.active) && (
              <motion.div
                className={`absolute rounded-full ${call.hearing || recorder.recording ? "bg-bubblegum-300" : "bg-mint-100"}`}
                animate={{
                  width: 110 + (call.active ? call.level : recorder.level) * 90,
                  height: 110 + (call.active ? call.level : recorder.level) * 90,
                  opacity: 0.6,
                }}
                transition={{ duration: 0.08 }}
              />
            )}
            {call.active ? (
              <motion.button
                whileTap={{ scale: 0.9 }}
                onClick={() => void toggleCall()}
                className="raised relative grid h-24 w-24 cursor-pointer place-items-center rounded-full bg-coral-500 text-5xl text-white"
                style={
                  {
                    "--raise-color": "var(--color-coral-700)",
                  } as React.CSSProperties
                }
                aria-label="Colgar"
                title="Colgar"
              >
                📵
              </motion.button>
            ) : (
              <motion.button
                whileTap={{ scale: 0.9 }}
                disabled={busy && phase !== "recording"}
                onClick={() => void toggleMic()}
                className={`raised relative grid h-24 w-24 cursor-pointer place-items-center rounded-full text-5xl text-white disabled:opacity-40 ${
                  recorder.recording ? "bg-coral-500" : "bg-bubblegum-500"
                }`}
                style={
                  {
                    "--raise-color": recorder.recording ? "var(--color-coral-700)" : "var(--color-bubblegum-700)",
                  } as React.CSSProperties
                }
                aria-label={recorder.recording ? "Parar de grabar" : "Hablar"}
              >
                {recorder.recording ? "⏹️" : "🎙️"}
              </motion.button>
            )}
          </div>
          {!call.active && !recorder.recording && (
            <Button color="mint" onClick={() => void toggleCall()} title="Habla sin pulsar nada, como en una llamada">
              📞 Modo llamada
            </Button>
          )}
        </div>
        <p className="font-display font-semibold text-ink-soft">
          {call.active && phase === "idle"
            ? call.hearing
              ? "Te oigo... (cuando acabes, haz una pausa)"
              : "Te escucho: habla cuando quieras 🎧"
            : phase === "recording"
              ? `Te escucho... ${recorder.seconds} s (pulsa para terminar)`
              : phase === "transcribing"
                ? "Entendiendo lo que has dicho..."
                : phase === "replying"
                  ? `${partner.name} está pensando...`
                  : phase === "speaking"
                    ? `${partner.name} está hablando...`
                    : "Pulsa el micro para hablar, o usa el modo llamada"}
        </p>

        <form
          className="flex w-full gap-2"
          onSubmit={(event) => {
            event.preventDefault();
            void say(input);
          }}
        >
          <input
            value={input}
            onChange={(event) => setInput(event.target.value)}
            disabled={busy}
            placeholder={`...o escribe en ${language.label.toLowerCase()}`}
            className="min-w-0 flex-1 rounded-2xl border-3 border-[#efe6d8] px-4 py-3 font-semibold outline-none focus:border-bubblegum-500"
          />
          <Button color="bubblegum" type="submit" disabled={busy || !input.trim()} silent>
            Enviar
          </Button>
        </form>

        <div className="flex w-full items-center justify-between">
          <Link to="../.." relative="path" className="font-bold text-ink-soft hover:underline" onClick={stopSpeaking}>
            ← Salir sin informe
          </Link>
          <Button color="grape" disabled={busy || studentMessages === 0} onClick={() => void finish()}>
            Terminar y ver informe 📋
          </Button>
        </div>
      </div>
    </div>
  );
}

function Toggle({ on, onClick, label }: { on: boolean; onClick: () => void; label: string }) {
  return (
    <button
      onClick={onClick}
      className={`cursor-pointer rounded-xl border-3 px-3 py-1 font-display font-semibold transition ${
        on ? "border-grape-500 bg-grape-100 text-grape-700" : "border-[#efe6d8] bg-white text-ink-soft"
      }`}
    >
      {label}
    </button>
  );
}

function TypingDots() {
  return (
    <span className="inline-flex gap-1">
      {[0, 1, 2].map((i) => (
        <motion.span
          key={i}
          className="h-2.5 w-2.5 rounded-full bg-grape-300"
          animate={{ y: [0, -6, 0] }}
          transition={{ duration: 0.6, repeat: Infinity, delay: i * 0.15 }}
        />
      ))}
    </span>
  );
}
