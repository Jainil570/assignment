import { create } from "zustand";
import type { ReconResult } from "../lib/types";

export type Page = "overview" | "interactions" | "policies" | "knowledge" | "settings";

export interface Turn {
  request: string;
  userName?: string;
  result: ReconResult;
}

interface UIState {
  page: Page;
  selectedInteractionId: string | null;
  userName: string;
  turns: Turn[];
  setPage: (page: Page) => void;
  openInteraction: (id: string) => void;
  closeInteraction: () => void;
  setUserName: (name: string) => void;
  addTurn: (turn: Turn) => void;
  clearTurns: () => void;
}

const PAGES: Page[] = ["overview", "interactions", "policies", "knowledge", "settings"];

/** URL hash <-> state, so refresh/back keep the current page: #/policies, #/overview?i=ev_123 */
function readHash(): { page: Page; selectedInteractionId: string | null } {
  const [path, query] = window.location.hash.replace(/^#\/?/, "").split("?");
  const page = PAGES.includes(path as Page) ? (path as Page) : "overview";
  return { page, selectedInteractionId: new URLSearchParams(query).get("i") };
}

export const useUI = create<UIState>((set) => ({
  ...readHash(),
  userName: "",
  turns: [],
  setPage: (page) => set({ page }),
  openInteraction: (id) => set({ selectedInteractionId: id }),
  closeInteraction: () => set({ selectedInteractionId: null }),
  setUserName: (userName) => set({ userName }),
  addTurn: (turn) => set((s) => ({ turns: [...s.turns, turn] })),
  clearTurns: () => set({ turns: [] }),
}));

useUI.subscribe((s) => {
  const hash = `#/${s.page}${s.selectedInteractionId ? `?i=${encodeURIComponent(s.selectedInteractionId)}` : ""}`;
  if (window.location.hash !== hash) window.history.replaceState(null, "", hash);
});
window.addEventListener("hashchange", () => useUI.setState(readHash()));
