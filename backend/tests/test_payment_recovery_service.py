from datetime import datetime, timedelta, timezone
from decimal import Decimal
from uuid import uuid4

import pytest

from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from sqlalchemy.schema import CreateTable
from app.config import settings
from app.models import Order, Payment, User
from app.services.payment_recovery_service import (
    recover_stale_gateway_creations,
)

@pytest.fixture
def db():
    if settings.ENVIRONMENT == "production":
        pytest.fail(
            "Do not run payment tests in production"
        )

    engine = create_engine(settings.DATABASE_URL)

    try:
        with engine.connect() as connection:
            transaction = connection.begin()

            try:
                connection.exec_driver_sql(
                    "SET LOCAL search_path TO pg_temp"
                )

                # Create isolated PostgreSQL temporary tables.
                for model in (User, Order, Payment):
                    ddl = str(
                        CreateTable(
                            model.__table__
                        ).compile(
                            dialect=connection.dialect
                        )
                    )

                    temporary_ddl = ddl.replace(
                        "CREATE TABLE",
                        "CREATE TEMPORARY TABLE",
                        1,
                    )

                    connection.exec_driver_sql(temporary_ddl)

                connection = connection.execution_options(
                    schema_translate_map={
                        None: "pg_temp"
                    }
                )

                with Session(
                    bind=connection,
                    join_transaction_mode="create_savepoint",
                ) as session:
                    yield session

            finally:
                transaction.rollback()

    finally:
        engine.dispose()



def make_payment(
    db,
    age_seconds=None,
    state="creating",
    payment_method="razorpay",
    payment_status="pending",
    razorpay_order_id=None,
    razorpay_payment_id=None,
):
    if age_seconds is None:
        age_seconds = (
            settings.GATEWAY_CREATION_STALE_SECONDS + 60
        )

    user = User(
        name="Recovery Test User",
        email=f"{uuid4().hex}@example.com",
        password_hash="test-only",
        role="customer",
    )

    db.add(user)
    db.flush()

    order = Order(
        user_id=user.id,
        total_amount=Decimal("1000.00"),
        status="pending",
        shipping_address="Test address",
        is_demo=True,
    )

    db.add(order)
    db.flush()

    payment = Payment(
        order_id=order.id,
        payment_method=payment_method,
        payment_status=payment_status,
        amount=Decimal("1000.00"),
        currency="INR",
        idempotency_key=uuid4().hex,
        razorpay_order_id=razorpay_order_id,
        razorpay_payment_id=razorpay_payment_id,
        gateway_creation_state=state,
        gateway_creation_started_at=(
            datetime.now(timezone.utc)
            - timedelta(seconds=age_seconds)
        ),
    )

    db.add(payment)
    db.commit()

    return payment


def test_stale_payment_moves_to_unknown(db):
    payment = make_payment(db)

    result = recover_stale_gateway_creations(db)

    db.refresh(payment)

    assert result["marked_unknown"] == 1
    assert payment.gateway_creation_state == "unknown"
    assert payment.failure_reason is not None

    # Recovery must not cancel orders or payments.
    assert payment.payment_status == "pending"
    assert payment.order.status == "pending"

    assert payment.razorpay_order_id is None
    assert payment.razorpay_payment_id is None


def test_recent_payment_is_not_modified(db):
    payment = make_payment(
        db,
        age_seconds=0,
    )

    result = recover_stale_gateway_creations(db)

    db.refresh(payment)

    assert result["marked_unknown"] == 0
    assert payment.gateway_creation_state == "creating"


def test_recovery_is_idempotent(db):
    payment = make_payment(db)

    first = recover_stale_gateway_creations(db)
    second = recover_stale_gateway_creations(db)

    db.refresh(payment)

    assert first["marked_unknown"] == 1
    assert second["marked_unknown"] == 0
    assert payment.gateway_creation_state == "unknown"


@pytest.mark.parametrize(
    "overrides",
    [
        {"state": "created"},
        {"state": "unknown"},
        {"payment_method": "cod"},
        {"payment_status": "paid"},
        {"razorpay_order_id": "order_test123"},
        {"razorpay_payment_id": "pay_test123"},
    ],
)
def test_recovery_ignores_protected_payments(db, overrides):
    payment = make_payment(db, **overrides)

    original_state = payment.gateway_creation_state

    result = recover_stale_gateway_creations(db)

    db.refresh(payment)

    assert result["marked_unknown"] == 0
    assert payment.gateway_creation_state == original_state


def test_recovery_respects_batch_limit(db):
    make_payment(db)
    make_payment(db)

    result = recover_stale_gateway_creations(
        db,
        limit=1,
    )

    assert result["checked"] == 1
    assert result["marked_unknown"] == 1