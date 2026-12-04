import { ArrowRight } from "lucide-react";
import { InteractionTable } from "../components/InteractionTable";
import { Button, ErrorState, PageHeader, Panel, Spinner } from "../components/ui";
import { useOverview } from "../lib/queries";
import { useUI } from "../store/ui";

function Stat({ label, value, tone }: { label: string; value: number; tone?: string }) {
  return (
    <div className="px-4 py-3.5">
      <div className="flex items-center gap-1.5 text-[12px] text-zinc-500">
        {tone && <span className={`size-1.5 rounded-full ${tone}`} />}
        {label}
      </div>
      <div className="mt-1 text-2xl font-semibold tabular-nums tracking-tight">{value}</div>
    </div>
  );
}

export function OverviewPage() {
  const { data, isLoading, error } = useOverview();
  const setPage = useUI((s) => s.setPage);

  return (
    <>
      <PageHeader
        title="Overview"
        description="Every request that passes through the Recon harness, from the dashboard or MCP clients."
        actions={<Button onClick={() => setPage("interactions")}>Open playground <ArrowRight className="size-3.5" /></Button>}
      />
      {error && <ErrorState error={error} />}
      {isLoading && <Spinner />}
      {data && (
        <div className="space-y-6">
          <div className="grid grid-cols-2 divide-x divide-zinc-200 rounded-lg border border-zinc-200 bg-white md:grid-cols-4 max-md:[&>*:nth-child(n+3)]:border-t max-md:[&>*:nth-child(n+3)]:border-zinc-200">
            <Stat label="Total interactions" value={data.total} />
            <Stat label="Blocked" value={data.blocked} tone="bg-red-500" />
            <Stat label="Warned" value={data.warned} tone="bg-amber-400" />
            <Stat label="Allowed" value={data.allowed} tone="bg-emerald-500" />
          </div>
          <Panel
            title="Recent activity"
            actions={<button onClick={() => setPage("interactions")} className="text-[12px] text-zinc-500 hover:text-zinc-900">View all</button>}
          >
            <InteractionTable
              items={data.recent}
              emptyAction={<Button variant="primary" onClick={() => setPage("interactions")}>Try Maya's Friday release scenario</Button>}
            />
          </Panel>
        </div>
      )}
    </>
  );
}
