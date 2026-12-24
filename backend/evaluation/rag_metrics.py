"""Metrics for evaluating RAG retrieval quality."""


def calculate_metrics(
    expected: list[str],
    retrieved: list[str],
    k: int = 4,
) -> dict[str, float]:
    if k <= 0:
        raise ValueError("k must be positive")

    expected_sources = {
        source.strip().casefold()
        for source in expected
        if source.strip()
    }

    if not expected_sources:
        raise ValueError("Expected sources cannot be empty")

    retrieved_sources = [
        (source or "").strip().casefold()
        for source in retrieved[:k]
    ]

    matched_sources = expected_sources.intersection(
        retrieved_sources
    )

    relevant_chunks = sum(
        source in expected_sources
        for source in retrieved_sources
    )

    recall = len(matched_sources) / len(expected_sources)

    precision = relevant_chunks / k

    hit_rate = float(bool(matched_sources))

    reciprocal_rank = 0.0

    for rank, source in enumerate(
        retrieved_sources, start=1
    ):
        if source in expected_sources:
            reciprocal_rank = 1.0 / rank
            break

    return {
        "recall": recall,
        "precision": precision,
        "hit_rate": hit_rate,
        "reciprocal_rank": reciprocal_rank,
    }