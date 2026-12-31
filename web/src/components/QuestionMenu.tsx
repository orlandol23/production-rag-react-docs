import { outcome, summaries } from "../trace";

interface Props {
  selected: string;
  onSelect: (id: string) => void;
}

export function QuestionMenu({ selected, onSelect }: Props) {
  return (
    <nav aria-label="Recorded questions" className="menu">
      <label className="menu-select">
        Question
        <select value={selected} onChange={(event) => onSelect(event.target.value)}>
          {summaries.map((s) => (
            <option key={s.id} value={s.id}>
              {s.question}
            </option>
          ))}
        </select>
      </label>
      <ul>
        {summaries.map((s) => (
          <li key={s.id}>
            <a
              href={`?q=${s.id}`}
              aria-current={s.id === selected ? "page" : undefined}
              onClick={(event) => {
                if (event.metaKey || event.ctrlKey || event.shiftKey) return;
                event.preventDefault();
                onSelect(s.id);
              }}
            >
              {s.question}
              <span className={`outcome ${s.status}`}>{outcome(s)}</span>
            </a>
          </li>
        ))}
      </ul>
    </nav>
  );
}
