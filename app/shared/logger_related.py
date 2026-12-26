"""
app/shared/logger_related.py

Logging setup. Call setup_logging() once, in each entry point.
"""

import logging
from logging.handlers import RotatingFileHandler
from pathlib import Path

from app.config import settings

PROJECT_ROOT = Path(__file__).resolve().parents[2]
LOG_FORMAT = "%(asctime)s - %(name)s:%(lineno)d - %(levelname)s - %(message)s"


def setup_logging() -> None:
    log_path = (
        PROJECT_ROOT
        / settings.data_path.data_foldername
        / settings.data_path.log_filename
    )
    log_path.parent.mkdir(parents=True, exist_ok=True)

    logging.basicConfig(
        level=logging.INFO,
        format=LOG_FORMAT,
        handlers=[
            logging.StreamHandler(),
            RotatingFileHandler(
                log_path,
                maxBytes=5 * 1024 * 1024,
                backupCount=3,
                encoding="utf-8",
            ),
        ],
        force=True,  # replace any handlers added earlier
    )

    # httpx INFO logs include request URLs, which contain your bot token
    logging.getLogger("httpx").setLevel(logging.WARNING)
