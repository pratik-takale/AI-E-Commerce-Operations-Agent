"""Evaluate retrieval quality against verified policy questions."""

import argparse
import json
from pathlib import Path
from statistics import mean, median
from time import perf_counter

from app.config import settings
from app.database import get_db
from app.models import Document
from app.services import embedding_service, rag_service
from evaluation.rag_metrics import calculate_metrics


DATASET_PATH = Path(__file__).with_name("rag_dataset.json")

SOURCE_ALIASES = {
    "shipping_policy.pdf": "shipping_policy.txt",
}


def normalize_source(filename: str | None) -> str:
    filename = (filename or "").strip().casefold()

    return SOURCE_ALIASES.get(filename, filename)


def evaluate(top_k: int) -> None:
    if top_k <= 0:
        raise ValueError("top_k must be positive")

    dataset = json.loads(
        DATASET_PATH.read_text(encoding="utf-8")
    )

    results = []
    latencies = []

    db_generator = get_db()
    db = next(db_generator)

    try:
        model_id = embedding_service.current_model_id()

        indexed_sources = {
            normalize_source(row[0])
            for row in (
                db.query(Document.filename)
                .filter(
                    Document.embedding.isnot(None),
                    Document.embedding_model == model_id,
                )
                .distinct()
                .all()
            )
        }

        expected_sources = {
            normalize_source(source)
            for item in dataset
            for source in item["expected_sources"]
        }

        missing = expected_sources - indexed_sources

        if missing:
            raise RuntimeError(
                f"Missing indexed documents: {sorted(missing)}"
            )

        print("\nRAG RETRIEVAL EVALUATION")
        print("=" * 60)
        print(f"Questions: {len(dataset)}")
        print(f"Top K: {top_k}")
        print(f"Embedding model: {model_id}")
        print(f"Similarity threshold: {settings.RAG_MIN_SIMILARITY}")

        # Warm up the embedding and retrieval pipeline.
        rag_service.search(
            db,
            dataset[0]["question"],
            top_k=top_k,
        )

        for item in dataset:
            start = perf_counter()

            chunks = rag_service.search(
                db,
                item["question"],
                top_k=top_k,
            )

            latency_ms = (perf_counter() - start) * 1000

            retrieved = [
                normalize_source(chunk.filename)
                for chunk in chunks
            ]

            expected = [
                normalize_source(source)
                for source in item["expected_sources"]
            ]

            metrics = calculate_metrics(
                expected=expected,
                retrieved=retrieved,
                k=top_k,
            )

            results.append(metrics)
            latencies.append(latency_ms)

            status = (
                "PASS"
                if metrics["recall"] == 1.0
                else "MISS"
            )

            print(f"\n{item['id']} | {status}")
            print(f"Question: {item['question']}")
            print(f"Expected: {expected}")
            print(f"Retrieved: {retrieved}")
            print(f"Recall: {metrics['recall']:.2f}")
            print(f"Latency: {latency_ms:.2f} ms")

    finally:
        db_generator.close()

    print("\n" + "=" * 60)
    print("EVALUATION SUMMARY")
    print("=" * 60)

    print(f"Questions evaluated: {len(results)}")

    print(
        f"Recall@{top_k}: "
        f"{mean(r['recall'] for r in results):.2%}"
    )

    print(
        f"Precision@{top_k}: "
        f"{mean(r['precision'] for r in results):.2%}"
    )

    print(
        f"Hit Rate@{top_k}: "
        f"{mean(r['hit_rate'] for r in results):.2%}"
    )

    print(
        f"MRR@{top_k}: "
        f"{mean(r['reciprocal_rank'] for r in results):.4f}"
    )

    print(f"Average latency: {mean(latencies):.2f} ms")
    print(f"Median latency: {median(latencies):.2f} ms")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--top-k",
        type=int,
        default=settings.RAG_TOP_K,
    )

    args = parser.parse_args()

    evaluate(args.top_k)