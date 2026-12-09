from app.utils.order_status import (
    CancellationDecision, OrderStatus, can_transition, cancellation_decision,
)


def test_normal_flow_is_allowed():
    assert can_transition(OrderStatus.PENDING, OrderStatus.CONFIRMED)
    assert can_transition(OrderStatus.CONFIRMED, OrderStatus.PROCESSING)
    assert can_transition(OrderStatus.PROCESSING, OrderStatus.SHIPPED)
    assert can_transition(OrderStatus.SHIPPED, OrderStatus.DELIVERED)


def test_forward_status_skipping_is_allowed():
    assert can_transition(OrderStatus.PENDING, OrderStatus.PROCESSING)
    assert can_transition(OrderStatus.PENDING, OrderStatus.SHIPPED)
    assert can_transition(OrderStatus.PENDING, OrderStatus.DELIVERED)
    assert can_transition(OrderStatus.CONFIRMED, OrderStatus.SHIPPED)
    assert can_transition(OrderStatus.CONFIRMED, OrderStatus.DELIVERED)
    assert can_transition(OrderStatus.PROCESSING, OrderStatus.DELIVERED)


def test_cannot_go_back():
    assert not can_transition(OrderStatus.CONFIRMED, OrderStatus.PENDING)
    assert not can_transition(OrderStatus.PROCESSING, OrderStatus.CONFIRMED)
    assert not can_transition(OrderStatus.SHIPPED, OrderStatus.PROCESSING)
    assert not can_transition(OrderStatus.SHIPPED, OrderStatus.PENDING)
    assert not can_transition(OrderStatus.DELIVERED, OrderStatus.SHIPPED)


def test_final_states_cannot_change():
    for new in OrderStatus:
        assert not can_transition(OrderStatus.DELIVERED, new)
        assert not can_transition(OrderStatus.CANCELLED, new)


def test_cancellation_rules():
    assert cancellation_decision(OrderStatus.PENDING) == CancellationDecision.DIRECT
    assert cancellation_decision(OrderStatus.CONFIRMED) == CancellationDecision.DIRECT
    assert cancellation_decision(OrderStatus.PROCESSING) == CancellationDecision.NEEDS_APPROVAL
    assert cancellation_decision(OrderStatus.SHIPPED) == CancellationDecision.NEEDS_APPROVAL
    assert cancellation_decision(OrderStatus.DELIVERED) == CancellationDecision.NOT_ALLOWED