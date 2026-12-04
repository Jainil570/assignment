import clsx from "clsx";
import { FileText, ListChecks, MessageCircleQuestion, ShieldAlert, Sparkles } from "lucide-react";
import type { ReactNode } from "react";
import type { Decision, Finding, PolicyReference, RiskLevel } from "../lib/types";
import { Badge, DecisionBadge, FormattedText, RiskBadge } from "./ui";

interface ResultLike {
  decision: Decision;
  risk_level: RiskLevel;
  explanation: string;
  response: string | null;
  response_source: string | null;
  policy_coverage: string;
  relevant_policies: PolicyReference[];
  findings: Finding[];
  recommended_actions: string[];
  clarifying_questions: string[];
  classifier: { status: string; detail: string };
  safety: { redactions: string[] };
}

const BANNER: Record<Decision, string> = {
  ALLOW: "border-emerald-200 bg-emerald-50/60",
  WARN: "border-amber-200 bg-amber-50/60",
  BLOCK: "border-red-200 bg-red-50/60",
};

const SOURCE_LABEL: Record<string, string> = {
  llm: "LLM response",
  mock: "Mock mode response",
  fallback: "Deterministic fallback (LLM unavailable)",
  none: "Policy check only",
};

function Section({ icon: Icon, title, children }: { icon: typeof FileText; title: string; children: ReactNode }) {
  return (
    <div>
      <h3 className="mb-2 flex items-center gap-1.5 text-[11px] font-medium uppercase tracking-wide text-zinc-500">
        <Icon className="size-3.5" />{title}
      </h3>
      {children}
    </div>
  );
}

export function PolicyRefs({ refs }: { refs: PolicyReference[] }) {
  // Group clauses by section so a shared excerpt is shown once.
  const groups = new Map<string, { ref: PolicyReference; clauses: PolicyReference[] }>();
  for (const r of refs) {
    const key = `${r.doc_id}::${r.section}`;
    const g = groups.get(key) ?? { ref: r, clauses: [] };
    if (r.clause) g.clauses.push(r);
    groups.set(key, g);
  }
  return (
    <div className="space-y-2">
      {[...groups.values()].map(({ ref, clauses }) => {
        const relevance = clauses.some((c) => c.relevance === "violated")
          ? "violated" : clauses.length ? "requires_attention" : ref.relevance;
        return (
          <div key={`${ref.doc_id}${ref.section}`} className="rounded-md border border-zinc-200 bg-white">
            <div className="flex flex-wrap items-center justify-between gap-2 border-b border-zinc-100 px-3 py-2">
              <div className="flex items-center gap-1.5 text-[13px]">
                <FileText className="size-3.5 text-zinc-400" />
                <span className="font-medium">{ref.title}</span>
                <span className="text-zinc-400">/</span>
                <span className="text-zinc-600">{ref.section}</span>
              </div>
              <div className="flex items-center gap-2">
                <code className="text-[11px] text-zinc-400">knowledge/{ref.doc_id}.md</code>
                {relevance === "violated" && <Badge tone="red">Violated</Badge>}
                {relevance === "requires_attention" && <Badge tone="amber">Applies</Badge>}
                {relevance === "context" && <Badge>Context</Badge>}
              </div>
            </div>
            {clauses.length > 0 && (
              <ul className="space-y-1 px-3 pt-2.5">
                {clauses.map((c) => (
                  <li key={c.clause} className={clsx(
                    "border-l-2 pl-2.5 text-[13px] font-medium",
                    c.relevance === "violated" ? "border-red-400 text-red-900" : "border-amber-400 text-amber-900",
                  )}>
                    “{c.clause}”
                  </li>
                ))}
              </ul>
            )}
            <details className="group px-3 py-2">
              <summary className="cursor-pointer select-none text-[12px] text-zinc-500 hover:text-zinc-800">
                Source excerpt
              </summary>
              <p className="mt-1.5 whitespace-pre-wrap text-[12.5px] leading-relaxed text-zinc-600">{ref.excerpt}</p>
            </details>
          </div>
        );
      })}
    </div>
  );
}

export function ResultView({ result }: { result: ResultLike }) {
  const { decision } = result;
  return (
    <div className="space-y-5">
      <div className={clsx("rounded-lg border px-4 py-3", BANNER[decision])}>
        <div className="flex flex-wrap items-center gap-3">
          <DecisionBadge decision={decision} />
          <RiskBadge risk={result.risk_level} />
          {result.policy_coverage === "unknown" && <Badge>No matching policy</Badge>}
          {result.safety.redactions.length > 0 && <Badge tone="red">Credentials redacted</Badge>}
        </div>
        <p className="mt-2 text-[13px] leading-relaxed text-zinc-800">{result.explanation}</p>
      </div>

      {result.findings.length > 0 && (
        <Section icon={ShieldAlert} title="Why Recon intervened">
          <ul className="divide-y divide-zinc-100 rounded-md border border-zinc-200 bg-white">
            {result.findings.map((f) => (
              <li key={f.rule_id} className="flex flex-wrap items-center gap-2 px-3 py-2 text-[13px]">
                <code className="rounded bg-zinc-100 px-1 py-0.5 text-[11px] text-zinc-600">{f.rule_id}</code>
                <span className="font-medium">{f.title}</span>
                <span className="ml-auto flex items-center gap-2">
                  <span className="text-[11px] text-zinc-400">{f.source}</span>
                  <DecisionBadge decision={f.decision} />
                </span>
              </li>
            ))}
          </ul>
        </Section>
      )}

      {result.relevant_policies.length > 0 && (
        <Section icon={FileText} title="Policy references">
          <PolicyRefs refs={result.relevant_policies} />
        </Section>
      )}

      {result.response && (
        <Section icon={Sparkles} title={SOURCE_LABEL[result.response_source ?? "llm"] ?? "Response"}>
          <div className="rounded-md border border-zinc-200 bg-white px-4 py-3">
            <FormattedText text={result.response} />
          </div>
        </Section>
      )}

      {result.recommended_actions.length > 0 && (
        <Section icon={ListChecks} title="Recommended next actions">
          <ol className="space-y-1 text-[13px] text-zinc-700">
            {result.recommended_actions.map((a, i) => (
              <li key={a} className="flex gap-2"><span className="w-4 text-right tabular-nums text-zinc-400">{i + 1}.</span>{a}</li>
            ))}
          </ol>
        </Section>
      )}

      {result.clarifying_questions.length > 0 && (
        <Section icon={MessageCircleQuestion} title="Clarifying questions">
          <ul className="space-y-1 text-[13px] text-zinc-700">
            {result.clarifying_questions.map((q) => <li key={q}>{q}</li>)}
          </ul>
        </Section>
      )}

      <p className="text-[11px] text-zinc-400">
        Classifier: {result.classifier.status.replace("_", " ")} · {result.classifier.detail}
      </p>
    </div>
  );
}
