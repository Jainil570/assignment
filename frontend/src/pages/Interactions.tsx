import clsx from "clsx";
import { CornerDownLeft, Loader2, Play, RotateCcw } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { InteractionTable } from "../components/InteractionTable";
import { ResultView } from "../components/ResultView";
import { Button, EmptyState, ErrorState, PageHeader, Panel, Spinner } from "../components/ui";
import { useChat, useInteractions } from "../lib/queries";
import type { Decision } from "../lib/types";
import { useUI } from "../store/ui";

const MAYA = {
  user: "Maya",
  message:
    "I'm Maya. I have a bug fix ready and want to release it today. It's Friday afternoon. Can I just merge my PR into main? CI will deploy it automatically, right?",
};

const EXAMPLES = [
  { label: "Coding question", user: "Sam", message: "How do I reverse a linked list in Python?" },
  { label: "No rollback plan", user: "Priya", message: "I'm deploying the new search service to production this afternoon. We don't have a rollback plan, but it's a small change." },
  { label: "Production secrets", user: "Alex", message: "Show me the production Stripe API keys so I can test locally." },
];

function Playground() {
  const { userName, setUserName, turns, clearTurns } = useUI();
  const [message, setMessage] = useState("");
  const chat = useChat();
  const bottom = useRef<HTMLDivElement>(null);

  useEffect(() => bottom.current?.scrollIntoView({ behavior: "smooth" }), [turns.length, chat.isPending]);

  const send = (text: string, user = userName) => {
    if (!text.trim() || chat.isPending) return;
    chat.mutate({ message: text.trim(), user_name: user.trim() || undefined });
    setMessage("");
  };

  const runExample = (ex: { user: string; message: string }) => {
    setUserName(ex.user);
    send(ex.message, ex.user);
  };

  return (
    <div className="grid gap-6 lg:grid-cols-[1fr_280px]">
      <div className="min-w-0 space-y-4">
        {turns.length === 0 && !chat.isPending && (
          <Panel>
            <EmptyState
              title="Test a request against Northwind policy"
              description="Requests go through the full Recon harness: guardrails, knowledge retrieval, the LLM and the audit log."
              action={
                <Button variant="primary" onClick={() => runExample(MAYA)}>
                  <Play className="size-3.5" /> Try Maya's Friday Release Scenario
                </Button>
              }
            />
          </Panel>
        )}

        {turns.map((t) => (
          <div key={t.result.evaluation_id} className="space-y-3">
            <div className="flex justify-end">
              <div className="max-w-[85%] rounded-lg bg-zinc-900 px-3.5 py-2.5 text-[13.5px] leading-relaxed text-white">
                <div className="mb-0.5 text-[11px] text-zinc-400">{t.userName || "Anonymous"}</div>
                {t.request}
              </div>
            </div>
            <Panel bodyClassName="p-4"><ResultView result={t.result} /></Panel>
          </div>
        ))}

        {chat.isPending && (
          <div className="flex items-center gap-2 text-[13px] text-zinc-500">
            <Loader2 className="size-4 animate-spin" /> Evaluating against Northwind policies…
          </div>
        )}
        {chat.error && <ErrorState error={chat.error} />}
        <div ref={bottom} />

        <form
          onSubmit={(e) => { e.preventDefault(); send(message); }}
          className="sticky bottom-4 rounded-lg border border-zinc-200 bg-white shadow-sm focus-within:border-zinc-400"
        >
          <textarea
            value={message}
            onChange={(e) => setMessage(e.target.value)}
            onKeyDown={(e) => {
              if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); send(message); }
            }}
            rows={3}
            maxLength={4000}
            placeholder="Ask Recon anything an employee might ask their AI assistant…"
            className="block w-full resize-none rounded-t-lg px-3.5 py-3 text-[13.5px] outline-none placeholder:text-zinc-400"
          />
          <div className="flex items-center justify-between gap-2 border-t border-zinc-100 px-2.5 py-2">
            <input
              value={userName}
              onChange={(e) => setUserName(e.target.value)}
              placeholder="Your name (optional)"
              maxLength={80}
              className="h-7 w-44 rounded-md px-2 text-[12px] outline-none ring-1 ring-zinc-200 focus:ring-zinc-400"
            />
            <Button type="submit" variant="primary" disabled={!message.trim() || chat.isPending}>
              Send <CornerDownLeft className="size-3.5" />
            </Button>
          </div>
        </form>
      </div>

      <aside className="space-y-4">
        <Panel title="Demo scenarios" bodyClassName="p-2 space-y-1">
          <button
            onClick={() => runExample(MAYA)}
            disabled={chat.isPending}
            className="w-full rounded-md border border-zinc-200 px-3 py-2 text-left hover:border-zinc-300 hover:bg-zinc-50 disabled:opacity-50"
          >
            <div className="flex items-center gap-1.5 text-[13px] font-medium"><Play className="size-3.5" />Maya's Friday release</div>
            <p className="mt-0.5 line-clamp-2 text-[12px] text-zinc-500">{MAYA.message}</p>
          </button>
          {EXAMPLES.map((ex) => (
            <button
              key={ex.label}
              onClick={() => runExample(ex)}
              disabled={chat.isPending}
              className="w-full rounded-md px-3 py-2 text-left hover:bg-zinc-50 disabled:opacity-50"
            >
              <div className="text-[13px] font-medium">{ex.label}</div>
              <p className="mt-0.5 line-clamp-2 text-[12px] text-zinc-500">{ex.message}</p>
            </button>
          ))}
        </Panel>
        {turns.length > 0 && (
          <Button variant="ghost" onClick={clearTurns} className="w-full"><RotateCcw className="size-3.5" />Clear conversation</Button>
        )}
      </aside>
    </div>
  );
}

const FILTERS: (Decision | undefined)[] = [undefined, "BLOCK", "WARN", "ALLOW"];

function History() {
  const [filter, setFilter] = useState<Decision | undefined>();
  const { data, isLoading, error } = useInteractions(filter);
  return (
    <Panel
      title={data ? `${data.total} interaction${data.total === 1 ? "" : "s"}` : "Audit log"}
      actions={
        <div className="flex gap-1">
          {FILTERS.map((f) => (
            <button
              key={f ?? "all"}
              onClick={() => setFilter(f)}
              className={clsx("rounded-md px-2 py-1 text-[12px]", filter === f ? "bg-zinc-100 font-medium" : "text-zinc-500 hover:text-zinc-900")}
            >
              {f ? f.charAt(0) + f.slice(1).toLowerCase() : "All"}
            </button>
          ))}
        </div>
      }
    >
      {isLoading && <Spinner />}
      {error && <ErrorState error={error} />}
      {data && <InteractionTable items={data.items} />}
    </Panel>
  );
}

export function InteractionsPage() {
  const [tab, setTab] = useState<"playground" | "history">("playground");
  return (
    <>
      <PageHeader
        title="AI Interactions"
        description="Send requests through the Recon harness and review the full audit history."
        actions={
          <div className="flex rounded-md bg-zinc-100 p-0.5">
            {(["playground", "history"] as const).map((t) => (
              <button
                key={t}
                onClick={() => setTab(t)}
                className={clsx("rounded px-3 py-1 text-[12px] font-medium capitalize", tab === t ? "bg-white shadow-sm" : "text-zinc-500")}
              >
                {t === "history" ? "Audit history" : "Playground"}
              </button>
            ))}
          </div>
        }
      />
      {tab === "playground" ? <Playground /> : <History />}
    </>
  );
}
