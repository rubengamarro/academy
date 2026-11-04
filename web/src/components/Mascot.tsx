import { motion, type TargetAndTransition } from "motion/react";
import type { ReactNode } from "react";
import type { MascotKind } from "../api";

// Todas las mascotas comparten la misma "plantilla" (cabeza, ojos, boca, mofletes)
// y cada especie añade sus rasgos: orejas, hocico, cuernos, pico, cresta...
// Coordenadas en una caja de 200x200.

export type Mood = "idle" | "happy" | "thinking" | "sad" | "celebrate" | "talking";

type Props = {
  kind: MascotKind;
  mood?: Mood;
  size?: number;
  hat?: "graduate";
  className?: string;
};

const INK = "#2b2240";

type Species = {
  head: string;
  muzzle?: string;
  outline?: string; // para cabezas blancas que se pierden con el fondo
  back?: ReactNode; // se dibuja detrás de la cabeza (orejas, cuernos...)
  face?: ReactNode; // encima de la cabeza, debajo de los ojos (manchas, hocico)
  front?: ReactNode; // encima de todo (narices, picos, accesorios)
  beak?: boolean; // si tiene pico, no dibujamos boca
};

// Dibuja una forma y su reflejo en el otro lado de la cara.
function Mirror({ children }: { children: ReactNode }) {
  return (
    <>
      {children}
      <g transform="translate(200 0) scale(-1 1)">{children}</g>
    </>
  );
}

const SPECIES: Record<MascotKind, Species> = {
  fox: {
    head: "#ff8a2a",
    back: (
      <Mirror>
        <path d="M46 84 L56 18 L96 60 Z" fill="#f07a1a" />
        <path d="M58 70 L62 34 L86 60 Z" fill="#fff3e6" />
        <path d="M56 18 L52 40 L64 36 Z" fill={INK} />
      </Mirror>
    ),
    face: (
      <path
        d="M36 116 Q68 122 100 164 Q132 122 164 116 Q156 162 100 170 Q44 162 36 116Z"
        fill="#fff3e6"
      />
    ),
    front: <ellipse cx="100" cy="128" rx="9" ry="7" fill={INK} />,
  },
  bulldog: {
    head: "#e9b77e",
    muzzle: "#fff2e0",
    back: (
      <Mirror>
        <path d="M40 76 Q30 40 72 50 Q66 74 40 76Z" fill="#8a5a2b" />
      </Mirror>
    ),
    face: (
      <>
        <ellipse cx="100" cy="140" rx="48" ry="30" fill="#fff2e0" />
        <path d="M84 70 Q100 64 116 70 M88 80 Q100 75 112 80" stroke="#c98f52" strokeWidth="4" fill="none" strokeLinecap="round" />
      </>
    ),
    front: (
      <>
        <ellipse cx="100" cy="126" rx="13" ry="9" fill={INK} />
        {/* Pajarita con los colores británicos */}
        <path d="M100 176 L76 166 L76 186 Z M100 176 L124 166 L124 186 Z" fill="#ef476f" />
        <circle cx="100" cy="176" r="6" fill="#3a86ff" />
      </>
    ),
  },
  bull: {
    head: "#9b5a36",
    back: (
      <Mirror>
        <path d="M54 68 Q20 56 26 18 Q40 46 70 54Z" fill="#f5e6c8" />
        <ellipse cx="32" cy="98" rx="18" ry="9" fill="#7d4524" transform="rotate(-15 32 98)" />
      </Mirror>
    ),
    face: (
      <>
        <ellipse cx="100" cy="142" rx="42" ry="28" fill="#f4b6a2" />
        <ellipse cx="86" cy="140" rx="5" ry="7" fill="#7d4524" />
        <ellipse cx="114" cy="140" rx="5" ry="7" fill="#7d4524" />
        <path d="M86 52 Q100 40 114 52 Q100 60 86 52Z" fill="#7d4524" />
      </>
    ),
    front: <path d="M90 162 Q100 178 110 162" stroke="#ffd23f" strokeWidth="5" fill="none" strokeLinecap="round" />,
  },
  rooster: {
    head: "#ffffff",
    outline: "#efe6d8",
    back: (
      <>
        <circle cx="80" cy="56" r="14" fill="#ef476f" />
        <circle cx="100" cy="46" r="17" fill="#ef476f" />
        <circle cx="120" cy="56" r="14" fill="#ef476f" />
      </>
    ),
    beak: true,
    front: (
      <>
        <path d="M84 122 L116 122 L100 146 Z" fill="#ffd23f" stroke="#e0a800" strokeWidth="3" strokeLinejoin="round" />
        <ellipse cx="100" cy="156" rx="8" ry="12" fill="#ef476f" />
        {/* Pañuelo tricolor */}
        <path d="M60 162 Q100 186 140 162 L140 172 Q100 196 60 172Z" fill="#3a86ff" />
        <path d="M86 172 Q100 180 114 172 L114 182 Q100 190 86 182Z" fill="#ffffff" />
      </>
    ),
  },
  dachshund: {
    head: "#a95f32",
    face: (
      <>
        <ellipse cx="100" cy="142" rx="32" ry="30" fill="#d18a5a" />
      </>
    ),
    front: (
      <>
        <Mirror>
          <ellipse cx="36" cy="122" rx="18" ry="44" fill="#6b3416" transform="rotate(14 36 122)" />
        </Mirror>
        <ellipse cx="100" cy="128" rx="13" ry="10" fill={INK} />
      </>
    ),
  },
  wolf: {
    head: "#8d99ae",
    back: (
      <Mirror>
        <path d="M44 86 L54 20 L94 58 Z" fill="#5c677d" />
        <path d="M56 70 L60 38 L82 58 Z" fill="#dfe4ec" />
      </Mirror>
    ),
    face: (
      <>
        <ellipse cx="100" cy="142" rx="36" ry="26" fill="#eef1f5" />
        <Mirror>
          <path d="M34 120 L48 128 L36 136 L50 142 L40 150" stroke="#eef1f5" strokeWidth="6" fill="none" strokeLinejoin="round" />
        </Mirror>
      </>
    ),
    front: <ellipse cx="100" cy="128" rx="10" ry="8" fill={INK} />,
  },
  toucan: {
    head: "#2b2240",
    beak: true,
    face: (
      <>
        <ellipse cx="100" cy="150" rx="40" ry="26" fill="#fff7d1" />
        <Mirror>
          <circle cx="74" cy="104" r="17" fill="#3a86ff" />
        </Mirror>
      </>
    ),
    front: (
      <>
        <path d="M68 120 Q100 106 132 120 Q126 170 100 182 Q74 170 68 120Z" fill="#ff9f1c" />
        <path d="M68 120 Q100 106 132 120 Q120 132 100 134 Q80 132 68 120Z" fill="#ffd23f" />
        <path d="M86 170 Q100 182 114 170 Q108 182 100 184 Q92 182 86 170Z" fill="#ef476f" />
      </>
    ),
  },
  panda: {
    head: "#ffffff",
    outline: "#efe6d8",
    back: (
      <Mirror>
        <circle cx="50" cy="64" r="22" fill={INK} />
      </Mirror>
    ),
    face: (
      <Mirror>
        <ellipse cx="74" cy="108" rx="17" ry="21" fill={INK} transform="rotate(-24 74 108)" />
      </Mirror>
    ),
    front: <ellipse cx="100" cy="130" rx="10" ry="7" fill={INK} />,
  },
  donkey: {
    head: "#9a9a9a",
    back: (
      <Mirror>
        <ellipse cx="64" cy="38" rx="15" ry="42" fill="#808080" transform="rotate(-16 64 38)" />
        <ellipse cx="64" cy="40" rx="8" ry="30" fill="#f1ede6" transform="rotate(-16 64 40)" />
      </Mirror>
    ),
    face: (
      <>
        <path d="M84 56 Q92 40 100 54 Q108 40 116 56 Q100 66 84 56Z" fill="#4a4a4a" />
        <Mirror>
          <circle cx="76" cy="104" r="17" fill="#f1ede6" />
        </Mirror>
        <ellipse cx="100" cy="146" rx="40" ry="28" fill="#f1ede6" />
        <ellipse cx="88" cy="140" rx="4" ry="6" fill="#6d6d6d" />
        <ellipse cx="112" cy="140" rx="4" ry="6" fill="#6d6d6d" />
      </>
    ),
  },
};

function Eyes({ mood }: { mood: Mood }) {
  if (mood === "happy" || mood === "celebrate") {
    return (
      <Mirror>
        <path d="M64 108 Q76 94 88 108" stroke={INK} strokeWidth="6" fill="none" strokeLinecap="round" />
      </Mirror>
    );
  }
  const lookUp = mood === "thinking";
  return (
    <>
      {/* El parpadeo: los ojos se aplastan un instante cada pocos segundos. */}
      <motion.g
        animate={{ scaleY: [1, 1, 0.1, 1] }}
        transition={{ duration: 4, repeat: Infinity, times: [0, 0.9, 0.95, 1] }}
        style={{ transformOrigin: "center", transformBox: "fill-box" }}
      >
        <Mirror>
          <ellipse cx={lookUp ? 79 : 76} cy={lookUp ? 100 : 104} rx="9" ry="11" fill={INK} />
          <circle cx={lookUp ? 82 : 79} cy={lookUp ? 96 : 100} r="3.5" fill="white" />
        </Mirror>
      </motion.g>
      {mood === "sad" && (
        <Mirror>
          <path d="M62 88 L88 96" stroke={INK} strokeWidth="5" strokeLinecap="round" />
        </Mirror>
      )}
      {mood === "thinking" && (
        <Mirror>
          <path d="M64 86 Q76 80 88 86" stroke={INK} strokeWidth="4" fill="none" strokeLinecap="round" />
        </Mirror>
      )}
    </>
  );
}

function Mouth({ mood }: { mood: Mood }) {
  switch (mood) {
    case "happy":
    case "celebrate":
      return (
        <>
          <path d={mood === "celebrate" ? "M80 144 Q100 178 120 144 Z" : "M86 146 Q100 166 114 146 Z"} fill={INK} />
          <ellipse cx="100" cy={mood === "celebrate" ? 160 : 156} rx="8" ry="5" fill="#ff85aa" />
        </>
      );
    case "talking":
      return (
        <motion.ellipse
          cx="100"
          cy="152"
          rx="9"
          fill={INK}
          animate={{ ry: [3, 9, 4, 8, 3] }}
          transition={{ duration: 0.6, repeat: Infinity }}
        />
      );
    case "sad":
      return <path d="M88 156 Q100 146 112 156" stroke={INK} strokeWidth="5" fill="none" strokeLinecap="round" />;
    case "thinking":
      return <path d="M94 152 Q102 148 110 152" stroke={INK} strokeWidth="5" fill="none" strokeLinecap="round" />;
    default:
      return <path d="M88 148 Q100 158 112 148" stroke={INK} strokeWidth="5" fill="none" strokeLinecap="round" />;
  }
}

const GRADUATE_HAT = (
  <g>
    <path d="M70 58 L130 58 L128 76 Q100 84 72 76Z" fill={INK} />
    <path d="M50 52 L100 30 L150 52 L100 74Z" fill="#3d3059" />
    <path d="M100 52 L140 60 L140 84" stroke="#ffd23f" strokeWidth="4" fill="none" />
    <circle cx="140" cy="88" r="6" fill="#ffd23f" />
  </g>
);

const MOVES: Record<Mood, TargetAndTransition> = {
  idle: { y: [0, -5, 0], rotate: 0, transition: { duration: 3, repeat: Infinity, ease: "easeInOut" } },
  happy: { y: [0, -12, 0], rotate: 0, transition: { duration: 0.9, repeat: Infinity } },
  celebrate: {
    y: [0, -26, 0],
    rotate: [0, -10, 10, 0],
    transition: { duration: 0.8, repeat: Infinity },
  },
  thinking: { y: 0, rotate: [-5, 5, -5], transition: { duration: 2.4, repeat: Infinity, ease: "easeInOut" } },
  sad: { y: 6, rotate: -3, transition: { duration: 0.6 } },
  talking: { y: [0, -3, 0], rotate: 0, transition: { duration: 0.45, repeat: Infinity } },
};

export function Mascot({ kind, mood = "idle", size = 120, hat, className }: Props) {
  const species = SPECIES[kind];
  return (
    <motion.svg
      viewBox="0 0 200 200"
      width={size}
      height={size}
      className={className}
      animate={MOVES[mood]}
      role="img"
      aria-label={`${kind} (${mood})`}
    >
      {species.back}
      <ellipse
        cx="100"
        cy="112"
        rx="66"
        ry="58"
        fill={species.head}
        stroke={species.outline}
        strokeWidth={species.outline ? 4 : 0}
      />
      {species.face ??
        (species.muzzle && <ellipse cx="100" cy="140" rx="34" ry="24" fill={species.muzzle} />)}
      {/* Mofletes sonrosados */}
      <Mirror>
        <ellipse cx="56" cy="132" rx="10" ry="6" fill="#ff85aa" opacity="0.45" />
      </Mirror>
      <Eyes mood={mood} />
      {!species.beak && <Mouth mood={mood} />}
      {species.front}
      {hat === "graduate" && GRADUATE_HAT}
      {mood === "celebrate" && (
        <g fill="#ffd23f">
          <motion.path
            d="M24 40 l4 10 l10 4 l-10 4 l-4 10 l-4 -10 l-10 -4 l10 -4z"
            animate={{ scale: [0.6, 1.2, 0.6], opacity: [0.4, 1, 0.4] }}
            transition={{ duration: 0.9, repeat: Infinity }}
          />
          <motion.path
            d="M170 30 l3 8 l8 3 l-8 3 l-3 8 l-3 -8 l-8 -3 l8 -3z"
            animate={{ scale: [1.2, 0.6, 1.2], opacity: [1, 0.4, 1] }}
            transition={{ duration: 0.9, repeat: Infinity }}
          />
        </g>
      )}
      {mood === "thinking" && (
        <g fill="#c4b0ff">
          {[150, 166, 182].map((cx, i) => (
            <motion.circle
              key={cx}
              cx={cx}
              cy={44 - i * 6}
              r={4 + i}
              animate={{ opacity: [0.2, 1, 0.2] }}
              transition={{ duration: 1.2, repeat: Infinity, delay: i * 0.2 }}
            />
          ))}
        </g>
      )}
    </motion.svg>
  );
}
