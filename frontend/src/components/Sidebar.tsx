import clsx from "clsx";
import { BookOpen, LayoutDashboard, MessagesSquare, Settings, ShieldCheck, type LucideIcon } from "lucide-react";
import { useHealth } from "../lib/queries";
import { useUI, type Page } from "../store/ui";

const NAV: { id: Page; label: string; icon: LucideIcon }[] = [
  { id: "overview", label: "Overview", icon: LayoutDashboard },
  { id: "interactions", label: "AI Interactions", icon: MessagesSquare },
  { id: "policies", label: "Policies", icon: ShieldCheck },
  { id: "knowledge", label: "Knowledge Base", icon: BookOpen },
  { id: "settings", label: "Settings", icon: Settings },
];

export function Sidebar() {
  const { page, setPage } = useUI();
  const health = useHealth();

  return (
    <aside className="flex w-56 shrink-0 flex-col border-r border-zinc-200 bg-white max-md:w-full max-md:flex-row max-md:border-r-0 max-md:border-b max-md:overflow-x-auto">
      <div className="flex items-center gap-2 px-4 py-4 max-md:py-3">
        <div className="flex size-6 items-center justify-center rounded-md bg-zinc-900">
          <span className="size-2 rounded-full border-2 border-white" />
        </div>
        <div className="leading-tight">
          <div className="text-[13px] font-semibold">Recon</div>
          <div className="text-[11px] text-zinc-500 max-md:hidden">Northwind</div>
        </div>
      </div>

      <nav className="flex-1 space-y-0.5 px-2 max-md:flex max-md:items-center max-md:space-y-0 max-md:gap-0.5">
        {NAV.map(({ id, label, icon: Icon }) => (
          <button
            key={id}
            onClick={() => setPage(id)}
            className={clsx(
              "flex w-full items-center gap-2.5 rounded-md px-2.5 py-1.5 text-[13px] transition-colors max-md:w-auto max-md:whitespace-nowrap",
              page === id ? "bg-zinc-100 font-medium text-zinc-900" : "text-zinc-600 hover:bg-zinc-50 hover:text-zinc-900",
            )}
          >
            <Icon className="size-4 text-zinc-500" />
            {label}
          </button>
        ))}
      </nav>

      <div className="border-t border-zinc-200 px-4 py-3 text-[11px] text-zinc-500 max-md:hidden">
        {health.isError ? (
          <span className="flex items-center gap-1.5"><span className="size-1.5 rounded-full bg-red-500" />API unreachable</span>
        ) : health.data ? (
          <div className="space-y-0.5">
            <span className="flex items-center gap-1.5"><span className="size-1.5 rounded-full bg-emerald-500" />Harness online</span>
            <div className="truncate">
              {health.data.mock_mode ? "Mock LLM mode" : health.data.model}
            </div>
          </div>
        ) : (
          <span>Connecting…</span>
        )}
      </div>
    </aside>
  );
}
