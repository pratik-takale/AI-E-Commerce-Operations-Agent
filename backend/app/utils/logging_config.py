import json
import logging
import sys

from datetime import datetime, timezone

from app.middleware.request_context import request_id_context


class JSONFormatter(logging.Formatter):

    def format(self, record: logging.LogRecord) -> str:
        payload = {
            "timestamp": datetime.fromtimestamp(
                record.created,
                timezone.utc,
            ).isoformat(),

            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),

            "request_id": (
                getattr(record, "request_id", None)
                or request_id_context.get()
            ),
        }

        fields = (
            "http_method",
            "route",
            "status_code",
            "duration_ms",
            "error_type",
        )

        for field in fields:
            value = getattr(record, field, None)

            if value is not None:
                payload[field] = value

        if record.exc_info:
            payload["error_type"] = (
                record.exc_info[0].__name__
            )

        return json.dumps(
            payload,
            ensure_ascii=False,
        )


def configure_logging(level: str = "INFO") -> None:
    logger = logging.getLogger("app")

    logger.setLevel(level.upper())

    if not any(
        handler.get_name() == "app-json"
        for handler in logger.handlers
    ):
        handler = logging.StreamHandler(sys.stdout)

        handler.set_name("app-json")
        handler.setFormatter(JSONFormatter())

        logger.addHandler(handler)

    logger.propagate = False