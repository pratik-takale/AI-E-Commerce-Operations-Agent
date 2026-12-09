from types import SimpleNamespace

from app.utils.agent_log_rows import build_rows, failure_row


def step(**overrides):
    values = dict(agent="inventory", intent="stock_check", status=SimpleNamespace(value="success"),
                  latency_ms=42, error=None, data={"mode": "list", "secret": "ignored"})
    values.update(overrides)
    return SimpleNamespace(**values)


def test_one_row_per_step_with_shared_request_data():
    rows = build_rows("r1", 7, "s1", [step(), step(agent="order", status=SimpleNamespace(value="timeout"),
                                                    error="timeout")], ["stock_check", "order_track"], "inventory+order", 900)
    assert len(rows) == 2
    assert rows[0]["status"] == "success" and rows[0]["meta"] == {"mode": "list"}
    assert rows[1]["status"] == "timeout" and rows[1]["error"] == "timeout"
    assert all(r["request_id"] == "r1" and r["total_ms"] == 900 and r["user_id"] == 7 for r in rows)


def test_only_the_mode_is_copied_from_step_data():
    row = build_rows("r", 1, "s", [step()], [], "inventory", 10)[0]
    assert "secret" not in row["meta"]


def test_message_without_steps_still_gets_a_row():
    row = build_rows("r", 1, "s", [], ["unknown"], "orchestrator", 5)[0]
    assert (row["agent"], row["intent"], row["status"], row["latency_ms"]) == ("orchestrator", "unknown", "success", 5)


def test_long_error_is_truncated_and_failure_row_keeps_only_the_type():
    assert len(build_rows("r", 1, "s", [step(error="x" * 999)], [], "a", 1)[0]["error"]) == 200
    row = failure_row("r", 1, "s", ValueError("customer text here"), 30)
    assert row["error"] == "ValueError" and row["status"] == "error"