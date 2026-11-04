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
};
