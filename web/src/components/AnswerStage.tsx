import { useState } from "react";
import type { Sentence, Source, Trace } from "../trace";
import { docsUrl } from "../trace";
import { Inline } from "./Inline";

const ISSUES: Record<string, string> = {
  unsupported: "No source states this",
  citation_mismatch: "Another source states this, not the cited one",
  missing_citation: "Cites nothing",
  invalid_citation: "Cites a source that was not given",
};

export function AnswerStage({ trace }: { trace: Trace }) {
  const [cited, setCited] = useState<string[]>([]);
  const [opened, setOpened] = useState<string[]>([]);
  if (trace.drafts.length === 0) return <p>No answer was written, so there is nothing to check.</p>;

  return (
    <div className="answer-stage">
      <div>
        {trace.drafts.map((draft, i) => (
          <Draft key={i} trace={trace} draft={draft} attempt={i} onCite={setCited} onOpen={(label) => setOpened([...opened, label])} />
        ))}
      </div>
      <div>
        <h3>Passages the model could use</h3>
        {trace.sources.map((source) => (
          <Passage
            key={source.label}
            source={source}
            highlighted={cited.includes(source.label)}
            open={opened.includes(source.label)}
            onToggle={(open) => setOpened((labels) => [...labels.filter((l) => l !== source.label), ...(open ? [source.label] : [])])}
          />
        ))}
      </div>
    </div>
  );
}

interface DraftProps {
  trace: Trace;
  draft: Sentence[];
  attempt: number;
  onCite: (labels: string[]) => void;
  onOpen: (label: string) => void;
}

function Draft({ trace, draft, attempt, onCite, onOpen }: DraftProps) {
  const isLast = attempt === trace.drafts.length - 1;
  const rejected = draft.some((s) => s.issues.length > 0);
  return (
    <>
      <h3>{heading(trace, attempt, isLast, rejected)}</h3>
      {draft.length === 0 && <p>{trace.notice ?? "The model found no answer in the passages."}</p>}
      <ol className="sentences">
        {draft.map((sentence, i) => (
          <li
            key={i}
            className={sentence.issues.length ? "rejected" : undefined}
            onMouseEnter={() => onCite(sentence.citations)}
            onMouseLeave={() => onCite([])}
          >
            <p>
              <Inline text={sentence.text} />{" "}
              {sentence.citations.map((label) => (
                <a
                  key={label}
                  href={`#${label}`}
                  className="citation"
                  onClick={() => onOpen(label)}
                  onFocus={() => onCite([label])}
                  onBlur={() => onCite([])}
                >
                  {label}
                </a>
              ))}
            </p>
            <Support sentence={sentence} threshold={trace.supportThreshold} />
          </li>
        ))}
      </ol>
    </>
  );
}

function heading(trace: Trace, attempt: number, isLast: boolean, rejected: boolean): string {
  if (trace.drafts.length === 1 && !rejected) return "What the reader gets";
  if (isLast) return trace.status === "answered" ? "Second draft, what the reader gets" : "Last draft, withheld";
  return `Draft ${attempt + 1}, rejected by the check`;
}

function Support({ sentence, threshold }: { sentence: Sentence; threshold: number }) {
  const percent = Math.round(sentence.coverage * 100);
  return (
    <div className="support">
      <meter
        min={0}
        max={100}
        low={threshold * 100}
        optimum={100}
        value={percent}
        aria-label="Words found in the cited passages"
      />
      <span>
        {sentence.issues.length > 0
          ? sentence.issues.map((issue) => ISSUES[issue] ?? issue).join(". ")
          : `${percent}% of its words are in the cited passages`}
        {sentence.firstCitations && `. Label corrected: the model cited ${sentence.firstCitations.join(", ") || "nothing"}`}
      </span>
    </div>
  );
}

interface PassageProps {
  source: Source;
  highlighted: boolean;
  open: boolean;
  onToggle: (open: boolean) => void;
}

function Passage({ source, highlighted, open, onToggle }: PassageProps) {
  return (
    <details
      id={source.label}
      className={highlighted ? "passage highlighted" : "passage"}
      open={open}
      onToggle={(event) => onToggle(event.currentTarget.open)}
    >
      <summary>
        <span className="citation">{source.label}</span>
        <span>
          {source.section === "(intro)" ? "Introduction" : source.section}
          <span className="page">{source.page}</span>
        </span>
      </summary>
      <pre>{source.text}</pre>
      <a href={docsUrl(source.page)}>Open the page</a>
    </details>
  );
}
