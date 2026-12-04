import { InteractionDrawer } from "./components/InteractionDrawer";
import { Sidebar } from "./components/Sidebar";
import { useHealth } from "./lib/queries";
import { InteractionsPage } from "./pages/Interactions";
import { KnowledgePage } from "./pages/Knowledge";
import { OverviewPage } from "./pages/Overview";
import { PoliciesPage } from "./pages/Policies";
import { SettingsPage } from "./pages/Settings";
import { useUI } from "./store/ui";

const PAGES = {
  overview: OverviewPage,
  interactions: InteractionsPage,
  policies: PoliciesPage,
  knowledge: KnowledgePage,
  settings: SettingsPage,
};

export default function App() {
  const page = useUI((s) => s.page);
  const health = useHealth();
  const Page = PAGES[page];

  return (
    <div className="flex h-full max-md:flex-col">
      <Sidebar />
      <main className="flex-1 overflow-y-auto">
        {health.data?.mock_mode && (
          <div className="border-b border-amber-200 bg-amber-50 px-6 py-1.5 text-[12px] text-amber-900">
            Mock mode: no LLM configured. Guardrails and audit logging are fully active; responses are deterministic.
          </div>
        )}
        <div className="mx-auto max-w-6xl px-6 py-8">
          <Page />
        </div>
      </main>
      <InteractionDrawer />
    </div>
  );
}
