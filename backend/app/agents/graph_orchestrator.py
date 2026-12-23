"""LangGraph version of the orchestrator pipeline (strangler migration)."""
from typing import TypedDict

from langchain_core.runnables import RunnableConfig
from langgraph.graph import END, START, StateGraph

from app.agents import orchestrator as legacy
from app.agents.base import Entities
from app.config import settings
from app.repositories import product_repository
from app.services import (
    customer_response_service,
    pending_action_service,
    session_service,
)
from app.utils.brand_guard import find_requested_brand, unavailable_brand
from app.utils.customer_intent import detect_customer_intent
from app.utils.intent_rules import (
    Intent,
    ParsedMessage,
    PlannedStep,
    detect_confirmation,
    parse_message,
    social_reply,
)
from app.utils.query_normalizer import normalize_shopping_query
from app.utils.security_rules import (
    SECURITY_REPLY,
    is_sensitive_information_request,
)
from app.utils.semantic_query import find_brand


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


# ---------- Nodes ----------
def security_guard(state: GraphState, config: RunnableConfig):
    if is_sensitive_information_request(state["text"]):
        return {"result": legacy.OrchestratorResult(
            reply=SECURITY_REPLY, intents=["unknown"], agent_used="orchestrator")}
    return {}


def check_pending(state: GraphState, config: RunnableConfig):
    _, user, session_id, _ = _deps(config)
    pending = pending_action_service.peek(session_id, user.id)
    answer = detect_confirmation(state["text"], has_pending=pending is not None)

    if answer == "confirm":
        return {"result": legacy._handle_confirm(user, session_id)}
    if answer == "decline":
        if pending is not None:
            pending_action_service.clear(session_id)
            return {"result": legacy._simple(
                Intent.DECLINE, "Okay, I cancelled that request. Nothing was changed.")}
        return {"result": legacy._simple(
            Intent.DECLINE, "Okay. Let me know if you need anything else.")}
    return {"pending": pending}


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
    _, _, session_id, _ = _deps(config)
    plan, parsed, brands = state["plan"], state["parsed"], state["brands"]
    entities, pending = state["entities"], state.get("pending")

    shopping_request = bool(plan) and all(s.intent in SHOPPING_INTENTS for s in plan)
    requested_brand = find_requested_brand(parsed.text, brands)

    if shopping_request or (not plan and requested_brand):
        missing = unavailable_brand(parsed.text, brands)
        if missing:
            if pending is not None:
                pending_action_service.clear(session_id)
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


def core(state: GraphState, config: RunnableConfig):
    """Everything not migrated yet: still the legacy code."""
    db, user, session_id, history = _deps(config)
    return {"result": legacy.legacy_handle_message(
        db, user, session_id, state["text"], history)}


# ---------- Graph ----------
def _finish_or(next_node: str):
    """Go to END if a node already produced the final result, else continue."""
    return lambda state: END if state.get("result") else next_node


def build_graph():
    g = StateGraph(GraphState)
    g.add_node("security_guard", security_guard)
    g.add_node("check_pending", check_pending)
    g.add_node("social", social)
    g.add_node("understand", understand)
    g.add_node("brand_guard", brand_guard)
    g.add_node("guidance", guidance)
    g.add_node("core", core)

    g.add_edge(START, "security_guard")
    g.add_conditional_edges("security_guard", _finish_or("check_pending"), ["check_pending", END])
    g.add_conditional_edges("check_pending", _finish_or("social"), ["social", END])
    g.add_conditional_edges("social", _finish_or("understand"), ["understand", END])
    g.add_edge("understand", "brand_guard")
    g.add_conditional_edges("brand_guard", _finish_or("guidance"), ["guidance", END])
    g.add_conditional_edges("guidance", _finish_or("core"), ["core", END])
    g.add_edge("core", END)
    return g.compile()


_graph = build_graph()


def run(db, user, session_id, message, history) -> legacy.OrchestratorResult:
    state = _graph.invoke(
        {"text": message.strip()},
        {"configurable": {"db": db, "user": user, "session_id": session_id, "history": history}},
    )
    return state["result"]