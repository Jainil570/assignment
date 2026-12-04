import type { ReactNode } from "react";
import type { InteractionSummary } from "../lib/types";
import { useUI } from "../store/ui";
import { Badge, DecisionBadge, EmptyState, RiskBadge, timeAgo } from "./ui";

export function InteractionTable({ items, emptyAction }: { items: InteractionSummary[]; emptyAction?: ReactNode }) {
  const open = useUI((s) => s.openInteraction);
  if (items.length === 0) {
    return (
      <EmptyState
        title="No interactions yet"
        description="Send a request from the AI Interactions page or through the MCP server and it will appear here."
        action={emptyAction}
      />
    );
  }
  return (
    <div className="overflow-x-auto">
      <table className="w-full text-left text-[13px]">
        <thead>
          <tr className="border-b border-zinc-200 text-[11px] uppercase tracking-wide text-zinc-500">
            <th className="px-4 py-2 font-medium">User</th>
            <th className="px-4 py-2 font-medium">Request</th>
            <th className="px-4 py-2 font-medium">Decision</th>
            <th className="px-4 py-2 font-medium">Risk</th>
            <th className="px-4 py-2 font-medium">Relevant policy</th>
            <th className="px-4 py-2 text-right font-medium">Time</th>
          </tr>
        </thead>
        <tbody className="divide-y divide-zinc-100">
          {items.map((row) => (
            <tr key={row.id} onClick={() => open(row.id)} className="cursor-pointer hover:bg-zinc-50">
              <td className="whitespace-nowrap px-4 py-2.5">
                <div className="flex items-center gap-2">
                  <span className="font-medium text-zinc-800">{row.user_name || "Anonymous"}</span>
                  {row.channel === "mcp" && <Badge tone="blue">MCP</Badge>}
                </div>
              </td>
              <td className="max-w-md px-4 py-2.5"><p className="truncate text-zinc-600">{row.request}</p></td>
              <td className="px-4 py-2.5"><DecisionBadge decision={row.decision} /></td>
              <td className="whitespace-nowrap px-4 py-2.5"><RiskBadge risk={row.risk_level} /></td>
              <td className="whitespace-nowrap px-4 py-2.5 text-zinc-600">{row.primary_policy ?? <span className="text-zinc-400">—</span>}</td>
              <td className="whitespace-nowrap px-4 py-2.5 text-right text-zinc-500" title={new Date(row.created_at).toLocaleString()}>
                {timeAgo(row.created_at)}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
