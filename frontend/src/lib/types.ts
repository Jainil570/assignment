export type Decision = "ALLOW" | "WARN" | "BLOCK";
export type RiskLevel = "LOW" | "MEDIUM" | "HIGH" | "CRITICAL";

export interface PolicyReference {
  doc_id: string;
  title: string;
  section: string;
  excerpt: string;
  clause: string | null;
  relevance: "violated" | "requires_attention" | "context";
  score: number | null;
}

export interface Finding {
  rule_id: string;
  title: string;
  source: string;
  decision: Decision;
  risk_level: RiskLevel;
  explanation: string;
  references: PolicyReference[];
  recommended_actions: string[];
  clarifying_question: string | null;
}

export interface ClassifierOutcome {
  status: "not_needed" | "completed" | "mock" | "failed";
  detail: string;
  decision: Decision | null;
}

export interface SafetyReport {
  redactions: string[];
}

export interface ReconResult {
  evaluation_id: string;
  decision: Decision;
  risk_level: RiskLevel;
  response: string | null;
  response_source: "llm" | "mock" | "fallback" | "none";
  explanation: string;
  policy_coverage: "matched" | "context_only" | "unknown";
  relevant_policies: PolicyReference[];
  recommended_actions: string[];
  clarifying_questions: string[];
  findings: Finding[];
  classifier: ClassifierOutcome;
  safety: SafetyReport;
  provider: string;
  model: string | null;
}

export interface InteractionSummary {
  id: string;
  created_at: string;
  mode: "chat" | "evaluate";
  channel: "api" | "mcp";
  user_name: string | null;
  request: string;
  decision: Decision;
  risk_level: RiskLevel;
  primary_policy: string | null;
  response_source: string | null;
}

export interface InteractionDetail extends Omit<ReconResult, "evaluation_id"> {
  id: string;
  created_at: string;
  mode: "chat" | "evaluate";
  channel: "api" | "mcp";
  user_name: string | null;
  request: string;
  context: string | null;
}

export interface Overview {
  total: number;
  allowed: number;
  warned: number;
  blocked: number;
  recent: InteractionSummary[];
}

export interface Health {
  status: string;
  version: string;
  llm_provider: string;
  model: string | null;
  mock_mode: boolean;
  knowledge_documents: number;
  knowledge_chunks: number;
  guardrail_rules: number;
}

export interface Policy {
  id: string;
  title: string;
  category: string;
  kind: "policy" | "guidance";
  owner: string | null;
  summary: string;
  last_updated: string;
  status: string;
  enforced_clauses: number;
}

export interface KnowledgeDocument {
  id: string;
  title: string;
  category: string;
  kind: string;
  summary: string;
  last_updated: string;
  path: string;
  chunks: number;
  body: string;
}

export interface KnowledgeHit {
  doc_id: string;
  title: string;
  section: string;
  excerpt: string;
  score: number;
}

export interface KnowledgeResponse {
  documents: KnowledgeDocument[];
  query: string | null;
  results: KnowledgeHit[];
}
