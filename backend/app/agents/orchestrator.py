"""Central orchestrator: receive -> understand -> authorize -> execute -> validate -> respond."""
import logging
import time
from dataclasses import dataclass, field
from app.utils import followup_rules
from fastapi import HTTPException
from sqlalchemy.orm import Session
import re
from app.services import session_service
from app.agents import (
    inventory_agent,
    order_agent,
    product_agent,
    support_agent,
    payment_agent,
)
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
from app.utils.recommendation_rules import extract_recommendation
from app.utils.security_rules import (
    is_sensitive_information_request,
    SECURITY_REPLY,
)

from app.utils.customer_intent import (
    detect_customer_intent,
)

from app.services import intent_llm_service
from app.utils.intent_rules import CATEGORY_PATTERNS
from app.utils.semantic_query import descriptive_terms, find_brand
from app.utils.intent_rules import social_reply
from app.services import product_context
from app.utils.query_normalizer import normalize_shopping_query
from app.utils.search_scope import (
    is_catalog_ranking,
    is_previous_list_selection,
)
from app.utils.brand_guard import (
    unavailable_brand,
    find_requested_brand,
)

from app.services import customer_response_service

logger = logging.getLogger(__name__)

AGENTS = {
    "product": product_agent,
    "inventory": inventory_agent,
    "order": order_agent,
    "support": support_agent,
    "payment": payment_agent,
}

PAYMENT_INTENTS = {
    Intent.PAYMENT_STATUS,
    Intent.PAYMENT_METHOD,
    Intent.REFUND_STATUS,
    Intent.RETURN_STATUS,
}

UNKNOWN_REPLY = (
    "Welcome to TechNest! I can help you search products, "
    "compare products, check inventory, place orders, "
    "track orders, check payment status, track refunds, "
    "check return status and raise support tickets. "
    "For example: 'Payment status for order #53'."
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

def _failed(agent: str, intent: Intent, status: AgentStatus, message: str, error: str | None = None) -> AgentResult:
    return AgentResult(agent=agent, intent=intent.value, status=status, message=message, error=error)


def _detail_message(exc: HTTPException) -> str:
    detail = exc.detail
    if isinstance(detail, dict):
        return str(detail.get("message", "Request refused"))
    return str(detail)


def _detail_code(exc: HTTPException) -> str:
    detail = exc.detail
    if isinstance(detail, dict) and detail.get("code"):
        return str(detail["code"])[:60]
    return f"http_{exc.status_code}"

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
        result = _failed(agent_name, intent, AgentStatus.TIMEOUT, message, "timeout")
    except HTTPException as exc:
        if exc.status_code >= 500:
            logger.error("agent=%s intent=%s failed with HTTP %s", agent_name, intent.value, exc.status_code)
            result = _failed(agent_name, intent, AgentStatus.ERROR, GENERIC_ERROR, f"http_{exc.status_code}")
        else:
            result = _failed(agent_name, intent, AgentStatus.REJECTED, _detail_message(exc), _detail_code(exc))
    except Exception as exc:
        logger.exception("agent=%s intent=%s crashed", agent_name, intent.value)
        result = _failed(agent_name, intent, AgentStatus.ERROR, GENERIC_ERROR, type(exc).__name__)

    # Validate the result before it reaches the user
    problems = validate_result(result, user.id, user.role == "admin", agent_name)
    if problems:
        logger.warning("agent=%s intent=%s invalid result: %s", agent_name, intent.value, problems)
        result = _failed(agent_name, intent, AgentStatus.ERROR, GENERIC_ERROR, "invalid_result")

    result.latency_ms = int((time.perf_counter() - started) * 1000)
    # Message text is not logged on purpose (privacy)
    logger.info(
        "agent=%s intent=%s status=%s latency_ms=%d user_id=%d",
        agent_name, intent.value, result.status.value, result.latency_ms, user.id,
    )
    return result


# ---------- Context helpers ----------
CATEGORY_NAMES = [name for name, _ in CATEGORY_PATTERNS]
_brand_cache: dict = {"at": 0.0, "items": []}


def _known_brands(db: Session) -> list[str]:
    """Brand names from the catalog, cached for 5 minutes."""
    if not _brand_cache["items"] or time.monotonic() - _brand_cache["at"] > 300:
        _brand_cache["items"] = product_repository.list_brands(db)
        _brand_cache["at"] = time.monotonic()
    return _brand_cache["items"]


def _llm_plan(
    db: Session, user: User, text: str, history: list[dict], entities: Entities, brands: list[str]
) -> list[PlannedStep]:
    """Fallback for messages the rules did not understand. The LLM can only pick read-only intents."""
    interp = intent_llm_service.interpret(text, history, brands, CATEGORY_NAMES)
    if interp is None or interp.intent == "unknown":
        return []
    try:
        intent = Intent(interp.intent)
    except (ValueError, TypeError):
        return []
    if (
        intent not in AGENT_FOR_INTENT
        or intent in WRITE_INTENTS
        or intent in SENSITIVE_INTENTS
        or intent in (Intent.CONFIRM, Intent.DECLINE, Intent.UNKNOWN)
        or not is_allowed(user.role, intent)
    ):
        return []
    entities.brand = interp.brand or entities.brand
    entities.category = interp.category or entities.category
    if interp.min_price is not None:
        entities.min_price = interp.min_price
    if interp.max_price is not None:
        entities.max_price = interp.max_price
    entities.compare_names = interp.compare
    if interp.product:
        entities.products = product_resolver.resolve_products(db, interp.product)
    logger.info("llm_intent=%s user_id=%d", intent.value, user.id)
    return [PlannedStep(intent, interp.query or text)]


def _context_ids(session_id: str) -> list[int]:
    raw = session_service.get_context_value(session_id, "last_product_ids") or ""
    return [int(part) for part in raw.split(",") if part.isdigit()]

def _selection_candidates(db: Session, session_id: str, entities: Entities) -> list[dict]:
    """Products a phrase like 'the cheapest' can choose from, in priority order:
    the whole named category (respecting price limits), several products named in the
    message, then the last list we showed."""
    if entities.category:
        wanted = entities.category.lower()
        pool = [
            product_resolver.to_dict(p)
            for p in product_repository.list_active(db)
            if p.category.lower() == wanted
        ]
        if entities.max_price is not None:
            pool = [p for p in pool if p["price"] <= entities.max_price]
        if entities.min_price is not None:
            pool = [p for p in pool if p["price"] >= entities.min_price]
        return pool
    if len(entities.products) > 1:
        return entities.products
    ids = _context_ids(session_id)
    by_id = {p.id: p for p in product_repository.get_active_by_ids(db, ids)}
    return [product_resolver.to_dict(by_id[i]) for i in ids if i in by_id]   # keep the order we showed

def _resolve_products(
    db: Session, session_id: str, text: str, entities: Entities, plan: list[PlannedStep]
) -> None:
    entities.products = product_resolver.resolve_products(db, text)
    intents = {step.intent for step in plan}

    # 1) "Which one is cheapest?", "the second one", "order the cheapest laptop"
    selection = followup_rules.detect_selection(text)
    names_one_product = len(entities.products) == 1 and entities.products[0]["exact"]
    if selection and not names_one_product and (not plan or intents & PRODUCT_INTENTS):
        chosen = followup_rules.pick(selection, _selection_candidates(db, session_id, entities))
        if chosen:
            entities.products = [{**chosen, "exact": True}]
            entities.context_note = followup_rules.describe(selection, chosen)
            return

    # 2) "Is it available?", "order it", "what is its price?": use the last single product
    wants_context = (
        Intent.ORDER_CREATE in intents
        or Intent.STOCK_CHECK in intents
        or (Intent.PRODUCT_SEARCH in intents and followup_rules.has_pronoun(text) and not entities.category)
    )
    if not entities.products and wants_context:
        last_id = session_service.get_context_value(session_id, "last_product_id")
        if last_id and last_id.isdigit():
            product = product_repository.get_by_id(db, int(last_id))
            if product:
                entities.products = [product_resolver.to_dict(product, exact=True)]
                entities.product_from_context = True

    if len(entities.products) == 1 and entities.products[0]["exact"] and not entities.product_from_context:
        only_id = entities.products[0]["id"]
        session_service.set_context(session_id, last_product_id=only_id, last_product_ids=only_id)


def _remember_products(session_id: str, results: list[AgentResult]) -> None:
    """After a product list or stock answer, remember which products were just shown."""
    for result in results:
        if result.status != AgentStatus.SUCCESS or result.agent not in ("product", "inventory"):
            continue
        items = result.data.get("items") or []
        ids = [item.get("id", item.get("product_id")) for item in items]
        ids = [i for i in ids if isinstance(i, int)]
        if ids:
            # One product shown: "it" means that product. Several shown: "it" is ambiguous, so clear it.
            session_service.set_context(
                session_id,
                last_product_ids=",".join(str(i) for i in ids),
                last_product_id=ids[0] if len(ids) == 1 else "",
            )

# ---------- Confirmation ----------
def _handle_confirm(
    user: User,
    session_id: str,
    expected_action_id: str | None = None,
) -> OrchestratorResult:

    if not is_allowed(user.role, Intent.CONFIRM):
        return _simple(
            Intent.CONFIRM,
            CUSTOMER_ONLY_REPLY,
        )

    if not expected_action_id:
        return _simple(
            Intent.CONFIRM,
            NOTHING_TO_CONFIRM,
        )

    action = pending_action_service.consume(
        session_id,
        user.id,
        expected_action_id=expected_action_id,
    )

    if action is None:
        return _simple(
            Intent.CONFIRM,
            NOTHING_TO_CONFIRM,
        )

    agent_name = (
        "order"
        if action.get("type") == "create_order"
        else "support"
    )

    result = _run_step(
        user,
        session_id,
        agent_name,
        Intent.CONFIRM,
        "confirm",
        Entities(),
        pending=action,
    )

    requires_confirmation = False

    if result.pending_action:
        pending_action_service.save(
            session_id,
            user.id,
            {
                **result.pending_action,
                "summary": result.message,
            },
        )

        requires_confirmation = True

    return OrchestratorResult(
        reply=result.message,
        intents=[Intent.CONFIRM.value],
        agent_used=agent_name,
        steps=[result],
        requires_confirmation=requires_confirmation,
    )


# ---------- Main entry point ----------

def legacy_handle_message(
    db: Session, user: User, session_id: str, message: str, history: list[dict] | None = None
) -> OrchestratorResult:
    """history: the newest earlier messages (already limited by tokens). The rule-based
    orchestrator uses the structured memory in Redis; an LLM classifier will read `history`."""

    logger.info(
        "context_messages=%d user_id=%d",
        len(history or []),
        user.id,
    )

    text = message.strip()

    # Security guard: block sensitive information requests
    # before intent classification or agent execution.
    if is_sensitive_information_request(text):
        logger.warning(
            "Sensitive information request blocked: user_id=%d",
            user.id,
        )

        return OrchestratorResult(
            reply=SECURITY_REPLY,
            intents=["unknown"],
            agent_used="orchestrator",
            requires_confirmation=False,
        )

    pending = pending_action_service.peek(
        session_id,
        user.id,
    )

    answer = detect_confirmation(
        text,
        has_pending=pending is not None,
    )

    # Handle confirmation
    if answer == "confirm":
        return _handle_confirm(
            user,
            session_id,
            expected_action_id=(
             pending.get("action_id")
            if pending
             else None
            ),
        )

    # Handle decline
    if answer == "decline":
        if pending is None:
            return _simple(
                Intent.DECLINE,
                "Okay. Let me know if you need anything else.",
            )

        declined = pending_action_service.decline(
            session_id,
            user.id,
            pending.get("action_id"),
        )

        message = (
            "Okay, I cancelled that request. Nothing was changed."
            if declined
            else NOTHING_TO_CONFIRM
        )

        return _simple(Intent.DECLINE, message)

    # Handle greetings
    if pending is None:
        friendly_reply = social_reply(text)

        if friendly_reply is not None:
            return OrchestratorResult(
                reply=friendly_reply,
                intents=["greeting"],
                agent_used="orchestrator",
                requires_confirmation=False,
            )

    # Understand the message
    normalized_query = normalize_shopping_query(text)

    parsed = parse_message(
        normalized_query,
        settings.MAX_PLAN_STEPS,
    )
    entities = Entities(
        order_id=parsed.order_id,
        quantity=parsed.quantity,
        shipping_address=parsed.shipping_address,
        category=parsed.category,
        min_price=parsed.min_price,
        max_price=parsed.max_price,
    )
    
    brands = _known_brands(db)

    entities.brand = find_brand(
        parsed.text,
        brands,
    )

    plan = parsed.plan

    shopping_intents = {
        Intent.PRODUCT_SEARCH,
        Intent.PRODUCT_COMPARE,
        Intent.STOCK_CHECK,
        Intent.ORDER_CREATE,
    }

    shopping_request = (
        bool(plan)
        and all(
            step.intent in shopping_intents
            for step in plan
        )
    )

    requested_brand = find_requested_brand(
        parsed.text,
        brands,
    )

    if shopping_request or (
        not plan and requested_brand
    ):
        missing_brand = unavailable_brand(
            parsed.text,
            brands,
        )

        if missing_brand:

            if pending is not None:
                pending_action_service.clear(
                    session_id,
                    user.id
                )

            session_service.set_context(
                session_id,
                last_product_id="",
                last_product_ids="",
                last_product_brand="",
                last_recommended_price="",
            )

            return _simple(
                Intent.PRODUCT_SEARCH,
                customer_response_service
                .unavailable_brand_reply(
                    missing_brand,
                    entities.category,
                ),
            )

    # Customer-friendly shopping guidance.
    advice_allowed = (
        not plan
        or all(
            step.intent in {
                Intent.PRODUCT_SEARCH,
                Intent.PRODUCT_COMPARE,
                Intent.ORDER_CREATE,
            }
            for step in plan
        )
    )

    if pending is None and advice_allowed:

        customer_intent = detect_customer_intent(
            parsed.text,
            category=entities.category,
            brand=entities.brand,
            min_price=entities.min_price,
            max_price=entities.max_price,
        )

        if customer_intent == "brand_guidance":

            return _simple(
                Intent.PRODUCT_SEARCH,
                customer_response_service
                .brand_guidance_reply(
                    entities.brand
                ),
            )

        if customer_intent == "laptop_guidance":

            return _simple(
                Intent.PRODUCT_SEARCH,
                customer_response_service
                .laptop_guidance_reply(),
            )

        if customer_intent == "purchase_advice":

            ids = _context_ids(session_id)

            active_products = (
                product_repository.get_active_by_ids(
                    db,
                    ids,
                )
                if ids
                else []
            )

            by_id = {
                product.id: product
                for product in active_products
            }

            products = [
                {
                    "name": by_id[product_id].name,
                    "price": float(
                        by_id[product_id].price
                    ),
                }
                for product_id in ids
                if product_id in by_id
            ]

            return _simple(
                Intent.PRODUCT_SEARCH,
                customer_response_service
                .purchase_advice_reply(products),
            )

    # Context-aware order ID selection.
    if pending is None:
        awaiting_order_id = session_service.get_context_value(
            session_id, "awaiting_order_id"
        )

        selected_order = re.fullmatch(
            r"#?([0-9]{1,9})",
            text.strip(),
        )

        if not plan and selected_order and awaiting_order_id == "true":
            requested_id = int(selected_order.group(1))

            raw_ids = session_service.get_context_value(
                session_id, "last_order_ids"
            ) or ""

            recent_ids = {
                int(value)
                for value in raw_ids.split(",")
                if value.isdigit()
            }

            if requested_id in recent_ids:
                entities.order_id = requested_id

                plan = [
                    PlannedStep(Intent.ORDER_TRACK, text)
                ]

            else:
                return _simple(
                    Intent.ORDER_TRACK,
                    "Please enter an order ID from the recent "
                    "orders shown above, or use 'track order #ID'.",
                )

        elif awaiting_order_id == "true" and not selected_order:
            # An unrelated message ends the selection state.
            session_service.set_context(
                session_id,
                awaiting_order_id="false",
            )
    # Advanced order conversation memory.
        # Advanced order conversation memory.
    if pending is None:
        last_order_id = session_service.get_context_value(
            session_id, "last_order_id"
        )

        normalized_text = " ".join(
            text.lower().strip().rstrip("?.!").split()
        )

        order_followups = (
            "what is its status",
            "what is its total amount",
            "what is the total amount",
            "when did i place it",
            "which product did i order",
            "what did i order",
            "what are the items",
            "where is it",
            "has it been shipped",
            "has it been delivered",
            "when will it arrive",
            "show its details",
            "tell me more about this order",
        )

        # Recognized order follow-ups take priority over
        # incorrect product-search classification.
        if (
            last_order_id
            and last_order_id.isdigit()
            and entities.order_id is None
            and normalized_text in order_followups
        ):
            entities.order_id = int(last_order_id)

            # Remove unrelated product matches.
            entities.products = []

            plan = [
                PlannedStep(Intent.ORDER_TRACK, text)
            ]

        elif plan and any(
            step.intent not in PAYMENT_INTENTS | {Intent.ORDER_TRACK}
            for step in plan
            ):
            session_service.set_context(
                session_id,
                last_order_id="",
            )
    #Resolver code
        # Resolve contextual shopping requests.
    if (
        pending is None
        and (
            not plan
            or all(
                step.intent == Intent.PRODUCT_SEARCH
                for step in plan
            )
        )
    ):
        expanded_query = product_context.apply_context(
            session_id,
            parsed.text,
            entities,
        )

        if expanded_query:
            plan = [
                PlannedStep(
                    Intent.PRODUCT_SEARCH,
                    expanded_query,
                )
            ]
    
    # Smart recommendation routing.
    recommendation_text = (
        plan[0].text
        if plan and all(
            step.intent == Intent.PRODUCT_SEARCH
            for step in plan
        )
        else parsed.text
    )

    preferences = extract_recommendation(
        recommendation_text
    )

    product_search_only = (
        bool(plan)
        and all(
            step.intent == Intent.PRODUCT_SEARCH
            for step in plan
        )
    )

    global_ranking = (
        product_search_only
        and is_catalog_ranking(recommendation_text)
    )

    # For a ranking request without a category,
    # reuse the previous category, not previous product IDs.
    if global_ranking:
        if (
            not entities.category
            and not entities.brand
            and not preferences.use_case
        ):
            previous_category = (
                session_service.get_context_value(
                    session_id,
                    "last_product_category",
                )
            )

            if previous_category:
                entities.category = previous_category

    recommendation_requested = (
        preferences.mode != "default"
        or preferences.use_case is not None
        or preferences.in_stock
        or preferences.min_rating is not None
        or preferences.limit != 5
    )

    catalog_recommendation = (
        product_search_only
        and recommendation_requested
        and not is_previous_list_selection(
            recommendation_text
        )
        and bool(
            entities.category
            or entities.brand
            or preferences.use_case
        )
    )

    if catalog_recommendation or global_ranking:

        # Keep explicit product names, but never
        # select a previous product for global ranking.
        matches = (
            []
            if entities.context_note
            else product_resolver.resolve_products(
                db,
                parsed.text,
            )
        )

        entities.products = [
            product
            for product in matches
            if product.get("exact", False)
        ]

        entities.product_from_context = False

    elif not plan or any(
        step.intent in PRODUCT_INTENTS
        for step in plan
    ):
        _resolve_products(
            db,
            session_id,
            parsed.text,
            entities,
            plan,
        )


    # Prefer explicit product matches and valid conversation context.
    if not plan and entities.products:
        exact_matches = [
            product
            for product in entities.products
            if product.get("exact", False)
        ]

        if (
            exact_matches
            or entities.context_note
            or entities.product_from_context
        ):
            if exact_matches:
                entities.products = exact_matches

            plan = [PlannedStep(Intent.PRODUCT_SEARCH, text)]

        elif pending is None:
            # A descriptive request may contain words that accidentally
            # match a product name. Do not trust those partial matches.
            if descriptive_terms(parsed.text, brands):
                entities.products = []

            else:
                plan = [PlannedStep(Intent.PRODUCT_SEARCH, text)]

    # Plain category, brand and budget searches use database filters.
    if (
        plan
        and all(step.intent == Intent.PRODUCT_SEARCH for step in plan)
        and not entities.context_note
        and not entities.product_from_context
        and not any(
            product.get("exact", False)
            for product in entities.products
        )
        and not descriptive_terms(parsed.text, brands)
    ):
        entities.products = []

    # Let the LLM understand requests that the rules could not resolve.
    if not plan and pending is None and intent_llm_service.is_enabled():
        plan = _llm_plan(
            db,
            user,
            text,
            history or [],
            entities,
            brands,
        )

    # Payment and refund conversation memory
    if (
        pending is None
        and plan
        and all(
            step.intent in PAYMENT_INTENTS
            for step in plan
        )
        and entities.order_id is None
    ):
        last_order_id = session_service.get_context_value(
            session_id,
            "last_order_id",
        )

        if last_order_id and last_order_id.isdigit():
            entities.order_id = int(last_order_id)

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
        pending_action_service.clear(session_id, user.id)# a new request replaces the old one

    # Steps 3-6: authorize, execute, validate, one step at a time
    results: list[AgentResult] = []
    new_pending: dict | None = None
    blocked = False

    for step in plan:
        agent_name = AGENT_FOR_INTENT[step.intent]

        if not is_allowed(user.role, step.intent):
             result = _failed(agent_name, step.intent, AgentStatus.REJECTED, CUSTOMER_ONLY_REPLY, "permission_denied")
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
                    # Store successful product-search context.
            if (
                result.agent == "product"
                and step.intent == Intent.PRODUCT_SEARCH
                and result.status == AgentStatus.SUCCESS
        ):
                product_context.remember_search(
                session_id,
                entities,
                step.text,
                result.data.get("items") or [],
            )
        results.append(result)
    _remember_products(session_id, results)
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
def handle_message(
    db: Session, user: User, session_id: str, message: str, history: list[dict] | None = None
) -> OrchestratorResult:
    """Public entry point. Chooses the engine from settings."""
    if settings.ORCHESTRATOR_ENGINE == "langgraph":
        from app.agents import graph_orchestrator   # lazy import avoids a circular import
        return graph_orchestrator.run(db, user, session_id, message, history or [])
    return legacy_handle_message(db, user, session_id, message, history)