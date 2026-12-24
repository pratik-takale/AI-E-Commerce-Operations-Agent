import argparse
import json
from datetime import datetime, timedelta, timezone

from sqlalchemy import text

from app.config import settings
from app.database import SessionLocal
from app.graph.checkpoint import get_checkpointer
from app.redis_client import get_redis


def find_candidates(cutoff, limit):
    with SessionLocal() as db:
        rows = db.execute(
            text("""
                SELECT thread_id
                FROM checkpoints
                WHERE thread_id ~ '^approval:[0-9]+:[0-9a-f]{32}$'
                GROUP BY thread_id
                HAVING COUNT(*) = COUNT(checkpoint->>'ts')
                AND MAX(
                    (checkpoint->>'ts')::timestamptz
                ) < :cutoff
                ORDER BY thread_id
                LIMIT :limit
            """),
            {
                "cutoff": cutoff,
                "limit": limit,
            },
        ).all()

        return [row[0] for row in rows]


def has_active_approval(redis_client, thread_id):
    _, user_id, action_id = thread_id.split(":", 2)

    for key in redis_client.scan_iter(
        match=f"pending:v2:{user_id}:*"
    ):
        raw = redis_client.get(key)

        if not raw:
            continue

        try:
            action = json.loads(raw)

            if not isinstance(action, dict):
                return True

        except (ValueError, TypeError):
            return True

        if action.get("action_id") == action_id:
            return True

    return False


def cleanup(limit=100, apply=False):
    # Keep expired checkpoints for at least 24 additional hours.
    retention = timedelta(
        seconds=settings.PENDING_ACTION_TTL_SECONDS,
        hours=24,
    )

    cutoff = datetime.now(timezone.utc) - retention

    candidates = find_candidates(cutoff, limit)

    redis_client = get_redis()
    redis_client.ping()

    eligible = 0
    deleted = 0
    skipped = 0

    for thread_id in candidates:
        if has_active_approval(redis_client, thread_id):
            skipped += 1
            continue

        eligible += 1

        if apply:
            with get_checkpointer() as checkpointer:
                checkpointer.delete_thread(thread_id)

            deleted += 1

    return {
        "mode": "apply" if apply else "dry_run",
        "checked": len(candidates),
        "eligible": eligible,
        "deleted": deleted,
        "skipped_active": skipped,
    }


def main():
    parser = argparse.ArgumentParser()

    parser.add_argument("--limit", type=int, default=100)
    parser.add_argument("--apply", action="store_true")

    args = parser.parse_args()

    if not 1 <= args.limit <= 1000:
        parser.error("Limit must be between 1 and 1000")

    print(json.dumps(cleanup(args.limit, args.apply)))


if __name__ == "__main__":
    main()