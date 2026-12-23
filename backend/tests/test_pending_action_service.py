from concurrent.futures import ThreadPoolExecutor
from uuid import uuid4

import pytest

from app.config import settings
from app.redis_client import get_redis
from app.services import pending_action_service as pending
from types import SimpleNamespace

from app.agents import graph_orchestrator, orchestrator
from app.graph.checkpoint import get_checkpointer
from app.services import approval_service

@pytest.fixture
def session_id():
    sid = f"test-{uuid4().hex}"

    yield sid

    pending.clear(sid, 101)
    pending.clear(sid, 202)


def test_pending_action_save_and_peek(session_id):
    pending.save(
        session_id,
        101,
        {"action": "create_order"},
    )

    result = pending.peek(session_id, 101)

    assert result is not None
    assert result["action"] == "create_order"
    assert result["user_id"] == 101


def test_pending_action_user_isolation(session_id):
    pending.save(
        session_id,
        101,
        {"action": "create_order"},
    )

    assert pending.peek(session_id, 202) is None
    assert pending.consume(session_id, 202) is None

    pending.clear(session_id, 202)

    assert pending.peek(session_id, 101) is not None


def test_pending_action_cannot_be_consumed_twice(session_id):
    pending.save(
        session_id,
        101,
        {"action": "create_order"},
    )

    with ThreadPoolExecutor(max_workers=2) as executor:
        futures = [
            executor.submit(
                pending.consume, session_id, 101
            )
            for _ in range(2)
        ]

        results = [future.result() for future in futures]

    assert sum(result is not None for result in results) == 1
    assert pending.peek(session_id, 101) is None


def test_pending_action_has_expiry(session_id):
    pending.save(
        session_id,
        101,
        {"action": "create_order"},
    )

    key = pending._key(session_id, 101)
    ttl = get_redis().ttl(key)

    assert 0 < ttl <= settings.PENDING_ACTION_TTL_SECONDS
def test_stale_confirmation_cannot_consume_new_action(session_id):
    pending.save(
        session_id,
        101,
        {"action": "first_order"},
    )

    first = pending.peek(session_id, 101)

    pending.save(
        session_id,
        101,
        {"action": "second_order"},
    )

    second = pending.peek(session_id, 101)

    assert first["action_id"] != second["action_id"]

    result = pending.consume(
        session_id,
        101,
        expected_action_id=first["action_id"],
    )

    assert result is None

    remaining = pending.peek(session_id, 101)

    assert remaining["action_id"] == second["action_id"]
def test_native_approval_confirmation(session_id, monkeypatch):
    monkeypatch.setattr(
        settings,
        "ORCHESTRATOR_ENGINE",
        "langgraph",
    )

    user = SimpleNamespace(id=101, role="customer")
    calls = []

    def fake_run_step(*args, **kwargs):
        calls.append(kwargs["pending"]["action_id"])

        return SimpleNamespace(
            message="Order confirmed",
            pending_action=None,
        )

    monkeypatch.setattr(
        orchestrator,
        "_run_step",
        fake_run_step,
    )

    pending.save(
        session_id,
        user.id,
        {"type": "create_order"},
    )

    action = pending.peek(session_id, user.id)

    assert action["native_approval"] is True

    result = graph_orchestrator.run(
        None, user, session_id, "confirm", []
    )

    assert result.reply == "Order confirmed"
    assert calls == [action["action_id"]]
    assert pending.peek(session_id, user.id) is None

    # Duplicate confirmation must not execute again.
    graph_orchestrator.run(
        None, user, session_id, "confirm", []
    )

    assert len(calls) == 1


def test_native_approval_decline(session_id, monkeypatch):
    monkeypatch.setattr(
        settings,
        "ORCHESTRATOR_ENGINE",
        "langgraph",
    )

    user = SimpleNamespace(id=101, role="customer")

    def unexpected_execution(*args, **kwargs):
        pytest.fail("Declined action must not execute")

    monkeypatch.setattr(
        orchestrator,
        "_run_step",
        unexpected_execution,
    )

    pending.save(
        session_id,
        user.id,
        {"type": "create_order"},
    )

    action = pending.peek(session_id, user.id)

    result = graph_orchestrator.run(
        None, user, session_id, "no", []
    )

    assert result.intents == ["decline"]
    assert pending.peek(session_id, user.id) is None

    config = {
        "configurable": {
            "thread_id": approval_service.thread_id(
                user.id,
                action["action_id"],
            )
        }
    }

    with get_checkpointer() as checkpointer:
        assert checkpointer.get_tuple(config) is None


def test_missing_checkpoint_blocks_execution(session_id, monkeypatch):
    monkeypatch.setattr(
        settings,
        "ORCHESTRATOR_ENGINE",
        "langgraph",
    )

    user = SimpleNamespace(id=101, role="customer")

    def unexpected_execution(*args, **kwargs):
        pytest.fail("Action must not execute without approval")

    monkeypatch.setattr(
        orchestrator,
        "_run_step",
        unexpected_execution,
    )

    pending.save(
        session_id,
        user.id,
        {"type": "create_order"},
    )

    action = pending.peek(session_id, user.id)

    approval_service.discard_approval(
        user.id,
        action["action_id"],
    )

    result = graph_orchestrator.run(
        None, user, session_id, "confirm", []
    )

    assert result.reply == orchestrator.NOTHING_TO_CONFIRM
    assert pending.peek(session_id, user.id) is None


def test_legacy_greeting_still_works(monkeypatch):
    monkeypatch.setattr(
        settings,
        "ORCHESTRATOR_ENGINE",
        "legacy",
    )

    monkeypatch.setattr(
        pending,
        "peek",
        lambda *args: None,
    )

    user = SimpleNamespace(id=101, role="customer")

    result = orchestrator.handle_message(
        None, user, "test-session", "hi", []
    )

    assert result.intents == ["greeting"]