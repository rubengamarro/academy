import type { ButtonHTMLAttributes, CSSProperties } from "react";
import { sounds } from "../lib/sounds";

export type Color = "grape" | "tangerine" | "teal" | "bubblegum" | "sunny" | "sky" | "mint" | "coral" | "white";

// Clases escritas enteras para que Tailwind las encuentre al compilar.
const COLORS: Record<Color, { className: string; shadow: string }> = {
  grape: { className: "bg-grape-500 text-white", shadow: "var(--color-grape-700)" },
  tangerine: { className: "bg-tangerine-500 text-white", shadow: "var(--color-tangerine-700)" },
  teal: { className: "bg-teal-500 text-white", shadow: "var(--color-teal-700)" },
  bubblegum: { className: "bg-bubblegum-500 text-white", shadow: "var(--color-bubblegum-700)" },
  sunny: { className: "bg-sunny-500 text-ink", shadow: "var(--color-sunny-700)" },
  sky: { className: "bg-sky-500 text-white", shadow: "var(--color-sky-700)" },
  mint: { className: "bg-mint-500 text-white", shadow: "var(--color-mint-700)" },
  coral: { className: "bg-coral-500 text-white", shadow: "var(--color-coral-700)" },
  white: { className: "bg-white text-ink border-3 border-[#efe6d8]", shadow: "#efe6d8" },
};

const SIZES = {
  sm: "px-4 py-2 text-sm rounded-xl",
  md: "px-6 py-3 text-base rounded-2xl",
  lg: "px-8 py-4 text-lg rounded-2xl",
};

type Props = ButtonHTMLAttributes<HTMLButtonElement> & {
  color?: Color;
  size?: keyof typeof SIZES;
  silent?: boolean;
};

/** El botón "gordito" con relieve que se hunde al pulsarlo. */
export function Button({ color = "grape", size = "md", silent, className = "", style, onClick, ...rest }: Props) {
  const { className: colorClass, shadow } = COLORS[color];
  return (
    <button
      {...rest}
      onClick={(event) => {
        if (!silent) sounds.click();
        onClick?.(event);
      }}
      style={{ "--raise-color": shadow, ...style } as CSSProperties}
      className={`raised pressable font-display font-semibold tracking-wide uppercase select-none
        disabled:opacity-50 disabled:cursor-not-allowed cursor-pointer
        ${colorClass} ${SIZES[size]} ${className}`}
    />
  );
}
