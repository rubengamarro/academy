import { useOutletContext } from "react-router";
import type { Dashboard, Language, XpGain } from "../api";

// Lo que la estructura del curso comparte con cada apartado (speaking, writing...).
export type CourseContext = {
  profileId: number;
  language: Language;
  dashboard: Dashboard;
  /** Vuelve a pedir XP, racha y logros (p. ej. después de ganar puntos). */
  refresh: () => Promise<void>;
  /** Celebra lo ganado (toasts, confeti...) y actualiza la barra superior. */
  reward: (gain: XpGain | null | undefined) => void;
};

export const useCourse = () => useOutletContext<CourseContext>();
