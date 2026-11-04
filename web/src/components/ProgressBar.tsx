import { motion } from "motion/react";

type Props = {
  value: number; // 0 - 1
  color?: string; // clase de fondo de Tailwind
  height?: string;
  className?: string;
};

export function ProgressBar({ value, color = "bg-tangerine-500", height = "h-4", className = "" }: Props) {
  const percent = Math.max(0, Math.min(1, value)) * 100;
  return (
    <div className={`w-full overflow-hidden rounded-full bg-[#efe6d8] ${height} ${className}`}>
      <motion.div
        className={`relative h-full rounded-full ${color}`}
        initial={{ width: 0 }}
        animate={{ width: `${percent}%` }}
        transition={{ type: "spring", stiffness: 80, damping: 16 }}
      >
        {/* Brillo superior, como en un caramelo */}
        <div className="absolute inset-x-2 top-1 h-1 rounded-full bg-white/40" />
      </motion.div>
    </div>
  );
}

/** Anillo circular para el objetivo diario. */
export function ProgressRing({ value, size = 64, stroke = 8, children }: {
  value: number;
  size?: number;
  stroke?: number;
  children?: React.ReactNode;
}) {
  const radius = (size - stroke) / 2;
  const circumference = 2 * Math.PI * radius;
  const progress = Math.max(0, Math.min(1, value));
  return (
    <div className="relative grid place-items-center" style={{ width: size, height: size }}>
      <svg width={size} height={size} className="-rotate-90">
        <circle cx={size / 2} cy={size / 2} r={radius} stroke="#efe6d8" strokeWidth={stroke} fill="none" />
        <motion.circle
          cx={size / 2}
          cy={size / 2}
          r={radius}
          stroke={progress >= 1 ? "var(--color-mint-500)" : "var(--color-tangerine-500)"}
          strokeWidth={stroke}
          strokeLinecap="round"
          fill="none"
          strokeDasharray={circumference}
          initial={{ strokeDashoffset: circumference }}
          animate={{ strokeDashoffset: circumference * (1 - progress) }}
          transition={{ type: "spring", stiffness: 60, damping: 15 }}
        />
      </svg>
      <div className="absolute inset-0 grid place-items-center">{children}</div>
    </div>
  );
}
