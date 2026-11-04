// Avatares de perfil: un animal + un color de fondo, guardados como "🐼|sky".

export const AVATAR_ANIMALS = ["🦊", "🐼", "🐸", "🐙", "🦄", "🐯", "🐨", "🐵", "🦉", "🐧", "🐢", "🦁"];

export const AVATAR_COLORS = ["grape", "tangerine", "teal", "bubblegum", "sunny", "sky"] as const;
export type AvatarColor = (typeof AVATAR_COLORS)[number];

// Clases completas (Tailwind solo genera las que ve escritas tal cual en el código).
export const COLOR_BG: Record<AvatarColor, string> = {
  grape: "bg-grape-500",
  tangerine: "bg-tangerine-500",
  teal: "bg-teal-500",
  bubblegum: "bg-bubblegum-500",
  sunny: "bg-sunny-500",
  sky: "bg-sky-500",
};

export type Avatar = { animal: string; color: AvatarColor };

export function parseAvatar(value: string): Avatar {
  const [animal, color] = value.split("|");
  const knownColor = (AVATAR_COLORS as readonly string[]).includes(color)
    ? (color as AvatarColor)
    : "grape";
  return { animal: animal || "🦊", color: knownColor };
}

export function formatAvatar(avatar: Avatar): string {
  return `${avatar.animal}|${avatar.color}`;
}
