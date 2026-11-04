import confetti from "canvas-confetti";
import { AnimatePresence, motion } from "motion/react";
import { createContext, useCallback, useContext, useState, type ReactNode } from "react";
import type { Achievement, MascotKind, XpGain } from "../api";
import { sounds } from "../lib/sounds";
import { Button } from "./Button";
import { Mascot } from "./Mascot";
import { Modal } from "./Modal";

// Un único sitio que sabe celebrar: cualquier pantalla llama a celebrate(gain)
// con lo que devuelve la API al ganar XP, y aquí se decide qué mostrar.

type Toast = { id: number; icon: string; title: string; text: string; color: string };

type CelebrateFn = (gain: XpGain, mascot?: MascotKind) => void;

const CelebrationContext = createContext<CelebrateFn>(() => {});

export const useCelebrate = () => useContext(CelebrationContext);

export function burstConfetti(): void {
  const colors = ["#8b5cf6", "#ff9f1c", "#2ec4b6", "#ff5d8f", "#ffd23f", "#3a86ff"];
  confetti({ particleCount: 120, spread: 90, origin: { y: 0.6 }, colors });
  setTimeout(() => confetti({ particleCount: 60, angle: 60, spread: 70, origin: { x: 0 }, colors }), 200);
  setTimeout(() => confetti({ particleCount: 60, angle: 120, spread: 70, origin: { x: 1 }, colors }), 350);
}

let nextId = 1;

export function CelebrationProvider({ children }: { children: ReactNode }) {
  const [toasts, setToasts] = useState<Toast[]>([]);
  const [levelUp, setLevelUp] = useState<{ level: number; mascot: MascotKind } | null>(null);

  const pushToast = useCallback((toast: Omit<Toast, "id">) => {
    const id = nextId++;
    setToasts((current) => [...current, { ...toast, id }]);
    setTimeout(() => setToasts((current) => current.filter((t) => t.id !== id)), 4500);
  }, []);

  const celebrate = useCallback<CelebrateFn>(
    (gain, mascot = "fox") => {
      if (gain.amount > 0) {
        sounds.xp();
        pushToast({ icon: "⚡", title: `+${gain.amount} XP`, text: "¡Sigue así!", color: "bg-sunny-500" });
      }
      gain.new_achievements.forEach((achievement: Achievement, index) =>
        setTimeout(() => {
          sounds.achievement();
          pushToast({
            icon: achievement.icon,
            title: "¡Logro desbloqueado!",
            text: achievement.title,
            color: "bg-grape-500 text-white",
          });
        }, 700 * (index + 1)),
      );
      if (gain.leveled_up) {
        setTimeout(() => {
          sounds.levelUp();
          burstConfetti();
          setLevelUp({ level: gain.level_after, mascot });
        }, 400);
      }
    },
    [pushToast],
  );

  return (
    <CelebrationContext.Provider value={celebrate}>
      {children}
      <div className="pointer-events-none fixed right-4 top-20 z-[60] flex flex-col gap-3">
        <AnimatePresence>
          {toasts.map((toast) => (
            <motion.div
              key={toast.id}
              layout
              initial={{ x: 300, opacity: 0, rotate: 8 }}
              animate={{ x: 0, opacity: 1, rotate: 0 }}
              exit={{ x: 300, opacity: 0 }}
              transition={{ type: "spring", stiffness: 300, damping: 20 }}
              className={`raised flex items-center gap-3 rounded-2xl px-5 py-3 ${toast.color}`}
              style={{ "--raise-color": "rgb(0 0 0 / 0.15)" } as React.CSSProperties}
            >
              <span className="text-3xl">{toast.icon}</span>
              <div>
                <p className="font-display text-lg font-bold leading-tight">{toast.title}</p>
                <p className="text-sm font-semibold opacity-90">{toast.text}</p>
              </div>
            </motion.div>
          ))}
        </AnimatePresence>
      </div>
      <Modal open={levelUp !== null} onClose={() => setLevelUp(null)}>
        {levelUp && (
          <div className="flex flex-col items-center gap-3 text-center">
            <Mascot kind={levelUp.mascot} mood="celebrate" size={160} />
            <p className="font-display text-sm font-semibold uppercase tracking-widest text-grape-500">
              ¡Subes de nivel!
            </p>
            <p className="font-display text-7xl font-bold text-tangerine-500 drop-shadow-[0_4px_0_var(--color-tangerine-700)]">
              {levelUp.level}
            </p>
            <p className="text-ink-soft">Cada día hablas mejor. ¡A por el siguiente!</p>
            <Button color="tangerine" onClick={() => setLevelUp(null)}>
              ¡Genial!
            </Button>
          </div>
        )}
      </Modal>
    </CelebrationContext.Provider>
  );
}
