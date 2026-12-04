import { Badge, ErrorState, PageHeader, Panel, Spinner } from "../components/ui";
import { useHealth } from "../lib/queries";

function Row({ label, children }: { label: string; children: React.ReactNode }) {
  return (
    <div className="flex items-center justify-between gap-4 px-4 py-3 text-[13px]">
      <span className="text-zinc-500">{label}</span>
      <span className="text-right text-zinc-900">{children}</span>
    </div>
  );
}

const LAYERS = [
  { name: "Guardrails", status: "Implemented", tone: "green" as const, text: "Deterministic policy rules tied to exact knowledge-base clauses, plus an LLM classifier for ambiguous requests that can only escalate." },
  { name: "Safety", status: "Minimal", tone: "amber" as const, text: "Redacts credential-shaped values before the LLM and audit log; scans generated output. PII detection and org-wide restrictions are planned." },
  { name: "Behaviour", status: "Minimal", tone: "amber" as const, text: "Adds coaching directives to the LLM prompt and ensures WARN/BLOCK responses end with a clarifying question. Personalisation is planned." },
];

export function SettingsPage() {
  const { data, isLoading, error } = useHealth();
  return (
    <>
      <PageHeader title="Settings" description="Read-only harness configuration. Change these with environment variables (see .env.example)." />
      {isLoading && <Spinner />}
      {error && <ErrorState error={error} />}
      {data && (
        <div className="grid gap-6 lg:grid-cols-2">
          <Panel title="Harness" bodyClassName="divide-y divide-zinc-100">
            <Row label="Status"><Badge tone="green">Online</Badge></Row>
            <Row label="LLM provider">
              {data.mock_mode ? <Badge tone="amber">Mock mode</Badge> : <span className="capitalize">{data.llm_provider}</span>}
            </Row>
            <Row label="Model"><code className="text-[12px]">{data.model ?? "—"}</code></Row>
            <Row label="Knowledge documents">{data.knowledge_documents} ({data.knowledge_chunks} chunks)</Row>
            <Row label="Deterministic guardrail rules">{data.guardrail_rules}</Row>
            <Row label="Version">{data.version}</Row>
          </Panel>
          <Panel title="Harness layers" bodyClassName="divide-y divide-zinc-100">
            {LAYERS.map((l) => (
              <div key={l.name} className="px-4 py-3">
                <div className="flex items-center justify-between text-[13px] font-medium">{l.name}<Badge tone={l.tone}>{l.status}</Badge></div>
                <p className="mt-1 text-[12.5px] text-zinc-500">{l.text}</p>
              </div>
            ))}
          </Panel>
          {data.mock_mode && (
            <div className="rounded-lg border border-amber-200 bg-amber-50 px-4 py-3 text-[13px] text-amber-900 lg:col-span-2">
              Recon is running without an LLM. Guardrails, retrieval and auditing work normally; responses are generated deterministically from the policy evaluation.
              Set <code>ANTHROPIC_API_KEY</code> in <code>.env</code> and restart the backend to enable generated responses and LLM-assisted classification.
            </div>
          )}
        </div>
      )}
    </>
  );
}
