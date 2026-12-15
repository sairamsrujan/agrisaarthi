// Types and calls for the Python backend (agrisaarthi/app.py).
export type Status = "ok" | "UNCERTAIN__needs_review" | "not_supported";
export type Source = [title: string, url: string];
export type Advice = { steps: string[]; weather_tips: string[]; sources: Source[]; written_by: string; tried: string[] };
export type Weather = { place: string; temperature: number; humidity: number; rain_mm: number };
export type Diagnosis = {
  id: string; label: string; name: string | null; status: Status; crop: string | null;
  confidence: number; threshold: number; healthy: boolean; stopped_because: string | null;
  severity: { percent: number; level: "mild" | "moderate" | "severe" } | null;
  alternatives: { label: string; name: string | null; confidence: number }[];
  heatmap: string; weather: Weather | null; advice: Advice | null;
};
export type Citation = { n: number; title: string; section: string; source: string; url: string; label?: string; text?: string };
export type Answer = { answer: string; citations: Citation[]; refused: boolean; written_by: string; tried: string[] };
export type HistoryItem = {
  id: string; time: string; language: string; label: string; status: Status; confidence: number;
  request_id: string | null; request_status: string | null; expert_reply: string | null; name: string | null;
  result: Diagnosis;
};
export type ExpertRequest = {
  id: string; diagnosis_id: string; time: string; note: string; status: "waiting" | "answered";
  reply: string | null; replied_at: string | null; label: string; confidence: number; language: string;
};

export class ApiError extends Error {}

async function call<T>(url: string, init?: RequestInit): Promise<T> {
  const reply = await fetch(url, init);
  const body = await reply.json().catch(() => ({}));
  if (!reply.ok) throw new ApiError(typeof body.detail === "string" ? body.detail : "errServer");
  return body as T;
}

const json = (body: unknown): RequestInit => ({
  method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body),
});

export const api = {
  diagnose(photo: File, language: string, place: string) {
    const form = new FormData();
    form.append("image", photo);
    form.append("language", language);
    form.append("place", place);
    return call<Diagnosis>("/api/diagnose", { method: "POST", body: form });
  },
  ask: (question: string, language: string, label?: string | null) =>
    call<Answer>("/api/ask", json({ question, language, label: label ?? null })),
  history: (language: string) => call<HistoryItem[]>(`/api/history?language=${language}`),
  sendToExpert: (diagnosis_id: string, note: string) => call<{ number: string }>("/api/expert", json({ diagnosis_id, note })),
  expertList: (status?: string) => call<ExpertRequest[]>("/api/expert" + (status ? `?status=${status}` : "")),
  reply: (id: string, reply: string) => call<{ ok: boolean }>(`/api/expert/${id}/reply`, json({ reply })),
  report: () => call<Record<string, any>>("/api/report"),
  photoUrl: (id: string) => `/api/photos/${id}`,
};

// "Tomato___Early_blight" -> "Tomato · Early blight" (used where no translated name is available)
export function plainLabel(label: string) {
  if (label === "Other___not_supported") return "Not supported";
  const [crop, disease] = label.replace("Pepper,_bell", "Capsicum").split("___");
  return `${crop} · ${disease.replace("Tomato_", "").replace(/_/g, " ")}`;
}
