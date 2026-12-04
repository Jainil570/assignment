import { Badge, ErrorState, PageHeader, Panel, Spinner } from "../components/ui";
import { usePolicies } from "../lib/queries";

export function PoliciesPage() {
  const { data, isLoading, error } = usePolicies();
  return (
    <>
      <PageHeader
        title="Policies"
        description="Northwind policies and guidance loaded from the knowledge base. Enforced clauses are checked by deterministic guardrail rules; guidance documents provide context only."
      />
      <Panel>
        {isLoading && <Spinner />}
        {error && <ErrorState error={error} />}
        {data && (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-[13px]">
              <thead>
                <tr className="border-b border-zinc-200 text-[11px] uppercase tracking-wide text-zinc-500">
                  <th className="px-4 py-2 font-medium">Policy</th>
                  <th className="px-4 py-2 font-medium">Category</th>
                  <th className="px-4 py-2 font-medium">Description</th>
                  <th className="px-4 py-2 font-medium">Enforced clauses</th>
                  <th className="px-4 py-2 font-medium">Last updated</th>
                  <th className="px-4 py-2 font-medium">Status</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-zinc-100">
                {data.map((p) => (
                  <tr key={p.id} className="align-top">
                    <td className="px-4 py-3">
                      <div className="font-medium text-zinc-900">{p.title}</div>
                      <code className="text-[11px] text-zinc-400">{p.id}.md</code>
                    </td>
                    <td className="whitespace-nowrap px-4 py-3 text-zinc-600">
                      {p.category}
                      {p.kind === "guidance" && <Badge className="ml-1.5">Guidance</Badge>}
                    </td>
                    <td className="max-w-md px-4 py-3 text-zinc-600">{p.summary}</td>
                    <td className="px-4 py-3 tabular-nums text-zinc-600">{p.enforced_clauses || <span className="text-zinc-400">Context only</span>}</td>
                    <td className="whitespace-nowrap px-4 py-3 text-zinc-600">
                      {p.last_updated ? new Date(p.last_updated).toLocaleDateString(undefined, { year: "numeric", month: "short", day: "numeric" }) : "—"}
                    </td>
                    <td className="px-4 py-3">
                      <Badge tone={p.status === "active" ? "green" : "neutral"}>{p.status === "active" ? "Active" : p.status}</Badge>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Panel>
    </>
  );
}
