import clsx from "clsx";
import { FileText, Search } from "lucide-react";
import { useEffect, useState } from "react";
import { EmptyState, ErrorState, FormattedText, PageHeader, Panel, Spinner } from "../components/ui";
import { useKnowledge } from "../lib/queries";

export function KnowledgePage() {
  const [input, setInput] = useState("");
  const [query, setQuery] = useState("");
  const [selected, setSelected] = useState<string | null>(null);
  const { data, isLoading, error, isFetching } = useKnowledge(query);

  useEffect(() => {
    const t = setTimeout(() => setQuery(input.trim()), 250);
    return () => clearTimeout(t);
  }, [input]);

  const doc = data?.documents.find((d) => d.id === selected) ?? data?.documents[0];

  return (
    <>
      <PageHeader
        title="Knowledge Base"
        description="Markdown documents in /knowledge, chunked and indexed with BM25. This is the same retrieval Recon uses for every request."
      />
      <div className="mb-4 flex items-center gap-2 rounded-lg border border-zinc-200 bg-white px-3 focus-within:border-zinc-400">
        <Search className="size-4 text-zinc-400" />
        <input
          value={input}
          onChange={(e) => setInput(e.target.value)}
          placeholder="Test retrieval, e.g. “friday release approval” or “customer data AI tools”"
          className="h-9 flex-1 text-[13px] outline-none placeholder:text-zinc-400"
        />
        {isFetching && <span className="text-[11px] text-zinc-400">Searching…</span>}
      </div>

      {error && <ErrorState error={error} />}
      {isLoading && <Spinner />}

      {query && data && (
        <Panel title={`Retrieval results for “${query}”`} className="mb-6">
          {data.results.length === 0 ? (
            <EmptyState title="No matching documents" description="Recon would report this topic as having no known Northwind policy." />
          ) : (
            <ul className="divide-y divide-zinc-100">
              {data.results.map((r, i) => (
                <li key={i} className="px-4 py-3">
                  <div className="flex items-center justify-between gap-2 text-[13px]">
                    <span><span className="font-medium">{r.title}</span><span className="text-zinc-400"> / </span><span className="text-zinc-600">{r.section}</span></span>
                    <span className="text-[11px] tabular-nums text-zinc-400">BM25 {r.score.toFixed(2)}</span>
                  </div>
                  <p className="mt-1 line-clamp-3 whitespace-pre-wrap text-[12.5px] text-zinc-600">{r.excerpt}</p>
                </li>
              ))}
            </ul>
          )}
        </Panel>
      )}

      {data && (
        <div className="grid gap-4 md:grid-cols-[240px_1fr]">
          <Panel title="Documents" bodyClassName="p-1.5">
            {data.documents.map((d) => (
              <button
                key={d.id}
                onClick={() => setSelected(d.id)}
                className={clsx("flex w-full items-start gap-2 rounded-md px-2.5 py-2 text-left", doc?.id === d.id ? "bg-zinc-100" : "hover:bg-zinc-50")}
              >
                <FileText className="mt-0.5 size-3.5 shrink-0 text-zinc-400" />
                <div className="min-w-0">
                  <div className="truncate text-[13px] font-medium">{d.title}</div>
                  <div className="text-[11px] text-zinc-500">{d.chunks} chunks · {d.category}</div>
                </div>
              </button>
            ))}
          </Panel>
          {doc && (
            <Panel title={doc.title} actions={<code className="text-[11px] text-zinc-400">knowledge/{doc.path}</code>} bodyClassName="px-5 py-4">
              <FormattedText text={doc.body.replace(/^#+\s+/gm, "")} />
            </Panel>
          )}
        </div>
      )}
    </>
  );
}
