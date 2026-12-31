import { startTransition, Suspense, use, useEffect, useState } from "react";
import { AnswerStage } from "./components/AnswerStage";
import { CandidateFlow } from "./components/CandidateFlow";
import { GateStage } from "./components/GateStage";
import { QuestionMenu } from "./components/QuestionMenu";
import { loadTrace, outcome, stageTime, summaries, verdict } from "./trace";

const REPOSITORY = "https://github.com/orlandol23/production-rag-react-docs";
const first = summaries[0]!.id;

function questionFromUrl(): string {
  const id = new URLSearchParams(window.location.search).get("q");
  return summaries.some((s) => s.id === id) ? id! : first;
}

export function App() {
  const [id, setId] = useState(questionFromUrl);

  useEffect(() => {
    const syncWithHistory = () => startTransition(() => setId(questionFromUrl()));
    window.addEventListener("popstate", syncWithHistory);
    return () => window.removeEventListener("popstate", syncWithHistory);
  }, []);

  function select(next: string) {
    window.history.pushState(null, "", `?q=${next}`);
    startTransition(() => setId(next)); // keeps the current question on screen while the next one loads
  }

  return (
    <>
      <header className="masthead">
        <p>
          <strong>React docs RAG</strong> Recorded runs of the pipeline, step by step.
        </p>
        <a href={REPOSITORY}>Code and evaluation</a>
      </header>
      <div className="layout">
        <QuestionMenu selected={id} onSelect={select} />
        <main>
          <Suspense fallback={<p role="status">Loading the recording</p>}>
            <TraceView key={id} id={id} />
          </Suspense>
        </main>
      </div>
      <footer>
        Passages quoted from the <a href="https://react.dev/learn">React documentation</a>, CC BY 4.0. Times were
        measured on a GitHub Actions CPU runner, where writing takes far longer than on a GPU.
      </footer>
    </>
  );
}

function TraceView({ id }: { id: string }) {
  const trace = use(loadTrace(id));
  const refusedAtGate = trace.branch === "low_confidence";
  return (
    <article>
      <p className={`outcome ${trace.status}`}>{outcome(trace)}</p>
      <h1>{trace.question}</h1>
      {verdict(trace) && <p className="verdict">{verdict(trace)}</p>}

      <section aria-labelledby="search">
        <h2 id="search">
          Search and rerank <small>{stageTime(trace, "retrieve")} + {stageTime(trace, "rerank")}</small>
        </h2>
        <p>
          Two searches rank every passage of the docs: one by meaning, one by keywords. Their ranks are fused, and a
          slower model reads the best {trace.candidates.length} next to the question and reorders them.
        </p>
        <CandidateFlow candidates={trace.candidates} />
      </section>

      <section aria-labelledby="gate">
        <h2 id="gate">Confidence gate</h2>
        <GateStage gate={trace.gate} />
      </section>

      <section aria-labelledby="answer">
        <h2 id="answer">
          Answer and support check {!refusedAtGate && <small>{stageTime(trace, "generate")}</small>}
        </h2>
        <AnswerStage trace={trace} />
      </section>
    </article>
  );
}
