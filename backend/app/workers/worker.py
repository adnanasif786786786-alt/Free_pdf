"""RQ worker entrypoint: ``python -m app.workers.worker``.

Heavy jobs (OCR, Office conversion, PDF to Word) are queued from Phase 3 on
and executed here, outside the API process.
"""

from __future__ import annotations

from redis import Redis
from rq import Worker

from app.core.config import get_settings
from app.core.logging import configure_logging


def main() -> None:
    settings = get_settings()
    configure_logging(settings.log_level)
    connection = Redis.from_url(settings.redis_url)
    Worker([settings.rq_queue_name], connection=connection).work()


if __name__ == "__main__":
    main()
