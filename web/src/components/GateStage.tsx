import type { Trace } from "../trace";

const MIN = -12;
const MAX = 10;
const position = (score: number) => `${((Math.min(MAX, Math.max(MIN, score)) - MIN) / (MAX - MIN)) * 100}%`;

export function GateStage({ gate: { score, threshold } }: { gate: Trace["gate"] }) {
  const passed = score >= threshold;
  return (
    <>
      <p>
        The best passage scored <strong>{score.toFixed(2)}</strong>, {passed ? "above" : "below"} the threshold of{" "}
        {threshold}.{" "}
        {passed
          ? "The question goes on to the model."
          : "The pipeline refuses here, before spending a generation."}
      </p>
      <div className="scale" aria-hidden="true">
        <span className="refuse" style={{ inlineSize: position(threshold) }}>
          Refuse
        </span>
        <span className="answer">Write</span>
        <i className={passed ? "passed" : "refused"} style={{ insetInlineStart: position(score) }} />
      </div>
    </>
  );
}
