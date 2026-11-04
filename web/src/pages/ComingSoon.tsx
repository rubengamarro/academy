import { Mascot } from "../components/Mascot";
import { useCourse } from "../lib/course";

/** Página provisional para los apartados que aún no están construidos. */
export function ComingSoon({ title }: { title: string }) {
  const { language } = useCourse();
  return (
    <div className="card flex flex-col items-center p-10 text-center">
      <Mascot kind={language.mascot} mood="thinking" size={140} />
      <h1 className="mt-2 text-3xl font-bold">{title}</h1>
      <p className="font-semibold text-ink-soft">{language.mascot_name} está preparando este apartado...</p>
    </div>
  );
}
