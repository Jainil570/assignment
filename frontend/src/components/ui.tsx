import clsx from "clsx";
import { AlertTriangle, Ban, CheckCircle2, Inbox, Loader2, type LucideIcon } from "lucide-react";
import type { ReactNode } from "react";
import type { Decision, RiskLevel } from "../lib/types";

export function Badge({ children, tone = "neutral", className }: {
  children: ReactNode; tone?: "neutral" | "green" | "amber" | "red" | "blue"; className?: string;
}) {
  const tones = {
    neutral: "bg-zinc-100 text-zinc-700 ring-zinc-200",
    green: "bg-emerald-50 text-emerald-700 ring-emerald-200",
    amber: "bg-amber-50 text-amber-800 ring-amber-200",
    red: "bg-red-50 text-red-700 ring-red-200",
    blue: "bg-indigo-50 text-indigo-700 ring-indigo-200",
  };
  return (
    <span className={clsx("inline-flex items-center gap-1 rounded-md px-1.5 py-0.5 text-[11px] font-medium ring-1 ring-inset whitespace-nowrap", tones[tone], className)}>
      {children}
    </span>
  );
}

const DECISION: Record<Decision, { tone: "green" | "amber" | "red"; icon: LucideIcon }> = {
  ALLOW: { tone: "green", icon: CheckCircle2 },
  WARN: { tone: "amber", icon: AlertTriangle },
  BLOCK: { tone: "red", icon: Ban },
};

export function DecisionBadge({ decision }: { decision: Decision }) {
  const { tone, icon: Icon } = DECISION[decision];
  return <Badge tone={tone}><Icon className="size-3" />{decision}</Badge>;
}

export function RiskBadge({ risk }: { risk: RiskLevel }) {
  const dot = { LOW: "bg-zinc-400", MEDIUM: "bg-amber-400", HIGH: "bg-orange-500", CRITICAL: "bg-red-600" }[risk];
  return (
    <span className="inline-flex items-center gap-1.5 text-xs text-zinc-600">
      <span className={clsx("size-1.5 rounded-full", dot)} />
      {risk.charAt(0) + risk.slice(1).toLowerCase()}
    </span>
  );
}

export function Panel({ title, actions, children, className, bodyClassName }: {
  title?: ReactNode; actions?: ReactNode; children: ReactNode; className?: string; bodyClassName?: string;
}) {
  return (
    <section className={clsx("rounded-lg border border-zinc-200 bg-white", className)}>
      {(title || actions) && (
        <header className="flex items-center justify-between gap-3 border-b border-zinc-200 px-4 py-2.5">
          <h2 className="text-[13px] font-medium text-zinc-900">{title}</h2>
          {actions}
        </header>
      )}
      <div className={bodyClassName}>{children}</div>
    </section>
  );
}

export function Button({ children, variant = "secondary", className, ...props }:
  React.ButtonHTMLAttributes<HTMLButtonElement> & { variant?: "primary" | "secondary" | "ghost" }) {
  const variants = {
    primary: "bg-zinc-900 text-white hover:bg-zinc-800 disabled:bg-zinc-400",
    secondary: "bg-white text-zinc-800 ring-1 ring-inset ring-zinc-200 hover:bg-zinc-50 disabled:text-zinc-400",
    ghost: "text-zinc-600 hover:bg-zinc-100 hover:text-zinc-900",
  };
  return (
    <button
      className={clsx("inline-flex h-8 items-center justify-center gap-1.5 rounded-md px-3 text-[13px] font-medium transition-colors disabled:cursor-not-allowed", variants[variant], className)}
      {...props}
    >
      {children}
    </button>
  );
}

export function PageHeader({ title, description, actions }: { title: string; description?: string; actions?: ReactNode }) {
  return (
    <div className="mb-6 flex flex-wrap items-end justify-between gap-3">
      <div>
        <h1 className="text-lg font-semibold tracking-tight">{title}</h1>
        {description && <p className="mt-0.5 text-[13px] text-zinc-500">{description}</p>}
      </div>
      {actions}
    </div>
  );
}

export function Spinner({ label = "Loading" }: { label?: string }) {
  return (
    <div className="flex items-center justify-center gap-2 py-10 text-[13px] text-zinc-500">
      <Loader2 className="size-4 animate-spin" />{label}
    </div>
  );
}

export function EmptyState({ title, description, icon: Icon = Inbox, action }: {
  title: string; description?: string; icon?: LucideIcon; action?: ReactNode;
}) {
  return (
    <div className="flex flex-col items-center justify-center px-6 py-12 text-center">
      <Icon className="size-5 text-zinc-400" />
      <p className="mt-3 text-[13px] font-medium text-zinc-800">{title}</p>
      {description && <p className="mt-1 max-w-sm text-[13px] text-zinc-500">{description}</p>}
      {action && <div className="mt-4">{action}</div>}
    </div>
  );
}

export function ErrorState({ error }: { error: unknown }) {
  const message = error instanceof Error ? error.message : "Something went wrong.";
  return (
    <div className="m-4 flex items-start gap-2 rounded-md border border-red-200 bg-red-50 px-3 py-2.5 text-[13px] text-red-800">
      <AlertTriangle className="mt-0.5 size-4 shrink-0" />
      <span>{message}</span>
    </div>
  );
}

export function timeAgo(iso: string): string {
  const s = Math.max(0, (Date.now() - new Date(iso).getTime()) / 1000);
  if (s < 60) return "just now";
  if (s < 3600) return `${Math.floor(s / 60)}m ago`;
  if (s < 86400) return `${Math.floor(s / 3600)}h ago`;
  return new Date(iso).toLocaleDateString(undefined, { month: "short", day: "numeric" });
}

/** Minimal formatter for LLM text: paragraphs, bullet/numbered lists and **bold**. */
export function FormattedText({ text }: { text: string }) {
  const bold = (line: string) =>
    line.split(/(\*\*[^*]+\*\*)/g).map((part, i) =>
      part.startsWith("**") && part.endsWith("**") ? <strong key={i} className="font-semibold">{part.slice(2, -2)}</strong> : part,
    );
  return (
    <div className="space-y-1.5 text-[13.5px] leading-relaxed text-zinc-800">
      {text.split("\n").map((raw, i) => {
        const line = raw.trimEnd();
        if (!line.trim()) return <div key={i} className="h-1.5" />;
        const num = line.match(/^\s*(\d+)[.)]\s+(.*)$/);
        if (num) return <div key={i} className="flex gap-2 pl-1"><span className="w-4 shrink-0 text-right tabular-nums text-zinc-400">{num[1]}.</span><span>{bold(num[2])}</span></div>;
        const bullet = line.match(/^\s*[-*•]\s+(.*)$/);
        if (bullet) return <div key={i} className="flex gap-2 pl-1"><span className="w-4 shrink-0 text-right text-zinc-400">•</span><span>{bold(bullet[1])}</span></div>;
        return <p key={i}>{bold(line)}</p>;
      })}
    </div>
  );
}
