"""
Entry point.  Run with:  python main.py
Exits with code 1 if the first sync fails (useful for catching config errors
at deploy time rather than silently).
"""

import logging
import sys
import time

import schedule

import config
from sync import run_sync

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)-8s %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
logger = logging.getLogger(__name__)


def _safe_sync() -> None:
    try:
        run_sync()
    except Exception as exc:
        logger.error("Sync failed: %s", exc)


def main() -> None:
    logger.info(
        "MMS→Google Calendar sync starting (interval: %dm, window: %dd)",
        config.SYNC_INTERVAL_MINUTES,
        config.SYNC_WINDOW_DAYS,
    )

    # First run — exit hard on failure so misconfiguration is caught early.
    try:
        run_sync()
    except Exception as exc:
        logger.critical("Initial sync failed — check configuration: %s", exc)
        sys.exit(1)

    schedule.every(config.SYNC_INTERVAL_MINUTES).minutes.do(_safe_sync)
    logger.info("Scheduler started. Next sync in %dm.", config.SYNC_INTERVAL_MINUTES)

    while True:
        schedule.run_pending()
        time.sleep(30)


if __name__ == "__main__":
    main()
