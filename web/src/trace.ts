import index from "./traces/index.json";

export type Status = "answered" | "abstained" | "no_results" | "degraded_sources_only";

export interface Candidate {
  id: string;
  page: string;
  section: string;
  denseRank: number;
  keywordRank: number | null;
  fusedRank: number;
  finalRank: number;
  score: number;
  kept: boolean;
}

export interface Source {
  label: string;
  id: string;
  page: string;
  section: string;
  text: string;
}

export interface Sentence {
  text: string;
  citations: string[];
  coverage: number;
  issues: string[];
  /** What the model cited before the pipeline corrected the label, or null when it was right. */
  firstCitations: string[] | null;
}

export interface Trace {
  id: string;
  question: string;
  status: Status;
  branch: string;
  notice: string | null;
  answerable: boolean;
  candidates: Candidate[];
  gate: { score: number; threshold: number };
  sources: Source[];
  drafts: Sentence[][];
  supportThreshold: number;
  stages: { stage: string; ms: number }[];
  tokens: { prompt: number; output: number }[];
}

export type TraceSummary = Pick<Trace, "id" | "question" | "status" | "branch">;

export const summaries = index as TraceSummary[];

const files = import.meta.glob<Trace>("./traces/v*.json", { import: "default" });
const cache = new Map<string, Promise<Trace>>();

/** Stable promise per question, as `use` requires. */
export function loadTrace(id: string): Promise<Trace> {
  const cached = cache.get(id);
  if (cached) return cached;
  const load = files[`./traces/${id}.json`];
  const trace = load ? load() : Promise.reject(new Error(`No recording for "${id}"`));
  cache.set(id, trace);
  return trace;
}

const OUTCOMES: Record<string, string> = {
  happy_path: "Answered",
  recovered_after_retry: "Answered on the second try",
  low_confidence: "Refused before writing",
  model_abstained: "Refused by the model",
  unsupported_after_retry: "Withheld: not supported",
};

export const outcome = ({ branch }: Pick<Trace, "branch">) => OUTCOMES[branch] ?? branch.replaceAll("_", " ");

/** What the label says about the outcome, for the cases a reader could misjudge. */
export function verdict({ answerable, status }: Pick<Trace, "answerable" | "status">): string | null {
  if (answerable) return status === "answered" ? null : "The docs do answer this question, so this refusal is a mistake.";
  return status === "answered"
    ? "The docs do not cover this question, so any answer to it is a mistake."
    : "The docs do not cover this question, so refusing is right.";
}

export const docsUrl = (page: string) => `https://react.dev/learn/${page === "index" ? "" : page}`;

export function stageTime(trace: Trace, stage: string): string {
  const ms = trace.stages.filter((s) => s.stage === stage).reduce((sum, s) => sum + s.ms, 0);
  return ms >= 1000 ? `${(ms / 1000).toFixed(1)} s` : `${Math.round(ms)} ms`;
}
