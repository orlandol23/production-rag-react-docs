import { useState } from "react";
import type { Candidate } from "../trace";
import { docsUrl } from "../trace";

const ROW = 26;
const TOP = 30;
const COLUMNS = [
  { x: 30, title: "Meaning", rank: (c: Candidate) => c.denseRank },
  { x: 130, title: "Keywords", rank: (c: Candidate) => c.keywordRank },
  { x: 230, title: "Fused", rank: (c: Candidate) => c.fusedRank },
  { x: 330, title: "Reranked", rank: (c: Candidate) => c.finalRank },
];
const WIDTH = 360;

/** Ranks outside the pool share one lane below it. */
export function laneOf(rank: number | null, poolSize: number): number {
  return rank === null || rank > poolSize ? poolSize + 1 : rank;
}

const y = (lane: number) => TOP + (lane - 0.5) * ROW;

function path(candidate: Candidate, poolSize: number): string {
  return COLUMNS.map(({ x, rank }, i) => {
    const lane = y(laneOf(rank(candidate), poolSize));
    if (i === 0) return `M${x} ${lane}`;
    const middle = (COLUMNS[i - 1]!.x + x) / 2;
    const previous = y(laneOf(COLUMNS[i - 1]!.rank(candidate), poolSize));
    return `C${middle} ${previous} ${middle} ${lane} ${x} ${lane}`;
  }).join("");
}

function describe(c: Candidate): string {
  const keyword = c.keywordRank === null ? "no keyword match" : `${c.keywordRank} by keywords`;
  return `${c.denseRank} by meaning, ${keyword}, ${c.fusedRank} fused, ${c.finalRank} after reranking`;
}

export function CandidateFlow({ candidates }: { candidates: Candidate[] }) {
  const [active, setActive] = useState<string | null>(null);
  const size = candidates.length;
  const byFinalRank = candidates.toSorted((a, b) => a.finalRank - b.finalRank);
  const height = TOP + (size + 1) * ROW;
  const kept = candidates.filter((c) => c.kept).length;

  return (
    <figure className="flow">
      <svg viewBox={`0 0 ${WIDTH} ${height}`} width={WIDTH} height={height} aria-hidden="true">
        {COLUMNS.map(({ x, title }) => (
          <text key={title} x={x} y={14} textAnchor="middle" className="column">
            {title}
          </text>
        ))}
        <text x={0} y={y(size + 1) + 4} className="column">
          Beyond {size}
        </text>
        {/* Drawn last, the kept and active lines stay on top. */}
        {candidates
          .toSorted((a, b) => weight(a, active) - weight(b, active))
          .map((c) => (
            <g key={c.id} className={lineClass(c, active)}>
              <path d={path(c, size)} />
              {COLUMNS.map(({ x, rank }) => (
                <circle key={x} cx={x} cy={y(laneOf(rank(c), size))} r={3.5} />
              ))}
            </g>
          ))}
      </svg>
      <ol style={{ paddingBlockStart: TOP }}>
        {byFinalRank.map((c) => (
          <li key={c.id} className={c.kept ? "kept" : undefined} style={{ blockSize: ROW }}>
            <a
              href={docsUrl(c.page)}
              onMouseEnter={() => setActive(c.id)}
              onMouseLeave={() => setActive(null)}
              onFocus={() => setActive(c.id)}
              onBlur={() => setActive(null)}
            >
              <span className="section">{c.section === "(intro)" ? "Introduction" : c.section}</span>{" "}
              <span className="page">{c.page}</span>
              <span className="visually-hidden">, {describe(c)}</span>
            </a>
          </li>
        ))}
      </ol>
      <figcaption>
        {kept > 0
          ? `The ${kept} highlighted passages went to the model. Point at a passage to follow it back.`
          : "No passage went to the model. Point at a passage to follow it back."}
      </figcaption>
    </figure>
  );
}

const weight = (c: Candidate, active: string | null) => (c.id === active ? 2 : c.kept ? 1 : 0);

function lineClass(c: Candidate, active: string | null): string {
  if (c.id === active) return "line active";
  return c.kept ? "line kept" : "line";
}
