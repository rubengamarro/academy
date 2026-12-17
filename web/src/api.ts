// Cliente de la API: una función tipada por cada operación del backend.
// Los tipos reflejan los modelos Pydantic de src/academia/api/schemas.py.

export type Language = {
  code: string;
  name: string;
  native_name: string;
  label: string;
  flag: string;
  mascot: MascotKind;
  mascot_name: string;
  exam_skills: string[];
};

export type MascotKind =
  | "fox"
  | "bulldog"
  | "bull"
  | "rooster"
  | "dachshund"
  | "wolf"
  | "toucan"
  | "panda"
  | "donkey";

export type Course = { language: string; level: string; started_at: string };

export type Profile = {
  id: number;
  name: string;
  avatar: string;
  native_language: string;
  daily_goal_xp: number;
  created_at: string;
  courses: Course[];
};

export type Achievement = {
  code: string;
  title: string;
  description: string;
  icon: string;
  unlocked_at: string | null;
};

export type Level = { level: number; xp_into_level: number; xp_for_next: number; progress: number };

export type Dashboard = {
  profile_name: string;
  language: Language;
  cefr_level: string;
  xp: number;
  level: Level;
  today_xp: number;
  daily_goal_xp: number;
  streak: number;
  longest_streak: number;
  achievements: Achievement[];
};

/** What the backend returns after earning XP: drives the celebrations. */
export type XpGain = {
  amount: number;
  course_xp: number;
  leveled_up: boolean;
  level_after: number;
  new_achievements: Achievement[];
};

export class ApiError extends Error {
  constructor(
    public status: number,
    message: string,
  ) {
    super(message);
  }
}

/** fetch() + JSON + errores legibles. */
export async function request<T>(path: string, options: RequestInit = {}): Promise<T> {
  const response = await fetch(path, {
    ...options,
    headers:
      options.body instanceof FormData
        ? options.headers
        : { "Content-Type": "application/json", ...options.headers },
  });
  if (!response.ok) {
    let message = response.statusText;
    try {
      const body = await response.json();
      message = typeof body.detail === "string" ? body.detail : JSON.stringify(body.detail);
    } catch {
      /* sin cuerpo JSON */
    }
    throw new ApiError(response.status, message);
  }
  return (response.status === 204 ? undefined : await response.json()) as T;
}

// --- Jobs (tareas largas en segundo plano) ---------------------------------------

export type Job<T> = {
  id: string;
  status: "queued" | "running" | "done" | "error" | "cancelled";
  progress: number;
  message: string;
  result: T | null;
  error: string | null;
  ahead: number; // tareas que van antes en la cola del modelo
};

/** El alumno canceló la espera (o se fue de la página): no es un error que enseñar. */
export class JobCancelledError extends Error {
  constructor() {
    super("Cancelado");
  }
}

// --- Speaking --------------------------------------------------------------------

export type Character = { id: string; name: string; emoji: string; color: string; title: string; scene: string };
export type Topic = { id: string; emoji: string; label: string };
export type Partner = Character & { kind: "character" | "mascot" };

export type ReportError = {
  original: string;
  correction: string;
  explanation: string;
  category: string;
  label: string;
};

export type ConversationReport = {
  total_messages: number;
  total_errors: number;
  messages: { text: string; failed: boolean; errors: ReportError[] }[];
  errors_by_category: { category: string; label: string; count: number }[];
  feedback: { summary: string; strengths: string[]; tips: string[] } | null;
};

// --- Writing ---------------------------------------------------------------------

export type ExamTask = { id: string; kind: string; title: string; prompt: string };

export type WritingExam = {
  skill: string;
  exam: string;
  word_limit: string;
  min_words: number;
  max_words: number;
  max_score: number;
  criteria: string[];
  tasks: ExamTask[];
};

export type Feedback = { summary: string; strengths: string[]; tips: string[] };

export type LocatedError = ReportError & { start: number; end: number };

export type FreeWritingResult = {
  text: string;
  truncated: boolean;
  errors: LocatedError[];
  feedback: Feedback | null;
  xp: XpGain;
};

export type ExamResult = {
  exam: string;
  final_score: number;
  max_final_score: number;
  word_count: number;
  word_limit: string;
  within_word_limit: boolean;
  criteria: { code: string; label: string; score: number; max_score: number; comment: string }[];
  summary: string;
  improvements: string[];
  xp: XpGain;
};

// --- Exámenes y ejercicios ---------------------------------------------------------

export type GrammarCategory = {
  code: string;
  label: string;
  description: string;
  examples: string[];
  errors: number;
  correct: number;
  total: number;
};

export type GrammarExercise = { sentence: string; options: string[]; answer: string; explanation: string };

export type GrammarSet = {
  category: string;
  label: string;
  based_on_your_mistakes: number;
  exercises: GrammarExercise[];
};

export type GrammarAnswer = { sentence: string; correct_answer: string; given_answer: string; is_correct: boolean };

export type MockExam = {
  exam_id: number;
  level: string;
  use_of_language: { id: string; sentence: string; options: string[] }[];
  reading: { title: string; text: string; questions: { id: string; question: string; options: string[] }[] };
  writing: { mode: "exam" | "free"; skill: string | null; title: string; prompt: string };
};

export type ExamGrade = {
  score: number;
  max_score: number;
  results: { id: string; given: string; answer: string; correct: boolean; explanation: string }[];
  xp: XpGain;
};

export type ExamHistoryItem = { id: number; level: string; created_at: string; score: number; max_score: number };

export type Section = "speaking" | "writing" | "practice";

export type TutorAction = { section: Section; label: string; focus: string };

export type TutorReply = { reply: string; actions: TutorAction[]; tools_used: string[] };

const post = <T>(path: string, body: unknown) =>
  request<T>(path, { method: "POST", body: JSON.stringify(body) });

export const api = {
  languages: () => request<Language[]>("/api/languages"),
  profiles: () => request<Profile[]>("/api/profiles"),
  profile: (id: number) => request<Profile>(`/api/profiles/${id}`),
  createProfile: (data: { name: string; avatar: string; native_language: string }) =>
    post<Profile>("/api/profiles", data),
  startCourse: (profileId: number, language: string, level: string) =>
    post<Course>(`/api/profiles/${profileId}/courses`, { language, level }),
  dashboard: (profileId: number, language: string) =>
    request<Dashboard>(`/api/profiles/${profileId}/courses/${language}/dashboard`),

  askTutor: (profileId: number, language: string, message: string) =>
    post<TutorReply>(`/api/tutor/${profileId}/${language}/messages`, { message }),
  resetTutor: (profileId: number, language: string) =>
    request<void>(`/api/tutor/${profileId}/${language}`, { method: "DELETE" }),

  health: () =>
    request<{ status: string; llm_model: string; llm_provider: string; llm_local: boolean }>("/api/health"),
  job: <T>(id: string) => request<Job<T>>(`/api/jobs/${id}`),
  cancelJob: (id: string) => request<{ cancelled: boolean }>(`/api/jobs/${id}`, { method: "DELETE" }),

  cast: () => request<{ characters: Character[]; topics: Topic[] }>("/api/speaking/cast"),
  startSpeaking: (data: { profile_id: number; language: string; character_id?: string; topic_id?: string }) =>
    post<{ session_id: string; partner: Partner }>("/api/speaking/sessions", data),
  finishSpeaking: (sessionId: string) => post<{ job_id: string }>(`/api/speaking/sessions/${sessionId}/finish`, {}),

  writingExams: (language: string) => request<WritingExam[]>(`/api/writing/exams?language=${language}`),
  writeFree: (data: { profile_id: number; language: string; text: string }) =>
    post<{ job_id: string }>("/api/writing/free", data),
  writeExam: (data: { profile_id: number; language: string; exam: string; task: string; text: string }) =>
    post<{ job_id: string }>("/api/writing/exam", data),

  grammarCategories: (profileId: number, language: string) =>
    request<{ recommended: string | null; categories: GrammarCategory[] }>(
      `/api/practice/categories?profile_id=${profileId}&language=${language}`,
    ),
  startGrammar: (data: { profile_id: number; language: string; category: string | null; count: number }) =>
    post<{ job_id: string }>("/api/practice/grammar", data),
  saveGrammar: (data: { profile_id: number; language: string; category: string; answers: GrammarAnswer[] }) =>
    post<XpGain>("/api/practice/grammar/results", data),
  createExam: (data: { profile_id: number; language: string; level: string }) =>
    post<{ job_id: string }>("/api/practice/exams", data),
  submitExam: (examId: number, answers: Record<string, string>) =>
    post<ExamGrade>(`/api/practice/exams/${examId}/submit`, { answers }),
  examHistory: (profileId: number, language: string) =>
    request<ExamHistoryItem[]>(`/api/practice/exams?profile_id=${profileId}&language=${language}`),

  transcribe: async (audio: Blob, language: string) => {
    const form = new FormData();
    form.append("audio", audio, "recording.webm");
    form.append("language", language);
    return request<{ text: string }>("/api/speech/transcribe", { method: "POST", body: form });
  },
  synthesize: async (language: string, text: string, slow: boolean): Promise<Blob> => {
    const response = await fetch("/api/speech/synthesize", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ language, text, slow }),
    });
    if (!response.ok) throw new ApiError(response.status, (await response.json()).detail ?? "Sin voz");
    return response.blob();
  },
};

/**
 * POST que devuelve texto en streaming: llama a onText con el texto acumulado
 * cada vez que llega un trozo, y al final devuelve el texto completo.
 */
export async function streamText(path: string, body: unknown, onText: (text: string) => void): Promise<string> {
  const response = await fetch(path, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: body === undefined ? undefined : JSON.stringify(body),
  });
  if (!response.ok || !response.body) {
    let message = response.statusText;
    try {
      message = (await response.json()).detail ?? message;
    } catch {
      /* sin JSON */
    }
    throw new ApiError(response.status, message);
  }
  const reader = response.body.getReader();
  const decoder = new TextDecoder();
  let text = "";
  for (;;) {
    const { done, value } = await reader.read();
    if (done) break;
    text += decoder.decode(value, { stream: true });
    onText(text);
  }
  return text;
}

/**
 * Pregunta por un job cada poco hasta que termina; avisa de cada cambio.
 * Si `signal` se aborta (botón Cancelar o el alumno se va), cancela el job en el
 * servidor para que no ocupe la cola del modelo, y lanza JobCancelledError.
 */
export async function waitForJob<T>(
  id: string,
  onUpdate: (job: Job<T>) => void,
  signal?: AbortSignal,
  every = 1200,
): Promise<T> {
  const cancel = () => void api.cancelJob(id).catch(() => undefined);
  signal?.addEventListener("abort", cancel, { once: true });
  try {
    for (;;) {
      if (signal?.aborted) throw new JobCancelledError();
      const job = await api.job<T>(id);
      if (signal?.aborted) throw new JobCancelledError();
      onUpdate(job);
      if (job.status === "done") return job.result as T;
      if (job.status === "error") throw new Error(job.error ?? "La tarea ha fallado");
      if (job.status === "cancelled") throw new JobCancelledError();
      await new Promise((resolve) => setTimeout(resolve, every));
    }
  } finally {
    signal?.removeEventListener("abort", cancel);
  }
}
