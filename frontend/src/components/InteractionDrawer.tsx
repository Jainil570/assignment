import { X } from "lucide-react";
import { useEffect } from "react";
import { useInteraction } from "../lib/queries";
import { useUI } from "../store/ui";
import { ResultView } from "./ResultView";
import { Badge, ErrorState, Spinner } from "./ui";

export function InteractionDrawer() {
  const { selectedInteractionId: id, closeInteraction } = useUI();
  const { data, isLoading, error } = useInteraction(id);

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => e.key === "Escape" && closeInteraction();
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [closeInteraction]);

  if (!id) return null;
  return (
    <div className="fixed inset-0 z-40 flex justify-end">
      <div className="absolute inset-0 bg-zinc-900/20" onClick={closeInteraction} />
      <aside className="relative flex h-full w-full max-w-2xl flex-col border-l border-zinc-200 bg-zinc-50 shadow-xl">
        <header className="flex items-center justify-between border-b border-zinc-200 bg-white px-5 py-3">
          <div>
            <h2 className="text-[13px] font-semibold">Interaction detail</h2>
            <code className="text-[11px] text-zinc-500">{id}</code>
          </div>
          <button onClick={closeInteraction} className="rounded-md p-1 text-zinc-500 hover:bg-zinc-100" aria-label="Close">
            <X className="size-4" />
          </button>
        </header>
        <div className="flex-1 overflow-y-auto px-5 py-5">
          {isLoading && <Spinner />}
          {error && <ErrorState error={error} />}
          {data && (
            <div className="space-y-5">
              <div>
                <div className="mb-2 flex flex-wrap items-center gap-2 text-[12px] text-zinc-500">
                  <span className="font-medium text-zinc-800">{data.user_name || "Anonymous"}</span>
                  <span>·</span>
                  <span>{new Date(data.created_at).toLocaleString()}</span>
                  <Badge>{data.channel.toUpperCase()}</Badge>
                  <Badge>{data.mode === "chat" ? "Chat" : "Policy check"}</Badge>
                </div>
                <div className="rounded-md border border-zinc-200 bg-white px-4 py-3 text-[13.5px] leading-relaxed whitespace-pre-wrap">
                  {data.request}
                </div>
                {data.context && <p className="mt-2 text-[12px] text-zinc-500">Context: {data.context}</p>}
              </div>
              <ResultView result={data} />
              <p className="text-[11px] text-zinc-400">Provider: {data.provider}{data.model ? ` · ${data.model}` : ""}</p>
            </div>
          )}
        </div>
      </aside>
    </div>
  );
}
