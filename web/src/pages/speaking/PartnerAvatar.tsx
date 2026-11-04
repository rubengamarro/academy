import type { MascotKind, Partner } from "../../api";
import { Mascot, type Mood } from "../../components/Mascot";

const BG: Record<string, string> = {
  grape: "bg-grape-500",
  tangerine: "bg-tangerine-500",
  teal: "bg-teal-500",
  bubblegum: "bg-bubblegum-500",
  sunny: "bg-sunny-500",
  sky: "bg-sky-500",
  coral: "bg-coral-500",
};

export function partnerBg(color: string): string {
  return BG[color] ?? "bg-grape-500";
}

/** La cara de con quién hablas: la mascota del idioma o el emoji del personaje. */
export function PartnerAvatar({ partner, mood = "idle", size = 120 }: { partner: Partner; mood?: Mood; size?: number }) {
  if (partner.kind === "mascot") return <Mascot kind={partner.id as MascotKind} mood={mood} size={size} />;
  const bounce = mood === "talking" ? "animate-bounce" : mood === "thinking" ? "animate-pulse" : "animate-float";
  return (
    <div
      className={`raised grid place-items-center rounded-full ${partnerBg(partner.color)} ${bounce}`}
      style={{ width: size * 0.8, height: size * 0.8, "--raise-color": "rgb(0 0 0 / 0.18)" } as React.CSSProperties}
    >
      <span style={{ fontSize: size * 0.42 }}>{partner.emoji}</span>
    </div>
  );
}
