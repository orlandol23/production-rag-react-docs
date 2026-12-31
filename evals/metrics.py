"""Retrieval, context and answer metrics as pure functions, so they can be tested without models."""

DOC_CUTOFF = 5


def doc_order(chunk_order, chunks) -> list:
    """Pages in the order their best chunk appears."""
    seen = {}
    for i in chunk_order:
        seen.setdefault(chunks[i]["source"], None)
    return list(seen)


def first_relevant_rank(pages, relevant, cutoff: int = DOC_CUTOFF):
    """1-based rank of the first relevant page inside the cutoff, or None."""
    return next((rank for rank, page in enumerate(pages[:cutoff], 1) if page in relevant), None)


def hit_rate(ranks) -> float:
    return sum(rank is not None for rank in ranks) / len(ranks)


def mean_reciprocal_rank(ranks) -> float:
    return sum(1 / rank for rank in ranks if rank) / len(ranks)


def context_precision(flags) -> float:
    """Rank-weighted: mean of precision@i over the positions i that hold a relevant chunk."""
    hits, total = 0, 0.0
    for i, relevant in enumerate(flags, 1):
        if relevant:
            hits += 1
            total += hits / i
    return total / hits if hits else 0.0


def key_fact_coverage(raw: dict, facts: list) -> float:
    """Share of reference facts whose wording (any accepted alternative) appears in the answer."""
    if raw["abstained"]:
        return 0.0
    text = " ".join(s["text"] for s in raw["answer_sentences"]).lower()
    return sum(any(alternative in text for alternative in fact) for fact in facts) / len(facts)


def evidence_recall(quotes: list, texts: list) -> float:
    """Share of the labelled quotes that the given chunks contain, ignoring line breaks.
    Page labels say the right page was found; this says the sentence that answers was found."""
    available = " ".join(" ".join(text.split()) for text in texts)
    return sum(" ".join(quote.split()) in available for quote in quotes) / len(quotes)
