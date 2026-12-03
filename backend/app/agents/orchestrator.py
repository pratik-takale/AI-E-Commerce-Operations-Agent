"""Central orchestrator: receive -> understand -> authorize -> execute -> validate -> respond."""
import logging
import time
from dataclasses import dataclass, field

from fastapi import HTTPException
from sqlalchemy.orm import Session

from app.agents import inventory_agent, order_agent, product_agent, support_agent
from app.agents.base import AgentContext, AgentResult, AgentStatus, Entities
from app.agents.runtime import AgentTimeout, run_with_timeout
from app.agents.validation import validate_result
from app.config import settings
from app.database import SessionLocal
from app.models import User
from app.repositories import product_repository
from app.services import pending_action_service, product_resolver, session_service
from app.utils.intent_rules import (
    AGENT_FOR_INTENT, PRODUCT_INTENTS, SENSITIVE_INTENTS, WRITE_INTENTS,
    Intent, PlannedStep, detect_confirmation, is_allowed, parse_message,
)

logger = logging.getLogger(__name__)

AGENTS = {
    "product": product_agent,
    "inventory": inventory_agent,
    "order": order_agent,
    "support": support_agent,
}

UNKNOWN_REPLY = (
    "I can help you search products, check stock, place and track orders, cancel orders, "
    "return items and raise complaints. For example: 'Is iPhone 16 in stock?' or 'Track order #12'."
)
NOTHING_TO_CONFIRM = (
    "There is nothing waiting for your confirmation. Tell me what you would like to do."
)
CUSTOMER_ONLY_REPLY = (
    "This action is available to customer accounts only. Admin tasks are handled in the admin dashboard."
)
GENERIC_ERROR = "Something went wrong while handling this part of your request. Please try again."
READ_TIMEOUT_REPLY = "This took too long. Please try again in a moment."
WRITE_TIMEOUT_REPLY = (
    "This is taking longer than expected and may still be processing. "
    "Please check your orders or tickets before trying again, so nothing is done twice."
)


@dataclass
class OrchestratorResult:
    reply: str
    intents: list[str]
    agent_used: str
    steps: list[AgentResult] = field(default_factory=list)
    requires_confirmation: bool = False
    notes: list[str] = field(default_factory=list)


def _simple(intent: Intent, reply: str) -> OrchestratorResult:
    return OrchestratorResult(reply=reply, intents=[intent.value], agent_used="orchestrator")


def _failed(agent: str, intent: Intent, status: AgentStatus, message: str) -> AgentResult:
    return AgentResult(agent=agent, intent=intent.value, status=status, message=message)


def _detail_message(exc: HTTPException) -> str:
    detail = exc.detail
    if isinstance(detail, dict):
        return str(detail.get("message", "Request refused"))
    return str(detail)


# ---------- Running one agent ----------

def _run_step(
    user: User, session_id: str, agent_name: str, intent: Intent, text: str,
    entities: Entities, pending: dict | None = None,
) -> AgentResult:
    ctx = AgentContext(
        user_id=user.id, session_id=session_id, intent=intent,
        text=text, entities=entities, pending=pending,
    )
    agent = AGENTS[agent_name]
    started = time.perf_counter()

    def job() -> AgentResult:
        # Each worker has its own session: a timed-out worker can never touch the request's session
        db = SessionLocal()
        try:
            worker_user = db.get(User, ctx.user_id)
            if worker_user is None:
                return _failed(agent_name, intent, AgentStatus.REJECTED, "Your account could not be found.")
            return agent.run(db, worker_user, ctx)
        finally:
            db.close()

    try:
        result = run_with_timeout(job, settings.AGENT_TIMEOUT_SECONDS)
    except AgentTimeout:
        message = WRITE_TIMEOUT_REPLY if intent in WRITE_INTENTS else READ_TIMEOUT_REPLY
        result = _failed(agent_name, intent, AgentStatus.TIMEOUT, message)
    except HTTPException as exc:
        if exc.status_code >= 500:
            logger.error("agent=%s intent=%s failed with HTTP %s", agent_name, intent.value, exc.status_code)
            result = _failed(agent_name, intent, AgentStatus.ERROR, GENERIC_ERROR)
        else:
            result = _failed(agent_name, intent, AgentStatus.REJECTED, _detail_message(exc))
    except Exception:
        logger.exception("agent=%s intent=%s crashed", agent_name, intent.value)
        result = _failed(agent_name, intent, AgentStatus.ERROR, GENERIC_ERROR)

    # Validate the result before it reaches the user
    problems = validate_result(result, user.id, user.role == "admin", agent_name)
    if problems:
        logger.warning("agent=%s intent=%s invalid result: %s", agent_name, intent.value, problems)
        result = _failed(agent_name, intent, AgentStatus.ERROR, GENERIC_ERROR)

    result.latency_ms = int((time.perf_counter() - started) * 1000)
    # Message text is not logged on purpose (privacy)
    logger.info(
        "agent=%s intent=%s status=%s latency_ms=%d user_id=%d",
        agent_name, intent.value, result.status.value, result.latency_ms, user.id,
    )
    return result


# ---------- Context helpers ----------

def _resolve_products(
    db: Session, session_id: str, text: str, entities: Entities, plan: list[PlannedStep]
) -> None:
    entities.products = product_resolver.resolve_products(db, text)

    # "Is it available?" / "order it": fall back to the last product of this conversation
    wants_context = any(s.intent in (Intent.ORDER_CREATE, Intent.STOCK_CHECK) for s in plan)
    if not entities.products and wants_context:
        last_id = session_service.get_context_value(session_id, "last_product_id")
        if last_id and last_id.isdigit():
            product = product_repository.get_by_id(db, int(last_id))
            if product:
                entities.products = [product_resolver.to_dict(product, exact=True)]
                entities.product_from_context = True

    if len(entities.products) == 1 and entities.products[0]["exact"] and not entities.product_from_context:
        session_service.set_context(session_id, last_product_id=entities.products[0]["id"])


# ---------- Confirmation ----------

def _handle_confirm(user: User, session_id: str) -> OrchestratorResult:
    action = pending_action_service.consume(session_id, user.id)   # atomic: runs at most once
    if action is None:
        return _simple(Intent.CONFIRM, NOTHING_TO_CONFIRM)
    if not is_allowed(user.role, Intent.CONFIRM):
        return _simple(Intent.CONFIRM, CUSTOMER_ONLY_REPLY)

    agent_name = "order" if action.get("type") == "create_order" else "support"
    result = _run_step(user, session_id, agent_name, Intent.CONFIRM, "confirm", Entities(), pending=action)

    requires_confirmation = False
    if result.pending_action:   # for example: the price changed, ask again
        pending_action_service.save(session_id, user.id, {**result.pending_action, "summary": result.message})
        requires_confirmation = True

    return OrchestratorResult(
        reply=result.message,
        intents=[Intent.CONFIRM.value],
        agent_used=agent_name,
        steps=[result],
        requires_confirmation=requires_confirmation,
    )


# ---------- Main entry point ----------

def handle_message(db: Session, user: User, session_id: str, message: str) -> OrchestratorResult:
    text = message.strip()
    pending = pending_action_service.peek(session_id, user.id)

    # Step 1: short answers to a pending confirmation
    answer = detect_confirmation(text, has_pending=pending is not None)
    if answer == "confirm":
        return _handle_confirm(user, session_id)
    if answer == "decline":
        if pending is not None:
            pending_action_service.clear(session_id)
            return _simple(Intent.DECLINE, "Okay, I cancelled that request. Nothing was changed.")
        return _simple(Intent.DECLINE, "Okay. Let me know if you need anything else.")

    # Step 2: understand the message (intents and entities)
    parsed = parse_message(text, settings.MAX_PLAN_STEPS)
    entities = Entities(
        order_id=parsed.order_id,
        quantity=parsed.quantity,
        shipping_address=parsed.shipping_address,
        category=parsed.category,
        min_price=parsed.min_price,
        max_price=parsed.max_price,
    )
    plan = parsed.plan

    if not plan or any(step.intent in PRODUCT_INTENTS for step in plan):
        _resolve_products(db, session_id, parsed.text, entities, plan)
    if not plan and entities.products:
        plan = [PlannedStep(Intent.PRODUCT_SEARCH, text)]   # just a product name

    # Unknown intent
    if not plan:
        reply = UNKNOWN_REPLY
        if pending is not None:
            reply = (
                f"I am still waiting for your answer: {pending.get('summary', 'a pending request')} "
                "Reply 'confirm' or 'no'."
            )
        return _simple(Intent.UNKNOWN, reply)

    if pending is not None:
        pending_action_service.clear(session_id)   # a new request replaces the old one

    # Steps 3-6: authorize, execute, validate, one step at a time
    results: list[AgentResult] = []
    new_pending: dict | None = None
    blocked = False

    for step in plan:
        agent_name = AGENT_FOR_INTENT[step.intent]

        if not is_allowed(user.role, step.intent):
            result = _failed(agent_name, step.intent, AgentStatus.REJECTED, CUSTOMER_ONLY_REPLY)
        elif blocked and step.intent in SENSITIVE_INTENTS:
            result = _failed(
                agent_name, step.intent, AgentStatus.SKIPPED,
                "I skipped this step because an earlier step did not succeed.",
            )
        else:
            result = _run_step(user, session_id, agent_name, step.intent, step.text, entities)

        if result.pending_action:
            if new_pending is None:
                new_pending = {**result.pending_action, "summary": result.message}
            else:
                result = _failed(
                    agent_name, step.intent, AgentStatus.SKIPPED,
                    "I can wait for only one confirmation at a time. Please ask for this separately.",
                )

        if result.status in (AgentStatus.ERROR, AgentStatus.TIMEOUT, AgentStatus.REJECTED, AgentStatus.NEEDS_INFO):
            blocked = True
        results.append(result)

    if new_pending is not None:
        pending_action_service.save(session_id, user.id, new_pending)

    # Step 7: one combined, structured response
    agents_used = list(dict.fromkeys(r.agent for r in results))
    notes = []
    if parsed.truncated:
        notes.append(
            f"I can handle up to {settings.MAX_PLAN_STEPS} requests in one message, "
            "so I skipped the rest. Please ask them again."
        )
    return OrchestratorResult(
        reply="\n\n".join(r.message for r in results),
        intents=[step.intent.value for step in plan],
        agent_used="+".join(agents_used),
        steps=results,
        requires_confirmation=new_pending is not None,
        notes=notes,
    )