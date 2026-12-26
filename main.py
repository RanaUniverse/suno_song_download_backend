"""
main.py


This is the entrypoint to start the tg bot
"""

import asyncio
import logging
import signal

from app.bot_tg.builder import build_manager
from app.shared.logger_related import setup_logging

#


logger = logging.getLogger(__name__)


async def run_all() -> None:
    manager = build_manager()
    stop = asyncio.Event()
    stop_reason = "normal exit"

    def request_stop(sig: signal.Signals) -> None:
        nonlocal stop_reason
        stop_reason = f"received {sig.name}"
        stop.set()

    loop = asyncio.get_running_loop()
    for sig in (signal.SIGINT, signal.SIGTERM):
        loop.add_signal_handler(sig, request_stop, sig)

    try:
        await manager.start_all()
        if manager.running:
            await stop.wait()
        else:
            logger.error("No bot could be started")
    finally:
        await manager.stop_all(stop_reason)


def main() -> None:
    setup_logging()
    from app.config import settings

    print(settings)
    asyncio.run(run_all())


if __name__ == "__main__":
    main()
