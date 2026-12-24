import pytest

from evaluation.rag_metrics import calculate_metrics


def test_perfect_retrieval():
    result = calculate_metrics(
        expected=["refund_policy.txt"],
        retrieved=["refund_policy.txt"],
        k=1,
    )

    assert result["recall"] == 1.0
    assert result["precision"] == 1.0
    assert result["hit_rate"] == 1.0
    assert result["reciprocal_rank"] == 1.0


def test_partial_retrieval():
    result = calculate_metrics(
        expected=[
            "refund_policy.txt",
            "return_policy.txt",
        ],
        retrieved=[
            "shipping_policy.txt",
            "refund_policy.txt",
        ],
        k=2,
    )

    assert result["recall"] == 0.5
    assert result["precision"] == 0.5
    assert result["hit_rate"] == 1.0
    assert result["reciprocal_rank"] == 0.5


def test_no_relevant_results():
    result = calculate_metrics(
        expected=["refund_policy.txt"],
        retrieved=["shipping_policy.txt"],
        k=1,
    )

    assert all(value == 0.0 for value in result.values())


def test_duplicate_sources_do_not_inflate_recall():
    result = calculate_metrics(
        expected=[
            "refund_policy.txt",
            "return_policy.txt",
        ],
        retrieved=[
            "refund_policy.txt",
            "refund_policy.txt",
        ],
        k=2,
    )

    assert result["recall"] == 0.5


def test_empty_retrieval():
    result = calculate_metrics(
        expected=["refund_policy.txt"],
        retrieved=[],
        k=4,
    )

    assert all(value == 0.0 for value in result.values())


def test_case_insensitive_matching():
    result = calculate_metrics(
        expected=["Refund_Policy.txt"],
        retrieved=["refund_policy.txt"],
        k=1,
    )

    assert result["recall"] == 1.0


def test_top_k_limit():
    result = calculate_metrics(
        expected=["refund_policy.txt"],
        retrieved=[
            "shipping_policy.txt",
            "refund_policy.txt",
        ],
        k=1,
    )

    assert result["hit_rate"] == 0.0


@pytest.mark.parametrize("k", [0, -1])
def test_invalid_k(k):
    with pytest.raises(ValueError):
        calculate_metrics(
            ["refund_policy.txt"],
            [],
            k=k,
        )


def test_empty_expected_sources():
    with pytest.raises(ValueError):
        calculate_metrics([], [], k=4)