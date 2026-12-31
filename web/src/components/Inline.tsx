const MARKDOWN_LINK = /\[([^\]]+)\]\([^)]*\)/g;

/** The model copies Markdown from the docs. Links become their text and backticks become code. */
export function Inline({ text }: { text: string }) {
  return text
    .replace(MARKDOWN_LINK, "$1")
    .split("`")
    .map((part, i) => (i % 2 === 1 ? <code key={i}>{part}</code> : part));
}
