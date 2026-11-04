import { useState } from "react";
import { useSearchParams } from "react-router";
import { useCourse } from "../../lib/course";
import { ExamWriting } from "./ExamWriting";
import { FreeWriting } from "./FreeWriting";

type Tab = "free" | "exam";

export function WritingPage() {
  const { language } = useCourse();
  const focus = useSearchParams()[0].get("focus") ?? "";
  const hasExams = language.exam_skills.length > 0;
  const startOnExam = hasExams && (focus.startsWith("exam") || focus.includes("ielts"));
  const [tab, setTab] = useState<Tab>(startOnExam ? "exam" : "free");

  return (
    <div className="flex flex-col gap-6">
      <header className="flex items-center gap-4">
        <div
          className="raised grid h-16 w-16 place-items-center rounded-2xl bg-teal-500 text-4xl"
          style={{ "--raise-color": "var(--color-teal-700)" } as React.CSSProperties}
        >
          ✍️
        </div>
        <div>
          <h1 className="text-4xl font-bold">Writing</h1>
          <p className="font-semibold text-ink-soft">Escribe y {language.mascot_name} te subraya cada error con su explicación.</p>
        </div>
      </header>

      <div className="flex gap-2 rounded-2xl bg-[#f3eadc] p-1.5">
        <TabButton active={tab === "free"} onClick={() => setTab("free")}>
          ✏️ Escritura libre
        </TabButton>
        <TabButton active={tab === "exam"} onClick={() => setTab("exam")}>
          🎓 Modo examen {!hasExams && <span className="text-xs opacity-70">(pronto)</span>}
        </TabButton>
      </div>

      {tab === "free" ? <FreeWriting /> : <ExamWriting initialExam={startOnExam ? focus : undefined} />}
    </div>
  );
}

function TabButton({ active, onClick, children }: { active: boolean; onClick: () => void; children: React.ReactNode }) {
  return (
    <button
      onClick={onClick}
      className={`flex-1 cursor-pointer rounded-xl px-4 py-2.5 font-display text-lg font-semibold transition ${
        active ? "raised bg-white text-teal-700" : "text-ink-soft hover:bg-white/60"
      }`}
      style={{ "--raise-color": "#e2d6c3" } as React.CSSProperties}
    >
      {children}
    </button>
  );
}
