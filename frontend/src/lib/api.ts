import type {
  Health, InteractionDetail, InteractionSummary, KnowledgeResponse, Overview, Policy, ReconResult,
} from "./types";

const BASE = import.meta.env.VITE_API_URL ?? "";

export class ApiError extends Error {
  constructor(public status: number, public code: string, message: string) {
    super(message);
  }
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  let res: Response;
  try {
    res = await fetch(`${BASE}${path}`, {
      ...init,
      headers: { "Content-Type": "application/json", ...init?.headers },
    });
  } catch {
    throw new ApiError(0, "network_error", "Cannot reach the Recon API. Is the backend running on port 8000?");
  }
  if (!res.ok) {
    const body = await res.json().catch(() => null);
    throw new ApiError(res.status, body?.error?.code ?? "http_error", body?.error?.message ?? res.statusText);
  }
  return res.json() as Promise<T>;
}

export interface ChatInput {
  message: string;
  user_name?: string;
  context?: string;
}

export const api = {
  health: () => request<Health>("/api/health"),
  overview: () => request<Overview>("/api/overview"),
  interactions: (decision?: string) =>
    request<{ items: InteractionSummary[]; total: number }>(
      `/api/interactions?limit=100${decision ? `&decision=${decision}` : ""}`,
    ),
  interaction: (id: string) => request<InteractionDetail>(`/api/interactions/${encodeURIComponent(id)}`),
  chat: (input: ChatInput) => request<ReconResult>("/api/chat", { method: "POST", body: JSON.stringify(input) }),
  policies: () => request<Policy[]>("/api/policies"),
  knowledge: (q?: string) =>
    request<KnowledgeResponse>(`/api/knowledge${q ? `?q=${encodeURIComponent(q)}` : ""}`),
};
