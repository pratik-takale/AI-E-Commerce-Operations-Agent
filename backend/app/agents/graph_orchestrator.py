"""LangGraph version of the orchestrator pipeline (strangler migration)."""
import re
from typing import TypedDict

from langchain_core.runnables import RunnableConfig
from langgraph.graph import END, START, StateGraph

from app.agents import orchestrator as legacy
from app.agents.base import AgentStatus, Entities
from app.config import settings
from app.repositories import product_repository
from app.services import (
    customer_response_service,
    intent_llm_service,
    pending_action_service,
    product_context,
    product_resolver,
    session_service,
)
from app.utils.brand_guard import find_requested_brand, unavailable_brand
from app.utils.customer_intent import detect_customer_intent
from app.utils.intent_rules import (
    AGENT_FOR_INTENT,
    PRODUCT_INTENTS,
    SENSITIVE_INTENTS,
    Intent,
    ParsedMessage,
    PlannedStep,
    detect_confirmation,
    is_allowed,
    parse_message,
    social_reply,
)
from app.utils.query_normalizer import normalize_shopping_query
from app.utils.recommendation_rules import extract_recommendation
from app.utils.search_scope import is_catalog_ranking, is_previous_list_selection
from app.utils.security_rules import (
    SECURITY_REPLY,
    is_sensitive_information_request,
)
from app.utils.semantic_query import descriptive_terms, find_brand


class GraphState(TypedDict, total=False):
    text: str
    pending: dict | None
    parsed: ParsedMessage
    entities: Entities
    plan: list[PlannedStep]
    brands: list[str]
    result: legacy.OrchestratorResult   # set by any node that finishes the request


def _deps(config: RunnableConfig):
    c = config["configurable"]
    return c["db"], c["user"], c["session_id"], c["history"]


# =====================================================================
# Nodes
# =====================================================================
def security_guard(state: GraphState, config: RunnableConfig):
    if is_sensitive_information_request(state["text"]):
        return {"result": legacy.OrchestratorResult(
            reply=SECURITY_REPLY, intents=["unknown"], agent_used="orchestrator")}
    return {}

def check_pending(state: GraphState, config: RunnableConfig):
    _, user, session_id, _ = _deps(config)

    pending = pending_action_service.peek(
        session_id,
        user.id,
    )

    answer = detect_confirmation(
        state["text"],
        has_pending=pending is not None,
    )

    if answer == "confirm":
        return {
            "result": legacy._handle_confirm(
                user,
                session_id,
                expected_action_id=(
                    pending.get("action_id")
                    if pending
                    else None
                ),
            )
        }

    if answer != "decline":
        return {"pending": pending}

    if pending is None:
        return {
            "result": legacy._simple(
                Intent.DECLINE,
                "Okay. Let me know if you need anything else.",
            )
        }

    declined = pending_action_service.decline(
        session_id,
        user.id,
        pending.get("action_id"),
    )

    message = (
        "Okay, I cancelled that request. Nothing was changed."
        if declined
        else legacy.NOTHING_TO_CONFIRM
    )

    return {
        "result": legacy._simple(
            Intent.DECLINE,
            message,
        )
    }


def social(state: GraphState, config: RunnableConfig):
    if state.get("pending") is None:
        reply = social_reply(state["text"])
        if reply is not None:
            return {"result": legacy.OrchestratorResult(
                reply=reply, intents=["greeting"], agent_used="orchestrator")}
    return {}


def understand(state: GraphState, config: RunnableConfig):
    """Normalise, parse intents and extract entities. Always runs, even when
    a confirmation is pending (this fixes the old UnboundLocalError by design)."""
    db, _, _, _ = _deps(config)
    text = state["text"]

    parsed = parse_message(normalize_shopping_query(text), settings.MAX_PLAN_STEPS)
    entities = Entities(
        order_id=parsed.order_id,
        quantity=parsed.quantity,
        shipping_address=parsed.shipping_address,
        category=parsed.category,
        min_price=parsed.min_price,
        max_price=parsed.max_price,
    )
    brands = legacy._known_brands(db)
    entities.brand = find_brand(parsed.text, brands)
    return {"parsed": parsed, "entities": entities, "plan": parsed.plan, "brands": brands}


SHOPPING_INTENTS = {
    Intent.PRODUCT_SEARCH, Intent.PRODUCT_COMPARE, Intent.STOCK_CHECK, Intent.ORDER_CREATE,
}


def brand_guard(state: GraphState, config: RunnableConfig):
    """A brand that is not in the catalog gets a polite reply before any agent runs."""
    _, user, session_id, _ = _deps(config)
    plan, parsed, brands = state["plan"], state["parsed"], state["brands"]
    entities, pending = state["entities"], state.get("pending")

    shopping_request = bool(plan) and all(s.intent in SHOPPING_INTENTS for s in plan)
    requested_brand = find_requested_brand(parsed.text, brands)

    if shopping_request or (not plan and requested_brand):
        missing = unavailable_brand(parsed.text, brands)
        if missing:
            if pending is not None:
                pending_action_service.clear(session_id, user.id)
            session_service.set_context(
                session_id,
                last_product_id="",
                last_product_ids="",
                last_product_brand="",
                last_recommended_price="",
            )
            return {"result": legacy._simple(
                Intent.PRODUCT_SEARCH,
                customer_response_service.unavailable_brand_reply(missing, entities.category),
            )}
    return {}


def guidance(state: GraphState, config: RunnableConfig):
    """Customer-friendly shopping advice (brand, laptop, purchase guidance)."""
    db, _, session_id, _ = _deps(config)
    plan, parsed, entities = state["plan"], state["parsed"], state["entities"]

    advice_allowed = not plan or all(
        s.intent in {Intent.PRODUCT_SEARCH, Intent.PRODUCT_COMPARE, Intent.ORDER_CREATE}
        for s in plan
    )
    if state.get("pending") is not None or not advice_allowed:
        return {}

    kind = detect_customer_intent(
        parsed.text,
        category=entities.category,
        brand=entities.brand,
        min_price=entities.min_price,
        max_price=entities.max_price,
    )

    if kind == "brand_guidance":
        reply = customer_response_service.brand_guidance_reply(entities.brand)
    elif kind == "laptop_guidance":
        reply = customer_response_service.laptop_guidance_reply()
    elif kind == "purchase_advice":
        ids = legacy._context_ids(session_id)
        by_id = (
            {p.id: p for p in product_repository.get_active_by_ids(db, ids)} if ids else {}
        )
        products = [
            {"name": by_id[i].name, "price": float(by_id[i].price)}
            for i in ids if i in by_id
        ]
        reply = customer_response_service.purchase_advice_reply(products)
    else:
        return {}

    return {"result": legacy._simple(Intent.PRODUCT_SEARCH, reply)}


ORDER_FOLLOWUPS = (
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


def order_context(state: GraphState, config: RunnableConfig):
    """Pick an order from the list we showed, or answer follow-ups about the last order."""
    _, user, session_id, _ = _deps(config)
    if state.get("pending") is not None:
        return {}

    text, entities, plan = state["text"], state["entities"], state["plan"]

    awaiting = session_service.get_context_value(session_id, "awaiting_order_id")
    selected = re.fullmatch(r"#?([0-9]{1,9})", text.strip())

    if not plan and selected and awaiting == "true":
        requested_id = int(selected.group(1))
        raw_ids = session_service.get_context_value(session_id, "last_order_ids") or ""
        recent_ids = {int(v) for v in raw_ids.split(",") if v.isdigit()}
        if requested_id in recent_ids:
            entities.order_id = requested_id
            plan = [PlannedStep(Intent.ORDER_TRACK, text)]
        else:
            return {"result": legacy._simple(
                Intent.ORDER_TRACK,
                "Please enter an order ID from the recent orders shown above, "
                "or use 'track order #ID'.",
            )}
    elif awaiting == "true" and not selected:
        session_service.set_context(session_id, awaiting_order_id="false")

    last_order_id = session_service.get_context_value(session_id, "last_order_id")
    normalized = " ".join(text.lower().strip().rstrip("?.!").split())

    if (
        last_order_id and last_order_id.isdigit()
        and entities.order_id is None
        and normalized in ORDER_FOLLOWUPS
    ):
        entities.order_id = int(last_order_id)
        entities.products = []
        plan = [PlannedStep(Intent.ORDER_TRACK, text)]
    elif plan and any(
        s.intent not in legacy.PAYMENT_INTENTS | {Intent.ORDER_TRACK} for s in plan
    ):
        session_service.set_context(session_id, last_order_id="")

    return {"plan": plan, "entities": entities}


def product_flow(state: GraphState, config: RunnableConfig):
    """Context expansion, recommendation routing and product resolution."""
    db, _, session_id, _ = _deps(config)
    text, parsed, brands = state["text"], state["parsed"], state["brands"]
    entities, plan, pending = state["entities"], state["plan"], state.get("pending")

    def only_search(p):
        return bool(p) and all(s.intent == Intent.PRODUCT_SEARCH for s in p)

    if pending is None and (not plan or only_search(plan)):
        expanded = product_context.apply_context(session_id, parsed.text, entities)
        if expanded:
            plan = [PlannedStep(Intent.PRODUCT_SEARCH, expanded)]

    recommendation_text = plan[0].text if only_search(plan) else parsed.text
    preferences = extract_recommendation(recommendation_text)
    product_search_only = only_search(plan)
    global_ranking = product_search_only and is_catalog_ranking(recommendation_text)

    if global_ranking and not entities.category and not entities.brand and not preferences.use_case:
        previous_category = session_service.get_context_value(session_id, "last_product_category")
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
        and not is_previous_list_selection(recommendation_text)
        and bool(entities.category or entities.brand or preferences.use_case)
    )

    if catalog_recommendation or global_ranking:
        matches = [] if entities.context_note else product_resolver.resolve_products(db, parsed.text)
        entities.products = [p for p in matches if p.get("exact", False)]
        entities.product_from_context = False
    elif not plan or any(s.intent in PRODUCT_INTENTS for s in plan):
        legacy._resolve_products(db, session_id, parsed.text, entities, plan)

    # Prefer explicit product matches and valid conversation context
    if not plan and entities.products:
        exact = [p for p in entities.products if p.get("exact", False)]
        if exact or entities.context_note or entities.product_from_context:
            if exact:
                entities.products = exact
            plan = [PlannedStep(Intent.PRODUCT_SEARCH, text)]
        elif pending is None:
            if descriptive_terms(parsed.text, brands):
                entities.products = []
            else:
                plan = [PlannedStep(Intent.PRODUCT_SEARCH, text)]

    # Plain category, brand and budget searches use database filters
    if (
        plan
        and only_search(plan)
        and not entities.context_note
        and not entities.product_from_context
        and not any(p.get("exact", False) for p in entities.products)
        and not descriptive_terms(parsed.text, brands)
    ):
        entities.products = []

    return {"plan": plan, "entities": entities}


def llm_fallback(state: GraphState, config: RunnableConfig):
    """Only when rules found nothing. The LLM can choose read-only intents only."""
    db, user, _, history = _deps(config)
    if state["plan"] or state.get("pending") is not None or not intent_llm_service.is_enabled():
        return {}
    plan = legacy._llm_plan(
        db, user, state["text"], history or [], state["entities"], state["brands"]
    )
    return {"plan": plan, "entities": state["entities"]}


def payment_memory(state: GraphState, config: RunnableConfig):
    """'What about its refund?' reuses the last order id."""
    _, user, session_id, _ = _deps(config)
    plan, entities = state["plan"], state["entities"]
    if (
        state.get("pending") is None
        and plan
        and all(s.intent in legacy.PAYMENT_INTENTS for s in plan)
        and entities.order_id is None
    ):
        last_order_id = session_service.get_context_value(session_id, "last_order_id")
        if last_order_id and last_order_id.isdigit():
            entities.order_id = int(last_order_id)
    return {"entities": entities}


def unknown_reply(state: GraphState, config: RunnableConfig):
    pending = state.get("pending")
    reply = legacy.UNKNOWN_REPLY
    if pending is not None:
        reply = (
            f"I am still waiting for your answer: {pending.get('summary', 'a pending request')} "
            "Reply 'confirm' or 'no'."
        )
    return {"result": legacy._simple(Intent.UNKNOWN, reply)}


def execute(state: GraphState, config: RunnableConfig):
    """Authorize, run each step (thread + timeout), validate, combine the replies."""
    _, user, session_id, _ = _deps(config)
    plan, entities, parsed = state["plan"], state["entities"], state["parsed"]

    if state.get("pending") is not None:
        pending_action_service.clear(session_id, user.id)   # a new request replaces the old one

    results: list = []
    new_pending: dict | None = None
    blocked = False

    for step in plan:
        agent_name = AGENT_FOR_INTENT[step.intent]

        if not is_allowed(user.role, step.intent):
            result = legacy._failed(
                agent_name, step.intent, AgentStatus.REJECTED,
                legacy.CUSTOMER_ONLY_REPLY, "permission_denied",
            )
        elif blocked and step.intent in SENSITIVE_INTENTS:
            result = legacy._failed(
                agent_name, step.intent, AgentStatus.SKIPPED,
                "I skipped this step because an earlier step did not succeed.",
            )
        else:
            result = legacy._run_step(user, session_id, agent_name, step.intent, step.text, entities)

        if result.pending_action:
            if new_pending is None:
                new_pending = {**result.pending_action, "summary": result.message}
            else:
                result = legacy._failed(
                    agent_name, step.intent, AgentStatus.SKIPPED,
                    "I can wait for only one confirmation at a time. "
                    "Please ask for this separately.",
                )

        if result.status in (
            AgentStatus.ERROR, AgentStatus.TIMEOUT, AgentStatus.REJECTED, AgentStatus.NEEDS_INFO
        ):
            blocked = True

        if (
            result.agent == "product"
            and step.intent == Intent.PRODUCT_SEARCH
            and result.status == AgentStatus.SUCCESS
        ):
            product_context.remember_search(
                session_id, entities, step.text, result.data.get("items") or []
            )

        results.append(result)

    legacy._remember_products(session_id, results)
    if new_pending is not None:
        pending_action_service.save(session_id, user.id, new_pending)

    notes = []
    if parsed.truncated:
        notes.append(
            f"I can handle up to {settings.MAX_PLAN_STEPS} requests in one message, "
            "so I skipped the rest. Please ask them again."
        )
    return {"result": legacy.OrchestratorResult(
        reply="\n\n".join(r.message for r in results),
        intents=[step.intent.value for step in plan],
        agent_used="+".join(dict.fromkeys(r.agent for r in results)),
        steps=results,
        requires_confirmation=new_pending is not None,
        notes=notes,
    )}


# =====================================================================
# Graph
# =====================================================================
def _finish_or(next_node: str):
    """Go to END if a node already produced the final result, else continue."""
    return lambda state: END if state.get("result") else next_node


def build_graph():
    g = StateGraph(GraphState)
    for name, fn in [
        ("security_guard", security_guard),
        ("check_pending", check_pending),
        ("social", social),
        ("understand", understand),
        ("brand_guard", brand_guard),
        ("guidance", guidance),
        ("order_context", order_context),
        ("product_flow", product_flow),
        ("llm_fallback", llm_fallback),
        ("payment_memory", payment_memory),
        ("unknown_reply", unknown_reply),
        ("execute", execute),
    ]:
        g.add_node(name, fn)

    g.add_edge(START, "security_guard")
    g.add_conditional_edges("security_guard", _finish_or("check_pending"), ["check_pending", END])
    g.add_conditional_edges("check_pending", _finish_or("social"), ["social", END])
    g.add_conditional_edges("social", _finish_or("understand"), ["understand", END])
    g.add_edge("understand", "brand_guard")
    g.add_conditional_edges("brand_guard", _finish_or("guidance"), ["guidance", END])
    g.add_conditional_edges("guidance", _finish_or("order_context"), ["order_context", END])
    g.add_conditional_edges("order_context", _finish_or("product_flow"), ["product_flow", END])
    g.add_edge("product_flow", "llm_fallback")
    g.add_edge("llm_fallback", "payment_memory")
    g.add_conditional_edges(
        "payment_memory",
        lambda s: "execute" if s["plan"] else "unknown_reply",
        ["execute", "unknown_reply"],
    )
    g.add_edge("unknown_reply", END)
    g.add_edge("execute", END)
    return g.compile()


_graph = build_graph()


def run(db, user, session_id, message, history) -> legacy.OrchestratorResult:
    state = _graph.invoke(
        {"text": message.strip()},
        {"configurable": {"db": db, "user": user, "session_id": session_id, "history": history}},
    )
    return state["result"]