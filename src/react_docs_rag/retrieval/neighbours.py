"""Widen each selected chunk to the neighbouring chunks of the same section.

Small chunks are precise to search and too narrow to read: an explanation often continues in the
next chunk. The search still ranks small chunks; only the text sent to the generator grows.
"""
from dataclasses import replace


class NeighbourExpander:
    def __init__(self, chunks: list, page_texts: dict):
        self.chunks, self.page_texts = chunks, page_texts
        self.position = {chunk["chunk_id"]: i for i, chunk in enumerate(chunks)}

    def span(self, chunk_id: str) -> tuple:
        """(page, start, end) of the chunk plus one neighbour on each side, inside its section."""
        i = self.position[chunk_id]
        chunk = self.chunks[i]
        same_section = [c for c in self.chunks[max(0, i - 1):i + 2]
                        if (c["source"], c["section"]) == (chunk["source"], chunk["section"])]
        page, last = self.page_texts[chunk["source"]], same_section[-1]
        end = page.index(last["text"], last["start_char"]) + len(last["text"])
        return chunk["source"], same_section[0]["start_char"], end

    def texts(self, chunk_ids: list) -> dict:
        """Wider text per chunk, best first. A chunk that a better one already contains is left out,
        so no passage is sent twice."""
        kept, spans = {}, []
        for chunk_id in chunk_ids:
            page, start, end = self.span(chunk_id)
            if any(page == p and start >= s and end <= e for p, s, e in spans):
                continue
            spans.append((page, start, end))
            kept[chunk_id] = self.page_texts[page][start:end].strip()
        return kept

    def expand(self, context):
        texts = self.texts([source.chunk_id for source in context.sources])
        return replace(context, sources=tuple(replace(source, text=texts[source.chunk_id])
                                              for source in context.sources if source.chunk_id in texts))
