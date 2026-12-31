import { act, cleanup, render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it } from "vitest";
import { App } from "./App";
import { AnswerStage } from "./components/AnswerStage";
import { laneOf } from "./components/CandidateFlow";
import { GateStage } from "./components/GateStage";
import { Inline } from "./components/Inline";
import { loadTrace, outcome, stageTime, summaries, verdict, type Trace } from "./trace";

beforeEach(() => window.history.replaceState(null, "", "/"));
afterEach(cleanup);

const trace: Trace = {
  id: "x",
  question: "How can a component render nothing?",
  status: "answered",
  branch: "recovered_after_retry",
  notice: null,
  answerable: true,
  candidates: [],
  gate: { score: 4.2, threshold: -2.5 },
  sources: [{ label: "S1", id: "p::1", page: "conditional-rendering", section: "Returning nothing", text: "Return null." }],
  drafts: [
    [{ text: "Use a web worker.", citations: ["S1"], coverage: 0.1, issues: ["unsupported"], firstCitations: null }],
    [{ text: "Return null.", citations: ["S1"], coverage: 1, issues: [], firstCitations: ["S4"] }],
  ],
  supportThreshold: 0.6,
  stages: [
    { stage: "generate", ms: 900 },
    { stage: "generate", ms: 1100 },
    { stage: "rerank", ms: 640.4 },
  ],
  tokens: [],
};

describe("recordings", () => {
  it.each(summaries)("$question is complete and consistent", async ({ id, question, status }) => {
    const recorded = await loadTrace(id);
    expect(recorded.question).toBe(question);
    expect(recorded.status).toBe(status);
    expect(recorded.candidates).toHaveLength(25);
    const kept = recorded.candidates.filter((c) => c.kept).map((c) => c.id);
    expect(new Set(recorded.sources.map((s) => s.id))).toEqual(new Set(kept));
  });

  it("rejects an unknown id instead of showing an empty page", async () => {
    await expect(loadTrace("nope")).rejects.toThrow('No recording for "nope"');
  });
});

/** The recording loads through Suspense, so the first render has to settle inside act. */
const renderApp = () => act(async () => void render(<App />));

describe("App", () => {
  it("opens the question in the address and follows a click", async () => {
    const [first, second] = summaries;
    window.history.replaceState(null, "", `/?q=${second!.id}`);
    await renderApp();
    expect(await screen.findByRole("heading", { level: 1, name: second!.question })).toBeTruthy();

    const menu = within(screen.getByRole("navigation", { name: "Recorded questions" }));
    await act(() => userEvent.click(menu.getByRole("link", { name: new RegExp(escapeRegExp(first!.question)) })));
    expect(await screen.findByRole("heading", { level: 1, name: first!.question })).toBeTruthy();
    expect(window.location.search).toBe(`?q=${first!.id}`);
  });

  it("falls back to the first question when the address is wrong", async () => {
    window.history.replaceState(null, "", "/?q=missing");
    await renderApp();
    expect(await screen.findByRole("heading", { level: 1, name: summaries[0]!.question })).toBeTruthy();
  });
});

describe("AnswerStage", () => {
  it("shows the rejected draft, the reason and the draft the reader gets", () => {
    render(<AnswerStage trace={trace} />);
    expect(screen.getByRole("heading", { name: "Draft 1, rejected by the check" })).toBeTruthy();
    expect(screen.getByText("No source states this")).toBeTruthy();
    expect(screen.getByRole("heading", { name: "Second draft, what the reader gets" })).toBeTruthy();
  });

  it("says when the pipeline corrected the label", () => {
    render(<AnswerStage trace={trace} />);
    expect(screen.getByText(/Label corrected: the model cited S4/)).toBeTruthy();
  });

  it("opens the passage behind a citation", async () => {
    render(<AnswerStage trace={trace} />);
    const passage = screen.getByText("Return null.", { selector: "pre" }).closest("details")!;
    expect(passage.open).toBe(false);
    await userEvent.click(screen.getAllByRole("link", { name: "S1" })[0]!);
    expect(passage.open).toBe(true);
  });

  it("says so when nothing was written", () => {
    render(<AnswerStage trace={{ ...trace, drafts: [], sources: [] }} />);
    expect(screen.getByText(/No answer was written/)).toBeTruthy();
  });
});

describe("Inline", () => {
  it("shows the text of a link and marks code, without inserting HTML", () => {
    const { container } = render(<Inline text={"Call `useRef` in [an Effect](/learn/x) <b>now</b>"} />);
    expect(container.textContent).toBe("Call useRef in an Effect <b>now</b>");
    expect(container.querySelector("code")!.textContent).toBe("useRef");
    expect(container.querySelector("b")).toBeNull();
  });
});

describe("GateStage", () => {
  it.each([
    [-2.5, "goes on to the model"],
    [-2.51, "refuses here"],
  ])("a score of %d %s", (score, text) => {
    render(<GateStage gate={{ score, threshold: -2.5 }} />);
    expect(screen.getByText(new RegExp(text))).toBeTruthy();
  });
});

describe("helpers", () => {
  it("puts ranks outside the pool in one lane below it", () => {
    expect([laneOf(3, 25), laneOf(25, 25), laneOf(26, 25), laneOf(null, 25)]).toEqual([3, 25, 26, 26]);
  });

  it("adds up the time of both drafts", () => {
    expect(stageTime(trace, "generate")).toBe("2.0 s");
    expect(stageTime(trace, "rerank")).toBe("640 ms");
  });

  it("says when a refusal or an answer is a mistake", () => {
    expect(verdict({ answerable: true, status: "answered" })).toBeNull();
    expect(verdict({ answerable: true, status: "abstained" })).toContain("mistake");
    expect(verdict({ answerable: false, status: "answered" })).toContain("mistake");
    expect(verdict({ answerable: false, status: "abstained" })).toContain("refusing is right");
  });

  it("names every branch, known or not", () => {
    expect(outcome({ branch: "low_confidence" })).toBe("Refused before writing");
    expect(outcome({ branch: "something_new" })).toBe("something new");
  });
});

function escapeRegExp(text: string): string {
  return text.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
}
