import { keepPreviousData, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api, type ChatInput } from "./api";
import { useUI } from "../store/ui";

export const useHealth = () => useQuery({ queryKey: ["health"], queryFn: api.health, refetchInterval: 30_000 });
export const useOverview = () => useQuery({ queryKey: ["overview"], queryFn: api.overview });
export const useInteractions = (decision?: string) =>
  useQuery({ queryKey: ["interactions", decision ?? "all"], queryFn: () => api.interactions(decision) });
export const useInteraction = (id: string | null) =>
  useQuery({ queryKey: ["interaction", id], queryFn: () => api.interaction(id!), enabled: !!id });
export const usePolicies = () => useQuery({ queryKey: ["policies"], queryFn: api.policies });
export const useKnowledge = (q: string) =>
  useQuery({ queryKey: ["knowledge", q], queryFn: () => api.knowledge(q || undefined), placeholderData: keepPreviousData });

export function useChat() {
  const qc = useQueryClient();
  const addTurn = useUI((s) => s.addTurn);
  return useMutation({
    mutationFn: (input: ChatInput) => api.chat(input),
    onSuccess: (result, input) => {
      addTurn({ request: input.message, userName: input.user_name, result });
      // New interaction: refresh everything that reads the audit log.
      qc.invalidateQueries({ queryKey: ["overview"] });
      qc.invalidateQueries({ queryKey: ["interactions"] });
    },
  });
}
