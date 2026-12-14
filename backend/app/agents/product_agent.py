"""Product Agent: product details, filtered lists, search by meaning and comparison."""
from sqlalchemy.orm import Session

from app.agents.base import AgentContext, AgentResult, AgentStatus, build_result, money
from app.config import settings
from app.models import User
from app.services import product_resolver, product_search_service, product_service, session_service
from app.services.embedding_service import EmbeddingError
from app.utils.intent_rules import Intent
from app.utils.product_compare import build_comparison
from app.utils.semantic_query import descriptive_terms, split_compare_names
from app.utils.specification_rules import (
    extract_specifications,
    has_specification_filters,
)
from app.services import recommendation_service
from app.utils.recommendation_rules import extract_recommendation
from app.services import customer_response_service
AGENT = "product"
MAX_ITEMS = 5


def run(db: Session, user: User, ctx: AgentContext) -> AgentResult:
    if ctx.intent == Intent.PRODUCT_COMPARE:
        return _compare(db, ctx)

    
    e = ctx.entities

    preferences = extract_recommendation(ctx.text)
    specifications = extract_specifications(ctx.text)

    strict_specs = has_specification_filters(
        specifications
    )

    exact_products = [
        product
        for product in e.products
        if product.get("exact", False)
    ]

    structured_search = (
        preferences.mode != "default"
        or preferences.use_case is not None
        or preferences.in_stock
        or preferences.min_rating is not None
        or preferences.limit != MAX_ITEMS
        or strict_specs
    )

    if strict_specs:
        # Preserve explicitly named products while
        # enforcing every requested specification.
        e.products = exact_products
        return _recommend(db, ctx)

    if structured_search and not exact_products:
        e.products = []
        return _recommend(db, ctx)
    semantic = False
    fallback = False

    if e.products and (not e.category or len(e.products) == 1):
        # Specific product details
        items = []

        for match in e.products[:MAX_ITEMS]:
            if e.max_price is not None and match["price"] > e.max_price:
                continue

            if e.min_price is not None and match["price"] < e.min_price:
                continue

            product = product_service.get_product(db, match["id"])

            if e.brand and (product.brand or "").lower() != e.brand.lower():
                continue

            if e.category and product.category.lower() != e.category.lower():
                continue

            items.append(product)

        total = len(items)

    else:
        hits = None
        semantic_attempted = False

        terms = descriptive_terms(
            ctx.text, [e.brand] if e.brand else []
        )

        if terms and settings.PRODUCT_SEMANTIC_ENABLED:
            semantic_attempted = True

            try:
                hits = product_search_service.semantic_search(
                    db,
                    ctx.text,
                    MAX_ITEMS,
                    category=e.category,
                    brand=e.brand,
                    min_price=e.min_price,
                    max_price=e.max_price,
                )

            except EmbeddingError:
                hits = None

        if hits:
            semantic = True
            items = hits
            total = len(hits)

            # Prefer available products while preserving
            # semantic relevance within each stock group.
            items = sorted(
                items,
                key=lambda p: p.quantity <= 0,
            )

        else:
            if semantic_attempted:
                fallback = True

                # Avoid recommending unrelated random products
                # when the customer's requirement is unclear.
                if not e.category and not e.brand:
                    return build_result(
                        AGENT,
                        ctx,
                        AgentStatus.NEEDS_INFO,
                        "I can help you find a suitable device. "
                        "Are you looking for a smartphone, tablet, "
                        "laptop or another electronic product? "
                        "You can also tell me your budget.",
                        data={
                            "items": [],
                            "total": 0,
                            "mode": "semantic",
                        },
                    )

            # Normal filtered search or semantic fallback.
            result = product_service.list_products(
                db,
                e.category,
                None,
                e.min_price,
                e.max_price,
                fallback,
                1,
                MAX_ITEMS,
                brand=e.brand,
            )

            items, total = result.items, result.total

            # If no available alternatives exist, show matching
            # products including their actual stock status.
            if fallback and not items:
                result = product_service.list_products(
                    db,
                    e.category,
                    None,
                    e.min_price,
                    e.max_price,
                    False,
                    1,
                    MAX_ITEMS,
                    brand=e.brand,
                )

                items, total = result.items, result.total

    if not items:
        return build_result(
            AGENT,
            ctx,
            AgentStatus.SUCCESS,
            "I could not find matching products within your requirements. "
            "Try another brand, category or price range.",
            data={
                "items": [],
                "total": 0,
            },
        )

    if len(items) == 1:
        p = items[0]
        extras = []

        if p.rating is not None:
            extras.append(f"Rated {p.rating:.1f}/5")

        if p.warranty_months:
            extras.append(
                f"{p.warranty_months} months warranty"
            )

        if p.discount_percent and p.mrp is not None:
            extras.append(
                f"{p.discount_percent}% off the MRP of {money(p.mrp)}"
            )

        specs = "; ".join(
            f"{k}: {v}"
            for k, v in list((p.specs or {}).items())[:4]
        )

        message = (
            f"{p.name} - {money(p.price)} - {p.stock_status}."
        )

        if extras:
            message += " " + ", ".join(extras) + "."

        if specs:
            message += f"\n\nKey specifications: {specs}."

        if p.description:
            message += f"\n\n{p.description}"

    else:
        if semantic:
            header = (
                f"Best matches for your request ({len(items)}):"
            )

        elif total == len(items):
            header = f"I found {total} products:"

        else:
            header = (
                f"Showing {len(items)} of {total} products:"
            )

        lines = [
            f"- {p.name} ({money(p.price)}) - {p.stock_status}"
            for p in items
        ]

        message = header + "\n\n" + "\n".join(lines)

    if fallback:
        message = (
            "I couldn't find a close match for your exact requirement, "
            "but here are some alternatives based on your selected "
            "category, brand or budget.\n\n"
            + message
        )

    if e.context_note:
        message = f"{e.context_note}\n\n{message}"

    data = {
        "items": [
            {
                "id": p.id,
                "name": p.name,
                "price": p.price,
                "category": p.category,
                "stock_status": p.stock_status,
            }
            for p in items
        ],
        "total": total,
        "mode": "semantic" if semantic else "list",
        "fallback": fallback,
    }

    return build_result(
        AGENT,
        ctx,
        AgentStatus.SUCCESS,
        message,
        data=data,
    )


def _compare(db: Session, ctx: AgentContext) -> AgentResult:
    names = ctx.entities.compare_names or split_compare_names(ctx.text)

    chosen: list[dict] = []

    for name in names:
        matches = product_resolver.resolve_products(db, name)

        if matches and matches[0]["id"] not in {
            c["id"] for c in chosen
        }:
            chosen.append(matches[0])

    # "Compare them": use the products shown last
    # in this conversation.
    if not chosen:
        raw = session_service.get_context_value(
            ctx.session_id, "last_product_ids"
        ) or ""

        ids = [
            int(part)
            for part in raw.split(",")
            if part.isdigit()
        ][:3]

        chosen = [{"id": i} for i in ids]

    if len(chosen) < 2:
        return build_result(
            AGENT,
            ctx,
            AgentStatus.NEEDS_INFO,
            "Which products should I compare? Name two or three, "
            "for example: compare Nova Pro vs Zenix Pro",
            needs_info=["products"],
        )

    products = [
        product_service.get_product(db, c["id"])
        for c in chosen[:3]
    ]

    message = build_comparison([
        {
            "name": p.name,
            "price": p.price,
            "rating": p.rating,
            "stock_status": p.stock_status,
            "specs": p.specs,
        }
        for p in products
    ])

    data = {
        "items": [
            {
                "id": p.id,
                "name": p.name,
                "price": p.price,
                "category": p.category,
                "stock_status": p.stock_status,
            }
            for p in products
        ],
        "mode": "compare",
    }

    return build_result(
        AGENT,
        ctx,
        AgentStatus.SUCCESS,
        message,
        data=data,
    )

def _recommend(
    db: Session,
    ctx: AgentContext,
) -> AgentResult:
    """Recommend products using actual catalog data."""

    e = ctx.entities

    preferences = extract_recommendation(ctx.text)

    specifications = extract_specifications(ctx.text)

    if (
        not e.category
        and not e.brand
        and not preferences.use_case
        and not specifications.subcategory
        and not e.products
    ):
        return build_result(
            AGENT,
            ctx,
            AgentStatus.NEEDS_INFO,
            "Which type of product are you looking for? "
            "I can recommend laptops, smartphones, "
            "tablets, headphones and other electronics. "
            "You can also tell me your budget.",
            needs_info=["category"],
        )

    result = recommendation_service.recommend_products(
        db,
        ctx.text,
        category=e.category,
        brand=e.brand,
        min_price=e.min_price,
        max_price=e.max_price,
        product_ids=(
            {product["id"] for product in e.products}
            if e.products
            else None
        ),
    )
    if not result.items:
        message = (
            "I couldn't find any products matching "
            "your requirements. "
            "Try changing your budget, brand or specifications."
        )

        if (
            e.min_price is not None
            and e.max_price is not None
            and e.min_price > e.max_price
        ):
            message = (
                "Your minimum price is higher than "
                "your maximum price. "
                "Please provide a valid budget range."
            )

        return build_result(
            AGENT,
            ctx,
            AgentStatus.SUCCESS,
            message,
            data={
                "items": [],
                "total": 0,
                "mode": "recommendation",
            },
        )

    preferences = result.preferences

    headers = {
        "best": "My recommended products for you",
        "cheapest": "Lowest-priced matching products",
        "expensive": "Highest-priced matching products",
        "rating": "Highest-rated matching products",
        "default": "Products matching your requirements",
    }

    header = headers.get(
        preferences.mode,
        "Recommended products",
    )

    if preferences.use_case:
        header += f" for {preferences.use_case}"

    lines = [
        f"{header}:",
        "",
        f"Showing {len(result.items)} "
        f"of {result.total} matching products.",
    ]

    if e.brand:
        lines.append(f"Brand: {e.brand}")

    if e.max_price is not None:
        lines.append(
            f"Maximum budget: {money(e.max_price)}"
        )

    if e.min_price is not None:
        lines.append(
            f"Minimum budget: {money(e.min_price)}"
        )

    items = []

    for index, product in enumerate(
        result.items,
        start=1,
    ):
        reason = (
            recommendation_service.recommendation_reason(
                product,
                preferences,
            )
        )

        lines.extend([
            "",
            f"{index}. {product.name}",
            f"Price: {money(product.price)}",
            f"Availability: {product.stock_status}",
            f"Why this product: {reason}",
        ])

        if product.rating is not None:
            lines.append(
                f"Rating: {product.rating:.1f}/5"
            )

        if product.specs:
            specs = "; ".join(
                f"{key}: {value}"
                for key, value in
                product.specs.items()
            )

            lines.append(
                f"Specifications: {specs}"
            )

        items.append({
            "id": product.id,
            "name": product.name,
            "price": product.price,
            "category": product.category,
            "brand": product.brand,
            "stock_status": product.stock_status,
            "rating": product.rating,
            "reason": reason,
        })

    lines.extend([
        "",
        "Would you like to compare products, "
        "check stock or view more details?",
    ])

    message = "\n".join(lines)

    if e.context_note:
        message = (
            f"{e.context_note}\n\n{message}"
        )

    return build_result(
        AGENT,
        ctx,
        AgentStatus.SUCCESS,
        message,
        data={
            "items": items,
            "total": result.total,
            "mode": "recommendation",
            "recommendation_type": preferences.mode,
            "use_case": preferences.use_case,
            "fallback": False,
        },
    )
