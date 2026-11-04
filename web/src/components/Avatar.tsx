import { COLOR_BG, parseAvatar } from "../lib/avatars";

export function AvatarBadge({ value, size = "h-20 w-20 text-4xl" }: { value: string; size?: string }) {
  const avatar = parseAvatar(value);
  return (
    <div
      className={`raised grid place-items-center rounded-3xl ${COLOR_BG[avatar.color]} ${size}`}
      style={{ "--raise-color": "rgb(0 0 0 / 0.18)" } as React.CSSProperties}
    >
      <span className="drop-shadow-sm">{avatar.animal}</span>
    </div>
  );
}
