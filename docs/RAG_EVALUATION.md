# RAG Retrieval Evaluation

## Evaluation Configuration

- Embedding model: BAAI/bge-small-en-v1.5
- Vector database: PostgreSQL with pgvector
- Similarity metric: Cosine similarity
- Minimum similarity threshold: 0.5
- Evaluation questions: 20
- Indexed files: 5
- Logical policy sources: 4
- Multi-document questions: 4
- Metric unit tests: 10

## Results

| Metric | K=2 | K=4 | K=6 |
|---|---:|---:|---:|
| Recall | 95% | 97.50% | 100% |
| Precision | 85% | 60% | 40.83% |
| Hit Rate | 100% | 100% | 100% |
| MRR | 1.0 | 1.0 | 1.0 |
| Average latency | 18.74 ms | 16.64 ms | 17.37 ms |

## Selected Configuration

- RAG_TOP_K=4
- RAG_MIN_SIMILARITY=0.5

Top K=4 provides a balance between retrieval
coverage and context relevance.

## Reproduce Evaluation

From the backend directory:

python -m evaluation.evaluate_rag --top-k 4

## Limitations

- Evaluation uses a small, curated demo dataset.
- Relevance is measured using document filenames.
- Equivalent shipping PDF and TXT sources are normalized.
- Duplicate chunks may inflate precision.
- Latency excludes cold startup and LLM generation.
- Retrieval quality does not establish answer accuracy.
- Evaluation on unseen and unanswerable questions
  remains future work.