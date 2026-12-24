import argparse
import json
import logging

from app.database import SessionLocal
from app.services.payment_recovery_service import (
    recover_stale_gateway_creations,
)


def main():
    parser = argparse.ArgumentParser(
        description="Recover stale gateway creation states"
    )

    parser.add_argument(
        "--limit",
        type=int,
        default=100,
    )

    parser.add_argument(
        "--apply",
        action="store_true",
        help="Apply recovery changes to the database",
    )

    args = parser.parse_args()

    if not 1 <= args.limit <= 1000:
        parser.error("Limit must be between 1 and 1000")

    if not args.apply:
        parser.error("--apply is required to run recovery")

    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(message)s",
    )

    with SessionLocal() as db:
        result = recover_stale_gateway_creations(
            db,
            limit=args.limit,
        )

    print(json.dumps(result))


if __name__ == "__main__":
    main()