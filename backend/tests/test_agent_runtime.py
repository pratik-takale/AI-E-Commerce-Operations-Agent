import time

import pytest

from app.agents.base import AgentResult, AgentStatus
from app.agents.runtime import AgentTimeout, run_with_timeout
from app.agents.validation import validate_result


def make(**overrides) -> AgentResult:
    values = dict(agent="order", intent="order_track", status=AgentStatus.SUCCESS, message="ok", data={})
    values.update(overrides)
    return AgentResult(**values)


def test_fast_function_returns_value():
    assert run_with_timeout(lambda: 5, 1) == 5


def test_slow_function_times_out():
    with pytest.raises(AgentTimeout):
        run_with_timeout(lambda: time.sleep(0.5), 0.05)


def test_valid_result_has_no_problems():
    assert validate_result(make(), 2, False, "order") == []


def test_wrong_agent_is_rejected():
    assert validate_result(make(), 2, False, "support")


def test_foreign_user_data_is_blocked_for_customers_only():
    result = make(data={"user_id": 99})
    assert validate_result(result, 2, False, "order")
    assert validate_result(result, 1, True, "order") == []


def test_confirmation_needs_a_pending_action():
    assert validate_result(make(status=AgentStatus.NEEDS_CONFIRMATION), 2, False, "order")
    assert validate_result(make(pending_action={"type": "x"}), 2, False, "order")


def test_empty_message_and_wrong_type_are_rejected():
    assert validate_result(make(message="  "), 2, False, "order")
    assert validate_result("not a result", 2, False, "order")