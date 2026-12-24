import json
from unittest.mock import MagicMock

from scripts.cleanup_approval_checkpoints import (
    has_active_approval,
)


THREAD_ID = "approval:1:abc123"


def test_active_approval_is_protected():
    redis = MagicMock()

    redis.scan_iter.return_value = ["pending:v2:1:s1"]

    redis.get.return_value = json.dumps({
        "action_id": "abc123",
    })

    assert has_active_approval(redis, THREAD_ID) is True


def test_missing_approval_is_inactive():
    redis = MagicMock()
    redis.scan_iter.return_value = []

    assert has_active_approval(redis, THREAD_ID) is False


def test_unrelated_approval_is_ignored():
    redis = MagicMock()

    redis.scan_iter.return_value = ["pending:v2:1:s1"]

    redis.get.return_value = json.dumps({
        "action_id": "different-action",
    })

    assert has_active_approval(redis, THREAD_ID) is False


def test_invalid_pending_data_is_protected():
    redis = MagicMock()

    redis.scan_iter.return_value = ["pending:v2:1:s1"]
    redis.get.return_value = "invalid-json"

    assert has_active_approval(redis, THREAD_ID) is True